"""Triage Trinity failure classifier (`triage.py`).

Routes failed runs across the three empirical failure classes observed in `project.db`:
1. `missing_scope`     -> heal `write_roots` / missing link sources first (`scope_heal.py`).
2. `missing_knowledge` -> stop early and report missed `read_ref` queries or zero-edit read-loops.
3. `too_big`           -> break into 2-4 incremental passes (`autosplit.py`).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .autosplit import DEFAULT_AUTOSPLIT_DEPTH, should_autosplit
from .scope_heal import detect_scope_block, heal_link_cmd


@dataclass
class TriageResult:
    kind: str  # "ok" | "missing_scope" | "missing_knowledge" | "too_big"
    action: str  # "none" | "heal_scope" | "stop_missing_ref" | "autosplit"
    reason: str
    scope_files: list[str] = field(default_factory=list)
    link_files: list[str] = field(default_factory=list)
    missed_queries: list[str] = field(default_factory=list)


def _missed_ref_queries(step_rows: list[dict]) -> list[str]:
    missed: list[str] = []
    for row in step_rows:
        if row.get("action") != "read_ref":
            continue
        res = str(row.get("result") or "").lower()
        if "no matching" in res or "no reference" in res or "0 hits" in res:
            q = ""
            try:
                q = str(json.loads(row.get("call") or "{}").get("query") or "").strip()
            except Exception:
                pass
            label = q or "<unknown query>"
            if label not in missed:
                missed.append(label)
    return missed


def _read_edit_counts(step_rows: list[dict]) -> tuple[int, int]:
    reads = sum(1 for r in step_rows if r.get("action") in ("read_file", "read_part"))
    edits = sum(1 for r in step_rows if r.get("action") in ("write_file", "replace"))
    return reads, edits


_LANDED_PREFIXES = ("replaced in ", "wrote ", "appended ")
_COMPILE_ERR_MARKERS = ("error:", "syntaxerror", "undefined reference", "cannot find symbol")


def _edited_and_failed_gate(step_rows: list[dict]) -> bool:
    """Item #18: True when the run landed at least one valid edit and the latest `run_tests`
    after an edit compiled cleanly (no compile/link/syntax error) yet failed the runtime/proof gate."""
    first_edit_idx = -1
    for i, row in enumerate(step_rows):
        if row.get("action") in ("replace", "write_file", "append_file"):
            if str(row.get("result") or "").startswith(_LANDED_PREFIXES):
                first_edit_idx = i
                break
    if first_edit_idx < 0:
        return False
    test_rows = [r for r in step_rows[first_edit_idx + 1 :] if r.get("action") == "run_tests"]
    if not test_rows:
        return False
    res = str(test_rows[-1].get("result") or "")
    low = res.lower()
    if res.startswith("exit 0") or any(m in low for m in _COMPILE_ERR_MARKERS):
        return False
    return "fail" in low or "assert" in low or "segfault" in low or "speicherzugriffsfehler" in low or res.startswith("exit ")


def classify_failure(
    ws: Path,
    end_reason: str,
    step_rows: list[dict],
    *,
    write_roots: list[str],
    accept_cmd: str = "",
    protected: Iterable[str] = (),
    depth: int = 0,
    max_depth: int = DEFAULT_AUTOSPLIT_DEPTH,
) -> TriageResult:
    """Classify a failed run into `missing_scope`, `missing_knowledge`, or `too_big`."""
    if end_reason == "accepted":
        return TriageResult("ok", "none", "accepted")

    scope_files = detect_scope_block(step_rows, write_roots, protected)
    _healed, link_files = heal_link_cmd(ws, accept_cmd, [r.get("result", "") for r in step_rows])
    if scope_files or link_files:
        parts = []
        if scope_files:
            parts.append(f"outside files={scope_files}")
        if link_files:
            parts.append(f"missing link={link_files}")
        return TriageResult("missing_scope", "heal_scope", "; ".join(parts), scope_files=scope_files, link_files=link_files)

    missed = _missed_ref_queries(step_rows)
    reads, edits = _read_edit_counts(step_rows)
    if missed and edits == 0:
        return TriageResult("missing_knowledge", "stop_missing_ref", f"read_ref missed {missed} with 0 edits", missed_queries=missed)

    if _edited_and_failed_gate(step_rows):
        return TriageResult(
            "edited_and_failed_gate",
            "escalate",
            f"landed compiling edit ({edits} edits) but failed proof/integration gate — escalate instead of bisecting",
        )

    if should_autosplit(end_reason, depth=depth, max_depth=max_depth):
        return TriageResult("too_big", "autosplit", f"{end_reason} ({reads} reads, {edits} edits, depth={depth}/{max_depth})")

    if end_reason == "to_plan" and depth == 0 and max_depth > 0:
        return TriageResult("too_big", "autosplit", f"to_plan at depth=0 ({reads} reads, {edits} edits) — try 1 incremental split before surrendering")

    if end_reason == "blocked" and reads >= 2 and edits == 0:
        return TriageResult("missing_knowledge", "stop_missing_ref", f"read-loop ({reads} reads, 0 edits, depth={depth}/{max_depth}) — likely missing spec/context", missed_queries=missed)

    return TriageResult("missing_knowledge", "stop_missing_ref", f"stopped ({end_reason}, depth={depth}/{max_depth})", missed_queries=missed)


def progress_budget_extension(run, *, extra: int = 6) -> int:
    """Progress-aware execution budget extension (Item #8): grant one bounded extension when a
    normal-sized run (`budget >= 10`) hits its step limit with active forward momentum (fresh
    landed edit in the last 2 steps, or strictly shrinking test failures) and zero circling."""
    if run.budget < 10 or getattr(run, "circles", 0) > 0:
        return 0
    steps = getattr(run, "steps", [])
    if len(steps) < 2:
        return 0
    last, prev = steps[-1], steps[-2]
    if last.action == prev.action and last.args == prev.args:
        return 0
    landed = any(
        s.action in ("replace", "write_file", "append_file")
        and (s.result or "").startswith(("replaced in ", "wrote ", "appended "))
        for s in steps[-2:]
    )
    entries = getattr(getattr(run, "history", None), "entries", []) or getattr(getattr(run, "history", None), "_entries", [])
    shrinking = (
        len(entries) >= 2
        and len(getattr(entries[-1], "failing", ())) > 0
        and len(getattr(entries[-1], "failing", ())) < len(getattr(entries[-2], "failing", ()))
    )
    return extra if (landed or shrinking) else 0
