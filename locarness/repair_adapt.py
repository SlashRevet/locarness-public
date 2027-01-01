"""Adaptive repair configuration and loop-collapse checkpoint-resume helpers."""
from __future__ import annotations

import json
import subprocess
from dataclasses import is_dataclass, replace
from pathlib import Path

from .llm import Sampling
from .run_types import EDITS

_EDIT_ACTIONS = EDITS
_READ_ACTIONS = frozenset({"read_file", "read_part", "grep", "find_symbol", "read_ref"})
_DIFF_CAP = 3500


def detect_loop_collapse(
    step_rows: list[dict] | None,
    step_results: list[str],
) -> dict[str, object]:
    """Detect degenerate repetition loops (no-op edit loops, LOOP-5 repeats, or read-only loops)."""
    blob = "\n".join(step_results)
    noop_hits = sum(1 for r in step_results if "nothing changed:" in r or "same as `old`" in r)
    if noop_hits >= 2:
        return {"detected": True, "kind": "noop_edit", "evidence": f"{noop_hits} repeated no-op edits"}
    if "LOOP-5:" in blob:
        return {"detected": True, "kind": "repeat_step", "evidence": "LOOP-5 exact step repetition"}
    rows = step_rows or []
    if len(rows) >= 4:
        def _val(r, key: str) -> str:
            try:
                return str(r[key] or "")
            except (KeyError, IndexError, TypeError):
                return ""
        actions = [_val(r, "action") for r in rows]
        edits = sum(1 for a in actions if a in _EDIT_ACTIONS)
        def _call_sig(r) -> str:
            raw = _val(r, "args") or _val(r, "call")
            try:
                obj = json.loads(raw)
                inner = obj.get("call", obj) if isinstance(obj, dict) else obj
                return json.dumps(inner, sort_keys=True)
            except Exception:
                return raw
        reads = [_call_sig(r) for r, a in zip(rows, actions) if a in _READ_ACTIONS]
        if edits == 0 and len(reads) >= 4 and len(set(reads)) < len(reads):
            return {"detected": True, "kind": "read_only", "evidence": f"{len(reads)} reads with 0 edits"}
    return {"detected": False, "kind": None, "evidence": ""}


def checkpoint_workspace_diff(ws: Path) -> str:
    """Return a bounded git diff of partial edits already present in `ws` (empty if clean or non-git)."""
    if not (ws / ".git").exists():
        return ""
    try:
        proc = subprocess.run(
            ["git", "-C", str(ws), "diff"],
            capture_output=True, text=True, timeout=15,
        )
    except Exception:
        return ""
    diff = (proc.stdout or "").strip()
    if len(diff) > _DIFF_CAP:
        return diff[:_DIFF_CAP] + f"\n... [truncated {len(diff) - _DIFF_CAP} chars]"
    return diff


def snapshot_touched_files(
    ws: Path,
    touched_files: list[str],
    *,
    max_file_chars: int = 12000,
    max_total_chars: int = 24000,
) -> dict[str, str]:
    """Capture text snapshots of existing `touched_files` inside `ws` before rollback."""
    root = ws.resolve()
    snaps: dict[str, str] = {}
    used = 0
    for rel in touched_files:
        clean = rel.strip().lstrip("./")
        if not clean:
            continue
        p = (root / clean).resolve()
        try:
            p.relative_to(root)
        except ValueError:
            continue
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        cap = min(max_file_chars, max_total_chars - used)
        if cap <= 0:
            break
        if len(text) > cap:
            text = text[:cap] + f"\n/* ... truncated {len(text) - cap} chars ... */\n"
        snaps[clean] = text
        used += len(text)
    return snaps


def count_error_lines(output: str) -> int:
    """Count compiler/test error lines in tool output for picking the best draft snapshot."""
    markers = ("error:", "error[E", "FAILED ", "AssertionError:", "undefined reference")
    return sum(1 for ln in output.splitlines() if any(m in ln for m in markers))


def extract_last_test_output(step_rows: list[dict] | None, fallback: str = "") -> str:
    """Recover full compiler/test output from the latest `run_tests`/`done` step when `last_test` is only `exit N`."""
    import json
    rows = step_rows or []
    for r in reversed(rows):
        try:
            action = str(r["action"] or "")
            res = str(r["result"] or "")
        except (KeyError, IndexError, TypeError):
            continue
        if action in ("run_tests", "done") and len(res.strip()) > len(fallback.strip()):
            return res.strip()
        if "error:" in res or "AssertionError:" in res or "FAILED " in res:
            return res.strip()
    return fallback


def extract_last_written_snapshots(
    step_rows: list[dict] | None,
    touched_files: list[str],
    *,
    max_file_chars: int = 12000,
) -> dict[str, str]:
    """Recover latest written content of `touched_files` from `write_file`/`replace` steps when workspace was rolled back."""
    import json
    allowed = {f.strip().lstrip("./") for f in touched_files}
    snaps: dict[str, str] = {}
    for r in step_rows or []:
        try:
            action = str(r["action"] or "")
            raw_call = str(r["call"] or "")
            res = str(r["result"] or "")
        except (KeyError, IndexError, TypeError):
            continue
        if action not in ("write_file", "replace") or "not applied:" in res or "occurs 0 times" in res:
            continue
        try:
            obj = json.loads(raw_call)
            inner = obj.get("call", obj)
            args = inner.get("args", inner) if isinstance(inner, dict) else {}
            path = str(args.get("path", "")).strip().lstrip("./")
        except Exception:
            continue
        if path not in allowed:
            continue
        if action == "write_file" and args.get("content"):
            snaps[path] = str(args["content"])[:max_file_chars]
        elif action == "replace" and path in snaps and args.get("old") and str(args["old"]) in snaps[path]:
            snaps[path] = snaps[path].replace(str(args["old"]), str(args.get("new", "")), 1)[:max_file_chars]
    return snaps


def build_checkpoint_resume_note(ws: Path, loop_info: dict[str, object]) -> str:
    """Build a fresh-context recovery note for a repair brief when loop collapse occurred."""
    if not loop_info.get("detected"):
        return ""
    kind = str(loop_info.get("kind") or "loop")
    diff = checkpoint_workspace_diff(ws)
    if diff:
        return (
            f"\n## Checkpoint Resume (Partial Progress Preserved — {kind})\n"
            "The previous attempt hit a repetition loop after making valid partial edits.\n"
            "Your dirty workspace diff is preserved below; do NOT rewrite everything from scratch —\n"
            "fix only the remaining failing test/assertion:\n"
            f"```diff\n{diff}\n```\n"
        )
    return (
        f"\n## Loop Recovery ({kind} detected)\n"
        "The previous attempt looped without making progress. Do NOT re-read the same files repeatedly;\n"
        "inspect the target AST slice above and emit your first concrete edit immediately.\n"
    )


def adapt_repair_config(
    rc,
    step_results: list[str],
    *,
    invalid_steps: int = 0,
    step_rows: list[dict] | None = None,
) -> tuple[object, list[str]]:
    """Auto-enable dark Locarness mitigations on the repair pass based on observed failure signatures."""
    blob = "\n".join(step_results)
    changes: dict[str, object] = {}
    notes: list[str] = []
    json_errs = sum(1 for r in step_results if "invalid JSON:" in r)
    if "invalid syntax at line 1, column 1" in blob or json_errs >= 2:
        if getattr(rc, "reply_form", "json") != "template":
            changes["reply_form"] = "template"
            changes["repair_turns"] = max(1, int(getattr(rc, "repair_turns", 0)))
            notes.append("reply_form=template")
    if "occurs 0 times" in blob or "error[E" in blob:
        if not getattr(rc, "numbered_parts", False):
            changes["numbered_parts"] = True
            notes.append("numbered_parts=True")
    if "cut off" in blob.lower() or "max_output" in blob.lower():
        if getattr(rc, "step_turns", "single") != "continue":
            changes["step_turns"] = "continue"
            notes.append("step_turns=continue")
    loop = detect_loop_collapse(step_rows, step_results)
    if loop["detected"]:
        kind = str(loop["kind"])
        notes.append(f"loop_collapse:{kind}")
        if getattr(rc, "sampling", None) is None:
            changes["sampling"] = Sampling(temperature=0.2)
            notes.append("temperature=0.2")
        if kind in ("noop_edit", "repeat_step") and not getattr(rc, "numbered_parts", False):
            changes["numbered_parts"] = True
            notes.append("numbered_parts=True")
    if changes and is_dataclass(rc) and not isinstance(rc, type):
        return replace(rc, **changes), notes
    return rc, notes
