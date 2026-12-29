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
from .rewrite_split import detect_large_rewrite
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

    if (rw := detect_large_rewrite(step_rows)) is not None and depth < max_depth:
        return TriageResult("large_rewrite", "autosplit", rw.detail, scope_files=list(rw.paths))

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
        _is_edit_step(s)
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


_MICRO_COT_PROMPT = (
    'MICRO-COT: Before choosing your next action, use the "note" field for a brief 3-4 sentence check '
    "(<= 120 words): (1) exact root cause or invariant from what you just saw, "
    "(2) edge cases, imports, or callers to check, (3) the exact minimal change you will make next."
)
_READ_ACTIONS = frozenset({"read_file", "read_part", "find_symbol", "grep", "list_dir", "read_ref"})
_EDIT_ACTIONS = frozenset({"replace", "write_file", "append_file"})
_FAIL_TOKENS = ("FAIL", "FAILED", "Error", "Traceback", "AssertionError", "LOOP:", "not found", "only files under", "UNDEFINED_NAME", "nothing changed")


def micro_cot_notice(steps: Sequence[object]) -> str | None:
    """Item #19: return a bounded inline-reasoning prompt only on high-leverage steps."""
    if not steps:
        return None
    last = steps[-1]
    action = getattr(last, "action", "") or ""
    result = getattr(last, "result", "") or ""
    if action == "run_tests" and any(tok in result for tok in ("FAIL", "FAILED", "Error", "Traceback", "AssertionError")):
        return _MICRO_COT_PROMPT
    if any(tok in result for tok in _FAIL_TOKENS):
        return _MICRO_COT_PROMPT
    reads = sum(1 for s in steps if (getattr(s, "action", "") or "") in _READ_ACTIONS)
    edits = sum(1 for s in steps if (getattr(s, "action", "") or "") in _EDIT_ACTIONS)
    if reads >= 2 and edits == 0:
        return _MICRO_COT_PROMPT
    return None


def dead_ends_notice(rows: Sequence[object], end_reason: str, last_test: str = "") -> str:
    """Build a compact deterministic Dead-Ends Ledger (<= 450 chars) from a failed attempt."""
    if not rows:
        return ""
    edited: list[str] = []
    traps: list[str] = []
    fail_lines: list[str] = []
    for r in rows:
        act = (r.get("action") if isinstance(r, dict) else getattr(r, "action", "")) or ""
        res = (r.get("result") if isinstance(r, dict) else getattr(r, "result", "")) or ""
        if act in _EDIT_ACTIONS and res.startswith(("replaced in ", "wrote ", "appended ")):
            tok = res.split()[2 if res.startswith("replaced in ") else 1].rstrip(".,:")
            if tok not in edited:
                edited.append(tok)
        if "nothing changed" in res and "no-op resend" not in traps:
            traps.append("no-op resend")
        if "LOOP:" in res and "oscillating edit loop" not in traps:
            traps.append("oscillating edit loop")
        if "occurs 0 times" in res and "replace old-mismatch" not in traps:
            traps.append("replace old-mismatch")
        for ln in res.splitlines():
            s = ln.strip()
            if s.startswith(("- FAIL ", "- ERROR ", "FAIL:", "ERROR:")) and s not in fail_lines:
                fail_lines.append(s[:140])
    for ln in (last_test or "").splitlines():
        s = ln.strip()
        if s.startswith(("- FAIL ", "- ERROR ", "FAIL:", "ERROR:")) and s not in fail_lines:
            fail_lines.append(s[:140])
    parts = [f"Prior attempt ended `{end_reason}` after editing {', '.join(edited[:4]) or 'no files'}."]
    if traps:
        parts.append(f"Dead-end traps hit: {', '.join(traps)}.")
    if fail_lines:
        parts.append("Unresolved failures:\n" + "\n".join(fail_lines[-3:]))
    parts.append("Do NOT repeat the failed approach above; address the failing test(s) directly.")
    return "\n".join(parts)[:600]


_CONTRACT_HINT_CODES = ("EDIT-RETURN-ARITY", "EDIT-ANCHORED-REGEX", "EDIT-VARARG-SIG")
_EXT_FAIL_MARKERS = ("Traceback", "Error:", "Segmentation fault", "FAILED", "timed out", "REPEAT-STALL", "NO-OP:")


def _is_edit_step(step: object) -> bool:
    act = getattr(step, "action", "") or ""
    if act in _EDIT_ACTIONS:
        return True
    args = getattr(step, "args", None) or {}
    return isinstance(args, dict) and "path" in args and ("content" in args or "old" in args)


def _is_failed_exec(result: str) -> bool:
    head = result.lstrip()
    if head.startswith("exit ") and not head.startswith(("exit 0\n", "exit 0 ", "exit 0")):
        return True
    return any(m in result for m in _EXT_FAIL_MARKERS)


def should_auto_think(steps: Sequence[object], history) -> bool:
    """Item #26: True when No-Think is thrashing on the same failing test, stuck on a contract hint, or failing in extension loops."""
    recent = list(steps[-8:])
    checks = getattr(history, "_checks", None) or []
    if not checks:
        # Extension-driven runs without `run_tests` history: flip Think-ON on repeated edit+fail thrash or consecutive failures
        if len(recent) < 4:
            return False
        if any("REPEAT-STALL" in str(getattr(s, "result", "") or "") for s in recent[-2:]):
            return True
        fails = sum(1 for s in recent[-4:] if _is_failed_exec(str(getattr(s, "result", "") or "")))
        if fails >= 2:
            return True
        edits = sum(1 for s in recent if _is_edit_step(s))
        any_fail = any(_is_failed_exec(str(getattr(s, "result", "") or "")) for s in recent)
        return edits >= 3 and any_fail
    if checks[-1].passed:
        return False
    if any(any(code in str(getattr(s, "result", "") or "") for code in _CONTRACT_HINT_CODES) for s in recent[-3:]):
        return True
    if len(checks) < 2:
        return False
    shared_fail = set(checks[-1].failing) & set(checks[-2].failing)
    if not shared_fail:
        return False
    file_edits: dict[str, int] = {}
    for s in recent:
        if _is_edit_step(s):
            path = str((getattr(s, "args", None) or {}).get("path") or "")
            if path:
                file_edits[path] = file_edits.get(path, 0) + 1
    return any(cnt >= 3 for cnt in file_edits.values())


def select_step_model(model, *, length_cutoffs: int, auto_think: bool, steps: Sequence[object], history):
    """Choose the step's model profile: 1-step No-Think fallback on cutoff, or on-the-fly Think-ON on edit-thrash."""
    if not hasattr(model, "with_profile"):
        return model
    if length_cutoffs > 0:
        return model.with_profile(False, None, "cutoff_fallback")
    if auto_think and should_auto_think(steps, history):
        return model.with_profile(True, None, "auto_think")
    return model
