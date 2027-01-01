"""Failure capture (`F-###`), immutable repair contracts, bounded scoped repair, and permanent regression promotion.

Two hard guardrails are enforced in code:
1. Hard cap on repair retries (`MAX_REPAIR_RETRIES = 2`, clamped to 1..2).
2. Immutable `F-###` contract: SHA-256 lock over verification command, assertion diff,
   edge-case trigger, and violated `D-###` rules so repair cannot weaken the gate.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import is_dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from .ast_index import index_workspace, load_ast_anchors, slice_ast_context
from .scope_heal import apply_scope_heal
from .slice_decisions import log_decision, query_decisions

FAILURES_FILE = ".locarness/failures.json"
REGRESSIONS_DIR = ".locarness/edge_regressions"
MAX_REPAIR_RETRIES = 2

_FAIL_HEADER_RE = re.compile(r"(?m)^(?:FAIL|ERROR):\s+(.+)$")
_PYTEST_FAIL_RE = re.compile(r"(?m)^FAILED\s+([^\s]+)")
_ASSERT_LINE_RE = re.compile(r"(?m)^(AssertionError:.*|E\s+assert .*|assertion `.*` failed.*|left:.*|right:.*)$")
_COMPILER_ERR_RE = re.compile(r"(?m)^.*(?:error:|error\[E\d+\]|undefined reference).*$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_failures(ws: Path) -> list[dict]:
    p = ws / FAILURES_FILE
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_failures(ws: Path, records: list[dict]) -> Path:
    p = ws / FAILURES_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    return p


def get_failure(ws: Path, failure_id: str) -> dict | None:
    fid = failure_id.strip().upper()
    return next((r for r in load_failures(ws) if r.get("id") == fid), None)


def contract_hash(verification_cmd: str, assertion_diff: str, edge_case: str, violated_decisions: list[str]) -> str:
    """Deterministic SHA-256 hash locking the immutable `F-###` repair contract."""
    payload = json.dumps({
        "verification_cmd": verification_cmd.strip(),
        "assertion_diff": assertion_diff.strip(),
        "edge_case": edge_case.strip(),
        "violated_decisions": sorted(set(violated_decisions)),
    }, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def extract_assertion_diff(output: str) -> tuple[str, str]:
    """Parse failing test name and concise expected-vs-actual assertion diff from test/compiler output."""
    test_name = ""
    if m := _FAIL_HEADER_RE.search(output):
        test_name = m.group(1).strip()
    elif m := _PYTEST_FAIL_RE.search(output):
        test_name = m.group(1).strip()
    assert_lines = [m.group(1).strip() for m in _ASSERT_LINE_RE.finditer(output)]
    if assert_lines:
        diff = "\n".join(assert_lines[:8])
    else:
        comp_lines = [m.group(0).strip() for m in _COMPILER_ERR_RE.finditer(output)]
        if comp_lines:
            diff = "\n".join(comp_lines[:16])
        else:
            tail = [ln for ln in output.strip().splitlines() if ln.strip()][-10:]
            diff = "\n".join(tail)
    return test_name, diff[:2000]


def _resolve_touched_anchors(ws: Path, touched_files: list[str], explicit_anchors: list[str] | None, test_output: str = "") -> list[str]:
    if explicit_anchors:
        return [a.strip() for a in explicit_anchors if a.strip()]
    idx = index_workspace(ws)
    anchors: list[str] = []
    for f in touched_files:
        clean = f.strip().lstrip("./").rstrip("/")
        prefix = f"{clean}/"
        syms = [s["anchor"] for s in idx.get("symbols", []) if s["file"] == clean or ((ws / clean).is_dir() and s["file"].startswith(prefix))]
        if syms and test_output:
            syms.sort(key=lambda a: (0 if a.split(":")[1].split("#")[0] in test_output else 1))
        if syms:
            anchors.extend(syms[:12])
        else:
            anchors.append(f"file:{clean}")
    return anchors


def _violated_decisions(ws: Path, touched_files: list[str], explicit: list[str] | None) -> list[str]:
    found = list(explicit or [])
    for f in touched_files:
        res = query_decisions(ws, file=f)
        for d in res.get("decisions", []):
            did = d.get("id", "")
            if did and did not in found:
                found.append(did)
    return found


def capture_failure(ws: Path, *, slice_title: str, touched_files: list[str], verification_cmd: str, test_output: str,
                    edge_case: str = "", anchors: list[str] | None = None, violated_decisions: list[str] | None = None,
                    max_retries: int = MAX_REPAIR_RETRIES, model_info: dict | None = None, initial_diff: str = "",
                    original_goal: str = "", file_snapshots: dict[str, str] | None = None) -> dict:
    """Capture a compact `F-###` failure artifact with an immutable contract hash and bounded retry cap."""
    records = load_failures(ws)
    fid = f"F-{len(records) + 1:03d}"
    capped = max(1, min(int(max_retries), MAX_REPAIR_RETRIES))
    failing_test, diff = extract_assertion_diff(test_output)
    resolved_anchors = _resolve_touched_anchors(ws, touched_files, anchors, test_output=test_output)
    violated = _violated_decisions(ws, touched_files, violated_decisions)
    edge = edge_case.strip() or failing_test or slice_title
    chash = contract_hash(verification_cmd, diff, edge, violated)
    cap_diff = initial_diff or checkpoint_workspace_diff(ws)
    snaps = snapshot_touched_files(ws, touched_files) if file_snapshots is None else dict(file_snapshots)
    attempts = []
    if cap_diff or test_output:
        attempts.append({
            "attempt": 0,
            "diff": cap_diff[:4000],
            "error": test_output.strip()[-2500:],
            "passed": False,
            "at": _now(),
        })
    rec = {
        "id": fid,
        "slice_title": slice_title.strip(),
        "original_goal": original_goal.strip()[:6000],
        "touched_files": list(touched_files),
        "file_snapshots": snaps,
        "best_error_count": count_error_lines(test_output),
        "anchors": resolved_anchors,
        "failing_test": failing_test,
        "assertion_diff": diff,
        "violated_decisions": violated,
        "edge_case": edge,
        "verification_cmd": verification_cmd.strip(),
        "contract_hash": chash,
        "max_retries": capped,
        "retries_used": 0,
        "attempts": attempts,
        "model_info": model_info or {},
        "status": "open",
        "created_at": _now(),
    }
    records.append(rec)
    save_failures(ws, records)
    return rec


def check_repair_guardrails(record: dict, *, verification_cmd: str | None = None) -> tuple[bool, str]:
    """Enforce both hard guardrails: retry cap and immutable `F-###` contract."""
    expected_hash = contract_hash(
        verification_cmd if verification_cmd is not None else record["verification_cmd"],
        record["assertion_diff"],
        record["edge_case"],
        record["violated_decisions"],
    )
    if expected_hash != record["contract_hash"]:
        return False, f"{record['id']} contract mutation refused: verification gate and assertions are immutable during repair"
    if int(record.get("retries_used", 0)) >= int(record.get("max_retries", MAX_REPAIR_RETRIES)):
        return False, f"{record['id']} reached hard repair retry cap ({record['retries_used']}/{record['max_retries']}); escalate"
    return True, "ok"


def record_repair_attempt(ws: Path, failure_id: str, *, diff: str, error_output: str, passed: bool,
                          verification_cmd: str | None = None, file_snapshots: dict[str, str] | None = None) -> dict:
    """Record one bounded repair attempt against `F-###`, enforcing both guardrails."""
    records = load_failures(ws)
    fid = failure_id.strip().upper()
    rec = next((r for r in records if r["id"] == fid), None)
    if rec is None:
        raise ValueError(f"unknown failure id: {failure_id!r}")
    ok, reason = check_repair_guardrails(rec, verification_cmd=verification_cmd)
    if not ok:
        raise RuntimeError(reason)
    rec["retries_used"] = int(rec.get("retries_used", 0)) + 1
    cap_diff = diff or checkpoint_workspace_diff(ws)
    rec["attempts"].append({
        "attempt": rec["retries_used"],
        "diff": cap_diff[:4000],
        "error": error_output.strip()[-2500:],
        "passed": bool(passed),
        "at": _now(),
    })
    snaps = snapshot_touched_files(ws, rec.get("touched_files", [])) if file_snapshots is None else dict(file_snapshots)
    err_cnt = count_error_lines(error_output)
    if snaps and (not rec.get("file_snapshots") or err_cnt <= int(rec.get("best_error_count", 999999))):
        rec["file_snapshots"] = snaps
        rec["best_error_count"] = err_cnt
    if passed:
        rec["status"] = "repaired"
    elif rec["retries_used"] >= rec["max_retries"]:
        rec["status"] = "cap_reached"
    save_failures(ws, records)
    return rec


def build_repair_brief(ws: Path, record: dict, *, original_goal: str = "", max_goal_chars: int = 1800, max_ast_chars: int = 1800) -> str:
    """Construct a compact, refreshed scoped-repair brief (latest attempt error + focused AST slice + immutable contract)."""
    ctx = slice_ast_context(ws, record.get("anchors") or record.get("touched_files", []), hops=1, max_chars=max_ast_chars)
    parts = [
        f"SCOPED REPAIR FOR {record['id']} ({record['slice_title']})",
        f"Edge case: {record['edge_case']}",
        f"Immutable verification gate: `{record['verification_cmd']}`",
        f"Violated decisions: {', '.join(record['violated_decisions']) or '(none)'}",
        "Failing assertion diff:\n" + str(record["assertion_diff"])[:1000],
    ]
    attempts = record.get("attempts") or []
    if len(attempts) > 1 and (latest_err := str(attempts[-1].get("error") or "").strip()):
        parts.append(f"Latest attempt error (try {attempts[-1].get('attempt', len(attempts) - 1)}):\n" + latest_err[-1200:])
    if original_goal.strip():
        parts.append("Original slice specification (preserve all requirements):\n" + original_goal.strip()[:max_goal_chars])
    if ctx["snippets"]:
        parts.append("Target AST slice:\n" + "\n\n".join(f"### {s['anchor']} ({s['lines']})\n```\n{s['code']}\n```" for s in ctx["snippets"]))
    if ctx["callers_1hop"]:
        parts.append("1-hop callers:\n" + "\n".join(f"- {c}" for c in ctx["callers_1hop"][:8]))
    if ctx["callees_1hop"]:
        parts.append("1-hop callees:\n" + "\n".join(f"- {c}" for c in ctx["callees_1hop"][:8]))
    return "\n\n".join(parts)


def promote_regression(
    ws: Path,
    failure_id: str,
    root_cause: str,
    *,
    test_code: str = "",
    topic: str = "regressions",
) -> dict:
    """Promote a repaired `F-###` into a permanent edge-regression test + governing `D-###` decision."""
    records = load_failures(ws)
    fid = failure_id.strip().upper()
    rec = next((r for r in records if r["id"] == fid), None)
    if rec is None:
        raise ValueError(f"unknown failure id: {failure_id!r}")
    if rec.get("status") not in ("repaired", "promoted"):
        raise RuntimeError(f"{fid} must pass repair verification before promotion (status={rec.get('status')!r})")

    reg_dir = ws / REGRESSIONS_DIR
    reg_dir.mkdir(parents=True, exist_ok=True)
    test_path = reg_dir / f"test_{fid.lower().replace('-', '_')}.py"
    if test_code.strip():
        test_path.write_text(test_code.rstrip() + "\n", encoding="utf-8")
    else:
        body = (
            f'"""Permanent regression promoted from {fid}: {rec["edge_case"]}"""\n'
            f"# Verification gate: {rec['verification_cmd']}\n"
            f"# Root cause: {root_cause.strip()}\n"
            f"# Anchors: {', '.join(rec.get('anchors', []))}\n"
        )
        test_path.write_text(body, encoding="utf-8")

    touches = list(dict.fromkeys([f"file:{f}" for f in rec.get("touched_files", [])] + list(rec.get("anchors", [])[:6])))
    dec = log_decision(
        ws,
        title=f"Prevent regression {fid}: {rec['edge_case'][:80]}",
        body=f"Root cause: {root_cause.strip()}\nFailing assertion: {rec['assertion_diff'][:400]}\nGate: `{rec['verification_cmd']}`",
        topic=topic,
        touches=touches,
    )
    dec_id = dec.get("id") or dec.get("decision_id", "")
    rec["status"] = "promoted"
    rec["promoted_decision"] = dec_id
    rec["promoted_test"] = test_path.relative_to(ws).as_posix()
    save_failures(ws, records)
    return {"ok": True, "failure_id": fid, "decision_id": dec_id, "anchor": dec.get("anchor", ""), "regression_test": rec["promoted_test"]}


from .repair_adapt import (
    adapt_repair_config,
    build_checkpoint_resume_note,
    checkpoint_workspace_diff,
    count_error_lines,
    detect_loop_collapse,
    extract_last_test_output,
    extract_last_written_snapshots,
    snapshot_touched_files,
)


def run_slice_repair(ws: Path, store, model, rc, slice_def: dict, failed_out, chosen_coder: str,
                     *, run_fn, escalate_fn, max_retries: int = MAX_REPAIR_RETRIES, self_rescue: bool = True) -> dict:
    """Capture `F-###`, run bounded AST-scoped repair (1..2 tries, immutable contract), promote or escalate."""
    step_rows = store.run_steps(failed_out.run_id) if getattr(failed_out, "run_id", None) else []
    step_results = [str(r["result"] or "") for r in step_rows]
    if failed_out.last_test:
        step_results.append(str(failed_out.last_test))
    inv_steps = sum(1 for r in step_rows if not r["valid"])
    loop_info = detect_loop_collapse(step_rows, step_results)
    repair_rc, adapted = adapt_repair_config(rc, step_results, invalid_steps=inv_steps, step_rows=step_rows)
    repair_rc, widened = apply_scope_heal(ws, repair_rc, slice_def, [dict(r) for r in step_rows])
    if widened:
        adapted.append(f"widened_write_roots:{','.join(widened)}")
    if is_dataclass(repair_rc) and not isinstance(repair_rc, type) and hasattr(repair_rc, "accept_must_fail"):
        repair_rc = replace(repair_rc, accept_must_fail=False)
    default_hooks = ["prove", "minimap"] if (ws / "tests_proof").is_dir() else ["minimap"]
    repair_hooks = list(slice_def["hooks"]) if slice_def.get("hooks") is not None else default_hooks
    resume_note = build_checkpoint_resume_note(ws, loop_info)

    real_err = extract_last_test_output(step_rows, failed_out.last_test or str(failed_out.report.get("model_said") or failed_out.report.get("summary") or failed_out.end_reason))
    snaps = extract_last_written_snapshots(step_rows, list(slice_def["write_roots"])) or snapshot_touched_files(ws, list(slice_def["write_roots"]))
    rec = capture_failure(
        ws, slice_title=slice_def["title"], touched_files=list(slice_def["write_roots"]),
        verification_cmd=slice_def["accept_cmd"], test_output=real_err, max_retries=max_retries,
        model_info={"coder": chosen_coder, "context_tokens": getattr(rc, "context_tokens", None), "adapted": adapted},
        original_goal=str(slice_def.get("goal") or slice_def.get("body") or ""), file_snapshots=snaps,
    )
    fid, last_out = rec["id"], failed_out
    from .ratchet import BestCheckpoint, ratchet_observe
    best, sb = BestCheckpoint(ws), getattr(repair_rc, "sandbox", {})
    ratchet_observe(best, slice_def["accept_cmd"], hooks=repair_hooks, sandbox=sb, label="pre-repair")
    for attempt_no in range(1, rec["max_retries"] + 1):
        brief = build_repair_brief(ws, rec, original_goal=str(slice_def.get("goal") or slice_def.get("body") or "")) + resume_note
        item_id = store.add_item(f"Repair {fid} (try {attempt_no}): {slice_def['title']}", brief, primary="slice", accept=slice_def["accept_cmd"], budget=max(8, int(slice_def.get("budget") or getattr(rc, "budget", 12))), author="user", hooks=repair_hooks)
        store.set_status(item_id, "approved", note=f"scoped repair {fid} try {attempt_no}")
        last_out = run_fn(store, model, item_id, ws, repair_rc, project=ws)
        passed = last_out.end_reason == "accepted"
        rep_rows = store.run_steps(last_out.run_id) if getattr(last_out, "run_id", None) else []
        rep_err = extract_last_test_output(rep_rows, last_out.last_test or last_out.end_reason)
        rep_snaps = extract_last_written_snapshots(rep_rows, list(slice_def["write_roots"])) or None
        rec = record_repair_attempt(ws, fid, diff="", error_output=rep_err, passed=passed, verification_cmd=slice_def["accept_cmd"], file_snapshots=rep_snaps)
        if passed:
            return {"repaired": True, "failure_id": fid, "outcome": last_out, "promotion": promote_regression(ws, fid, root_cause=f"Fixed in scoped repair attempt {attempt_no}"), "adapted": adapted}
        ratchet_observe(best, slice_def["accept_cmd"], hooks=repair_hooks, sandbox=sb, label=f"try-{attempt_no}")
        best.restore_best()
    esc = escalate_fn(ws, fid)
    if self_rescue:
        from .escalation import try_local_self_rescue
        if rescued := try_local_self_rescue(ws, store, model, repair_rc, slice_def, rec, esc, run_fn=run_fn, build_brief_fn=build_repair_brief, promote_fn=promote_regression, repair_hooks=repair_hooks, adapted=adapted):
            return rescued
        ratchet_observe(best, slice_def["accept_cmd"], hooks=repair_hooks, sandbox=sb, label="self-rescue")
        best.restore_best()
    return {"repaired": False, "failure_id": fid, "outcome": last_out, "escalation": esc, "adapted": adapted}


def post_slice_phase2(
    ws: Path,
    store,
    model,
    rc,
    slice_def: dict,
    out,
    chosen_coder: str,
    *,
    run_fn,
    escalate_fn,
    max_retries: int = MAX_REPAIR_RETRIES,
) -> dict | None:
    """Unified MCP post-slice Phase 2 routine: repair failed slices, or auto-run edge_audit on accepted Python slices."""
    if out.end_reason != "accepted":
        return run_slice_repair(ws, store, model, rc, slice_def, out, chosen_coder, run_fn=run_fn, escalate_fn=escalate_fn, max_retries=max_retries)
    py_roots = [r for r in slice_def.get("write_roots", []) if r.endswith(".py") or (ws / r).is_dir()]
    if not py_roots or not hasattr(model, "complete"):
        return None
    from types import SimpleNamespace
    from .edge_audit import cleanup_edge_audit, run_edge_audit

    try:
        edge = run_edge_audit(ws, model, slice_def.get("goal", ""), list(slice_def["write_roots"]), slice_def["accept_cmd"])
    except Exception:
        return None
    if edge.get("status") != "failed":
        return None
    failed_out = SimpleNamespace(end_reason="edge_audit_failed", last_test=edge["output"], report={}, files_changed=out.files_changed)
    edge_slice = {**slice_def, "accept_cmd": edge["verify_cmd"]}
    try:
        rep = run_slice_repair(ws, store, model, rc, edge_slice, failed_out, chosen_coder, run_fn=run_fn, escalate_fn=escalate_fn, max_retries=max_retries)
    finally:
        cleanup_edge_audit(ws)
    rep["edge_audit"] = {"status": "failed", "cases": edge.get("cases", [])}
    return rep
