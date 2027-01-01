# domain: loop
"""Backlog #37: Deterministic Best-Checkpoint Ratchet across steps, slices, and repair attempts.

Tracks the strictly best verified workspace state ordered by `(regressions, total_failing, -total_passing)`
so a failed slice, budget-end dip, or non-accepted repair attempt never discards verified progress or leaves
newly introduced regressions behind.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .lang import language_for
from .sandbox import run_in_sandbox
from .testhistory import newly_red_for
from .testreport import _RAN
from .workspace import restore_workspace, snapshot_workspace

CheckScore = tuple[int, int, int]  # (regressions, total_failing, -total_passing); lower is strictly better
_CRASH_FAILS = 10_000


def is_syntax_only_cmd(cmd: str) -> bool:
    """True when `cmd` is a syntax/compile-only gate (compileall/py_compile) or trivial `true`, not a test suite."""
    s = (cmd or "").strip()
    return not s or s == "true" or any(tok in s for tok in ("compileall", "py_compile"))


def parse_check_counts(code: int, output: str, lang) -> tuple[int, int, list[str]]:
    """Return `(failing_count, passing_count, failing_ids)` for one command execution."""
    ids = list(lang.failure_ids(output)) if lang is not None else []
    ran_m = _RAN.search(output or "")
    ran = int(ran_m.group(1)) if ran_m else 0
    if code == 0:
        return 0, max(ran, 1 if ran_m else 0), []
    if any(i.startswith("unittest.loader._FailedTest.") for i in ids):
        return _CRASH_FAILS, 0, ids
    if ids:
        return len(ids), max(0, ran - len(ids)), ids
    return _CRASH_FAILS, 0, []


def make_score(
    acc_code: int,
    acc_out: str,
    lang,
    *,
    extra_checks: list[tuple[str, int, str]] = (),
    baseline_failing: frozenset[str] | None = None,
) -> tuple[CheckScore, frozenset[str]]:
    """Compute `(regressions, total_failing, -total_passing)` and acceptance failing ids from raw check outputs."""
    acc_fail, acc_pass, acc_ids = parse_check_counts(acc_code, acc_out, lang)
    regs = len(newly_red_for(acc_ids, baseline_failing)) if baseline_failing is not None else 0
    if acc_fail >= _CRASH_FAILS and baseline_failing is not None:
        regs += 1
    total_fail, total_pass = acc_fail, acc_pass
    for label, c_code, c_out in extra_checks:
        c_fail, c_pass, _ = parse_check_counts(c_code, c_out, lang)
        if label == "regression proofs":
            regs += c_fail
        else:
            total_fail += c_fail
            total_pass += c_pass
    return (regs, total_fail, -total_pass), frozenset(acc_ids)


@dataclass
class BestCheckpoint:
    """High-water-mark workspace checkpoint: remembers the best verified snapshot seen across a run or multi-phase flow."""

    ws: Path
    best_score: CheckScore | None = None
    best_snap: dict[str, bytes | None] | None = None
    best_label: str = ""
    last_score: CheckScore | None = None
    baseline_failing: frozenset[str] | None = None
    updates: int = 0
    restored: bool = False

    def seed(
        self,
        score: CheckScore,
        snap: dict[str, bytes | None] | None = None,
        *,
        label: str = "start",
        baseline_failing: frozenset[str] | None = None,
    ) -> None:
        self.best_score = score
        self.last_score = score
        self.best_snap = snap if snap is not None else snapshot_workspace(self.ws)
        self.best_label = label
        if baseline_failing is not None:
            self.baseline_failing = baseline_failing

    def observe(
        self,
        score: CheckScore,
        *,
        label: str = "",
        snap: dict[str, bytes | None] | None = None,
    ) -> bool:
        """Record a verified check score; snapshot workspace whenever `score` strictly improves on `best_score`."""
        self.last_score = score
        if self.best_score is None or score < self.best_score:
            self.best_score = score
            self.best_snap = snap if snap is not None else snapshot_workspace(self.ws)
            self.best_label = label
            self.updates += 1
            return True
        return False

    def restore_best(self) -> list[str]:
        """Restore the best recorded workspace snapshot (no-op when none was recorded)."""
        if self.best_snap is None:
            return []
        reverted = restore_workspace(self.ws, self.best_snap)
        self.restored = bool(reverted)
        return reverted

    def restore_if_regressed(self) -> list[str]:
        """Restore `best_snap` when the latest verified state is strictly worse than `best_score`."""
        if self.best_snap is None or self.best_score is None:
            return []
        if self.last_score is None or self.best_score < self.last_score:
            return self.restore_best()
        return []

    def summary(self) -> dict:
        if self.best_score is None:
            return {}
        return {
            "best_score": list(self.best_score),
            "last_score": list(self.last_score) if self.last_score is not None else None,
            "best_label": self.best_label,
            "updates": self.updates,
            "restored": self.restored,
        }


def score_workspace(
    ws: Path,
    accept_cmd: str,
    *,
    hooks: list[str] | tuple[str, ...] = (),
    sandbox: dict | None = None,
    timeout: int = 30,
    baseline_failing: frozenset[str] | None = None,
) -> tuple[CheckScore, frozenset[str]] | None:
    """Deterministically score `ws` against `accept_cmd` (plus proof/regression suites when `prove` is active)."""
    if is_syntax_only_cmd(accept_cmd):
        return None
    sb = dict(sandbox or {})
    sb["env"] = {**(sb.get("env") or {}), "PYTHONDONTWRITEBYTECODE": "1"}
    lang = language_for(accept_cmd)
    r = run_in_sandbox(accept_cmd, ws, timeout=timeout, **sb)
    extras: list[tuple[str, int, str]] = []
    if "prove" in (hooks or ()):
        if (ws / "tests_proof").is_dir():
            pr = run_in_sandbox("python3 -m unittest discover -s tests_proof -t .", ws, timeout=timeout, **sb)
            extras.append(("proofs", pr.exit_code, pr.output))
        if (ws / "tests_regress").is_dir():
            rr = run_in_sandbox("python3 -m unittest discover -s tests_regress -t .", ws, timeout=timeout, **sb)
            extras.append(("regression proofs", rr.exit_code, rr.output))
    return make_score(r.exit_code, r.output, lang, extra_checks=extras, baseline_failing=baseline_failing)


def ratchet_observe(
    best: BestCheckpoint,
    accept_cmd: str,
    *,
    hooks: list[str] | tuple[str, ...] = (),
    sandbox: dict | None = None,
    label: str = "",
) -> CheckScore | None:
    """Score `best.ws`, observe into `best`, and return the score (None for syntax-only commands)."""
    scored = score_workspace(best.ws, accept_cmd, hooks=hooks, sandbox=sandbox, baseline_failing=best.baseline_failing)
    if scored is None:
        return None
    score, acc_ids = scored
    if best.baseline_failing is None and label == "start":
        best.baseline_failing = acc_ids
    best.observe(score, label=label)
    return score


def settle_if_worse(
    ws: Path,
    prev_snap: dict[str, bytes | None],
    prev_score: CheckScore | None,
    accept_cmd: str,
    *,
    hooks: list[str] | tuple[str, ...] = (),
    sandbox: dict | None = None,
    baseline_failing: frozenset[str] | None = None,
) -> bool:
    """Restore `prev_snap` if current `ws` scores strictly worse than `prev_score` (returns True when restored)."""
    if prev_score is None:
        return False
    cur = score_workspace(ws, accept_cmd, hooks=hooks, sandbox=sandbox, baseline_failing=baseline_failing)
    if cur is None or cur[0] > prev_score:
        restore_workspace(ws, prev_snap)
        return True
    return False


def pick_best_workspace(
    workspaces: list[Path],
    accept_cmd: str,
    *,
    hooks: list[str] | tuple[str, ...] = (),
    sandbox: dict | None = None,
) -> int:
    """Return index of the workspace with the best verified CheckScore across restarts (ties prefer latest)."""
    best_idx, best_score = max(0, len(workspaces) - 1), None
    for idx, ws in enumerate(workspaces):
        if not ws.is_dir():
            continue
        scored = score_workspace(ws, accept_cmd, hooks=hooks, sandbox=sandbox)
        if scored is not None and (best_score is None or scored[0] <= best_score):
            best_score, best_idx = scored[0], idx
    return best_idx


__all__ = ["BestCheckpoint", "CheckScore", "is_syntax_only_cmd", "make_score", "parse_check_counts", "pick_best_workspace", "ratchet_observe", "score_workspace", "settle_if_worse"]
