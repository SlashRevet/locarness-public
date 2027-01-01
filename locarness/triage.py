"""Triage Trinity failure classifier (`triage.py`).

Routes failed runs across the three empirical failure classes observed in `project.db`:
1. `missing_scope`     -> heal `write_roots` / missing link sources first (`scope_heal.py`).
2. `missing_knowledge` -> stop early and report missed `read_ref` queries or zero-edit read-loops.
3. `too_big`           -> break into 2-4 incremental passes (`autosplit.py`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .autosplit import DEFAULT_AUTOSPLIT_DEPTH, should_autosplit
from .editcheck import LANDED
from .feedback import is_failed_check_output
from .rewrite_split import detect_large_rewrite
from .run_types import EDITS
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
        if any(p in res for p in ("no matching", "no section matched", "no reference", "0 hits")):
            q = ""
            try:
                raw_c = json.loads(row.get("call") or "{}")
                c_args = (raw_c.get("call") or {}).get("args") if isinstance(raw_c, dict) and isinstance(raw_c.get("call"), dict) else raw_c
                q = str((c_args or {}).get("query") or "").strip()
            except Exception:
                pass
            label = q or "<unknown query>"
            if label not in missed:
                missed.append(label)
    return missed


def _read_edit_counts(step_rows: list[dict]) -> tuple[int, int]:
    reads = sum(1 for r in step_rows if r.get("action") in _READ_ACTIONS)
    edits = sum(1 for r in step_rows if r.get("action") in EDITS)
    return reads, edits


_LANDED_PREFIXES = LANDED
_COMPILE_ERR_MARKERS = ("error:", "syntaxerror", "undefined reference", "cannot find symbol")


def _edited_and_failed_gate(step_rows: list[dict]) -> bool:
    """Item #18: True when the run landed at least one valid edit and the latest `run_tests`
    after an edit compiled cleanly (no compile/link/syntax error) yet failed the runtime/proof gate."""
    first_edit_idx = -1
    for i, row in enumerate(step_rows):
        if row.get("action") in EDITS and str(row.get("result") or "").startswith(_LANDED_PREFIXES):
            first_edit_idx = i
            break
    if first_edit_idx < 0:
        return False
    test_rows = [r for r in step_rows[first_edit_idx + 1 :] if r.get("action") == "run_tests"]
    if not test_rows:
        return False
    res = str(test_rows[-1].get("result") or "")
    low = res.lower()
    if any(m in low for m in _COMPILE_ERR_MARKERS):
        return False
    return is_failed_check_output(res) or "segfault" in low or "speicherzugriffsfehler" in low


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
    """Progress-aware execution budget extension (Item #8 / #37): grant one bounded extension when a
    normal-sized run (`budget >= 10`) hits its step limit with active forward momentum (fresh landed edit
    with 0 circles, or strictly shrinking test failures with <= 1 circle)."""
    circles = getattr(run, "circles", 0)
    if run.budget < 10 or circles >= 2:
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
    entries = (
        getattr(getattr(run, "history", None), "checks", None)
        or getattr(getattr(run, "history", None), "entries", None)
        or getattr(getattr(run, "history", None), "_entries", None)
        or []
    )
    shrinking = (
        len(entries) >= 2
        and len(getattr(entries[-1], "failing", ())) > 0
        and len(getattr(entries[-1], "failing", ())) < len(getattr(entries[-2], "failing", ()))
    )
    if shrinking:
        return extra
    return extra if (landed and circles == 0) else 0


_MICRO_COT_PROMPT = (
    'MICRO-COT: Before choosing your next action, use the "note" field for a brief 3-4 sentence check '
    "(<= 120 words): (1) exact root cause or invariant from what you just saw, "
    "(2) edge cases, imports, or callers to check, (3) the exact minimal change you will make next."
)
_READ_ACTIONS = frozenset({"read_file", "read_part", "find_symbol", "grep", "list_dir", "read_ref"})
_EDIT_ACTIONS = EDITS
_FAIL_TOKENS = ("FAIL", "FAILED", "Error", "Traceback", "AssertionError", "LOOP:", "Files returned to the exact state", "not found", "only files under", "UNDEFINED_NAME", "nothing changed")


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
        if ("LOOP:" in res or "Files returned to the exact state" in res) and "oscillating edit loop" not in traps:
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


_CONTRACT_HINT_CODES = ("EDIT-RETURN-ARITY", "EDIT-ANCHORED-REGEX", "EDIT-VARARG-SIG", "changed return tuple size", "signature changed from", "anchored regex")
_EXT_FAIL_MARKERS = ("Traceback", "Error:", "Segmentation fault", "FAILED", "timed out", "REPEAT-STALL", "NO-OP:")


def _error_tag(result: str) -> str:
    """Classify repeated guard/rejection errors for Post-Error Blindness detection (Observation A)."""
    r = result or ""
    if "nothing changed:" in r:
        return "noop"
    if "would not parse:" in r or "uses undefined `" in r:
        return "syntax"
    if "occurs 0 times" in r or "invalid line range" in r:
        return "old_miss"
    if "Already read this exact" in r:
        return "reread"
    if "too big to show whole" in r:
        return "too_big"
    if "only files under " in r or "invalid path:" in r:
        return "outside"
    if "invalid action:" in r:
        return "invalid_action"
    return ""


def post_error_tail(steps: Sequence[object]) -> str:
    """Prominent prompt-tail alert when the last 2 steps hit the exact same guard/rejection error."""
    if len(steps) < 2:
        return ""
    t1 = _error_tag(str(getattr(steps[-1], "result", "") or ""))
    t2 = _error_tag(str(getattr(steps[-2], "result", "") or ""))
    if not t1 or t1 != t2:
        return ""
    return f"\n[ALERT: Your last 2 steps failed with the exact same error ({t1}). Do NOT repeat that call — change your approach, target file, or arguments now.]"


def stuck_file_nudge(steps: Sequence[object], writable_paths: Sequence[str], *, red: bool = True, current_path: str = "", ws: Path | None = None) -> str:
    """Neutral observed-fact nudge when 3+ consecutive landed edits hit the same file while other writable files are untouched."""
    if not red or len(writable_paths) < 2:
        return ""
    landed = [
        str((getattr(s, "args", None) or {}).get("path") or "")
        for s in steps
        if _is_edit_step(s) and str(getattr(s, "result", "") or "").startswith(("replaced in ", "replaced lines ", "wrote ", "appended "))
    ]
    if current_path:
        landed.append(current_path)
    if len(landed) < 3 or len(set(landed[-3:])) != 1:
        return ""
    stuck = landed[-1]
    if len(landed) >= 4 and landed[-4] == stuck:
        return ""
    touched = set(landed)
    untouched = [p for p in writable_paths if p not in touched]
    if not untouched:
        return ""
    if ws is not None and stuck.endswith(".py"):
        stem = Path(stuck).stem
        def _ref_rank(p: str) -> tuple[int, str]:
            try:
                txt = (ws / p).read_text(encoding="utf-8", errors="ignore")
                return (0 if re.search(rf"\b{re.escape(stem)}\b", txt) else 1, p)
            except OSError:
                return (1, p)
        untouched.sort(key=_ref_rank)
    return f"\n[MULTI-FILE NOTE: You edited {stuck} 3+ times in a row while {', '.join(untouched[:4])} have not been updated yet — check whether remaining failures belong to another file.]"


def _is_edit_step(step: object) -> bool:
    act = getattr(step, "action", "") or ""
    if act in _EDIT_ACTIONS or act == "replace_lines":
        return True
    args = getattr(step, "args", None) or {}
    return isinstance(args, dict) and "path" in args and ("content" in args or "old" in args or "start_line" in args)


def _is_failed_exec(result: str) -> bool:
    return is_failed_check_output(result) or any(m in result for m in _EXT_FAIL_MARKERS)


def should_auto_think(steps: Sequence[object], history) -> bool:
    """Item #26: True when No-Think is thrashing on the same failing test, repeating identical errors, stuck on a contract hint, or failing in extension loops."""
    recent = list(steps[-8:])
    checks = getattr(history, "checks", None) or getattr(history, "_checks", None) or []
    is_green = bool(checks) and bool(getattr(checks[-1], "green", getattr(checks[-1], "passed", False)))
    if len(recent) >= 2 and not is_green:
        t1 = _error_tag(str(getattr(recent[-1], "result", "") or ""))
        t2 = _error_tag(str(getattr(recent[-2], "result", "") or ""))
        if t1 and t1 == t2:
            return True
        a1, a2 = getattr(recent[-1], "action", ""), getattr(recent[-2], "action", "")
        if a1 in ("run_tests", "read_file", "read_part", "done") and a1 == a2 and getattr(recent[-1], "args", None) == getattr(recent[-2], "args", None):
            return True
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
    if is_green:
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


def select_step_model(model, *, length_cutoffs: int, auto_think: bool, steps: Sequence[object], history, is_continue: bool = False, think_cooldown: int = 0):
    """Choose the step's model profile: No-Think on continue/cutoff/cooldown, or Think-ON on edit-thrash."""
    if not hasattr(model, "with_profile"):
        return model
    if is_continue:
        return model.with_profile(False, None, "continue_json")
    if length_cutoffs > 0:
        return model.with_profile(False, None, "cutoff_fallback")
    if think_cooldown > 0:
        return model
    if auto_think and should_auto_think(steps, history):
        return model.with_profile(True, None, "auto_think")
    return model
