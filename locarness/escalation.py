"""Self-contained cloud escalation bundle generator (`escalation_F-###.md`).

Emits a minimal, copy-pasteable / API-ready markdown bundle whenever a local
model reaches its hard repair retry cap:
- Local model & quant metadata
- Task & violated `D-###` contract
- Exact AST slice under active anchors + 1-hop caller/callee signatures ONLY
- Last 1-2 rejected local diffs + exact compiler/test tracebacks
- Immutable verification gate (`prove` command + `F-###` assertions)
- Strict output format instruction (unified diff or `write_roots` JSON)
"""
from __future__ import annotations

from pathlib import Path
import shlex

from .ast_index import slice_ast_context
from .repair import load_failures, save_failures
from .sandbox import run_in_sandbox
from .slice_decisions import query_decisions

ESCALATIONS_DIR = ".locarness/escalations"


def _decision_details(ws: Path, decision_ids: list[str]) -> list[str]:
    lines: list[str] = []
    for did in decision_ids:
        res = query_decisions(ws, decision_id=did)
        decs = res.get("decisions", [])
        if decs:
            d = decs[0]
            lines.append(f"- **{d['id']}** ({d.get('anchor', '')}): {d.get('title', '')} — {d.get('body', '')[:300]}")
        else:
            lines.append(f"- **{did}**")
    return lines


def _format_model_block(model_info: dict) -> str:
    if not model_info:
        return "- Model: `(unspecified)`"
    items = [f"- **{k}:** `{v}`" for k, v in model_info.items() if v not in (None, "")]
    return "\n".join(items) or "- Model: `(unspecified)`"


def _format_attempts(attempts: list[dict]) -> str:
    failed = [a for a in attempts if not a.get("passed")][-2:]
    if not failed:
        return "_No rejected local diffs recorded._"
    blocks: list[str] = []
    for a in failed:
        num = a.get("attempt", "?")
        diff = (a.get("diff") or "").strip() or "(no diff captured)"
        err = (a.get("error") or "").strip() or "(no traceback captured)"
        blocks.append(
            f"### Rejected Attempt {num}\n"
            f"**Diff:**\n```diff\n{diff}\n```\n\n"
            f"**Compiler / Test Traceback:**\n```\n{err}\n```"
        )
    return "\n\n".join(blocks)


def _latest_error(record: dict) -> str:
    failed = [str(a.get("error") or "").strip() for a in (record.get("attempts") or []) if not a.get("passed") and a.get("error")]
    return failed[-1] if failed else str(record.get("assertion_diff") or "")


def _fallback_source_blocks(ws: Path, record: dict, max_chars: int) -> str:
    """Include live or snapshotted target file contents when AST slicing finds no symbols (e.g. C/TS/new/dir roots)."""
    snaps = dict(record.get("file_snapshots") or {})
    root = ws.resolve()
    trace_blob = _latest_error(record)
    candidates: list[Path] = []
    for rel in record.get("touched_files") or []:
        clean = rel.strip().lstrip("./").rstrip("/")
        if clean in snaps:
            continue
        p = (root / clean).resolve()
        try:
            p.relative_to(root)
        except ValueError:
            continue
        if p.is_file():
            candidates.append(p)
        elif p.is_dir():
            files = sorted(c for c in p.rglob("*") if c.is_file() and "__pycache__" not in c.parts and not c.name.startswith("."))
            files.sort(key=lambda c: (0 if c.relative_to(root).as_posix() in trace_blob else 1, c.as_posix()))
            candidates.extend(files)
    for p in candidates:
        rel_key = p.relative_to(root).as_posix()
        if rel_key in snaps:
            continue
        try:
            snaps[rel_key] = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    if not snaps:
        return "_No matching AST symbols or source snapshots found; request specific file/line ranges if needed._"
    blocks: list[str] = []
    used = 0
    for rel, text in snaps.items():
        budget = max_chars - used
        if budget <= 200:
            break
        snippet = text if len(text) <= budget else text[:budget] + f"\n/* ... truncated {len(text) - budget} chars ... */"
        blocks.append(f"### `{rel}` (snapshot)\n```\n{snippet}\n```")
        used += len(snippet)
    return "\n\n".join(blocks)


_LOCALS_PROBE = """
import sys, traceback, unittest
suite = unittest.defaultTestLoader.discover(sys.argv[1], top_level_dir='.')
class _R(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.items = []
    def _cap(self, test, err):
        if len(self.items) >= 2:
            return
        te = traceback.TracebackException(*err, capture_locals=True)
        ws_frames = [f for f in te.stack if '/unittest/' not in f.filename and '/importlib/' not in f.filename]
        fr = ws_frames[-1] if ws_frames else (te.stack[-1] if te.stack else None)
        if not fr:
            return
        locs = ', '.join(f'{k}={v[:60]}' for k, v in list((fr.locals or {}).items())[:8] if not k.startswith('__'))
        etype = getattr(te, 'exc_type_str', None) or getattr(te.exc_type, '__name__', 'Error')
        self.items.append(f'- {test.id()}: {fr.filename}:{fr.lineno} ({etype}: {te})\\n  locals: {locs}')
    def addError(self, test, err): self._cap(test, err)
    def addFailure(self, test, err): self._cap(test, err)
r = _R(); suite.run(r)
print('\\n'.join(r.items))
""".strip()


def _capture_crash_locals(ws: Path, verify_cmd: str) -> str:
    """Run a 1-shot read-only unittest locals probe to expose exact runtime variable values at failing lines."""
    if "unittest" not in (verify_cmd or ""):
        return ""
    parts = verify_cmd.split()
    primary = parts[parts.index("-s") + 1] if "-s" in parts and parts.index("-s") + 1 < len(parts) else "tests"
    for tdir in dict.fromkeys([primary, "tests_proof", "tests_regress"]):
        if not (ws / tdir).is_dir():
            continue
        try:
            res = run_in_sandbox(f"python3 -c {shlex.quote(_LOCALS_PROBE)} {shlex.quote(tdir)}", ws, timeout=15)
            lines = [ln for ln in (res.output or "").splitlines() if ln.startswith(("- ", "  locals: "))]
            if lines:
                return "\n".join(lines)[:1500]
        except Exception:
            continue
    return ""


def _render_source_section(ws: Path, record: dict, ctx: dict, max_ast_chars: int) -> str:
    failing_snaps = _fallback_source_blocks(ws, record, min(max_ast_chars, 5000))
    extra = [s for s in ctx["snippets"] if f"### `{s['anchor'].split(':')[1]}`" not in failing_snaps]
    ast_only = "\n\n".join(f"### `{s['anchor']}` ({s['lines']})\n```\n{s['code']}\n```" for s in extra)
    if not ast_only:
        return failing_snaps
    return f"{failing_snaps}\n\n{ast_only}" if failing_snaps.startswith("### ") else ast_only


def render_escalation_md(ws: Path, record: dict, *, max_ast_chars: int = 10000) -> str:
    """Render the self-contained `escalation_F-###.md` markdown prompt for a cloud model."""
    fid = record["id"]
    ctx = slice_ast_context(ws, record.get("anchors") or record.get("touched_files", []), hops=1, max_chars=max_ast_chars)
    dec_lines = _decision_details(ws, record.get("violated_decisions") or [])
    ast_blocks = _render_source_section(ws, record, ctx, max_ast_chars)
    callers = "\n".join(f"- `{c}`" for c in ctx["callers_1hop"]) or "- `(none)`"
    callees = "\n".join(f"- `{c}`" for c in ctx["callees_1hop"]) or "- `(none)`"
    allowed_roots = ", ".join(f"`{f}`" for f in record.get("touched_files", [])) or "`(see anchors)`"
    orig_goal = (record.get("original_goal") or "").strip()
    goal_section = f"\n- **Original slice specification:**\n```\n{orig_goal[:14000]}\n```\n" if orig_goal else ""

    crash_locals = _capture_crash_locals(ws, str(record.get("verification_cmd") or ""))
    locals_block = f"\n- **Runtime Crash Locals (live sandbox probe):**\n```\n{crash_locals}\n```\n" if crash_locals else ""

    return f"""# Cloud Escalation Bundle — {fid}

## 1. Local Model & Quant Metadata
{_format_model_block(record.get("model_info") or {})}
- **Retries exhausted:** `{record.get("retries_used", 0)} / {record.get("max_retries", 2)}`

## 2. Task & Violated Contract
- **Failure ID:** `{fid}`
- **Slice:** {record.get("slice_title", "")}
- **Triggering edge case:** {record.get("edge_case", "")}
- **Allowed write roots:** {allowed_roots}
- **Active AST anchors:** {", ".join(f"`{a}`" for a in record.get("anchors", [])) or "(none)"}
- **Violated `D-###` decisions:**
{chr(10).join(dec_lines) if dec_lines else "- `(none)`"}{goal_section}

## 3. Exact AST Slice / Target Source (Target Anchors + 1-Hop Signatures Only)
_Only the target functions/structs under the active AST anchors (or the latest local draft snapshot for non-AST files) and 1-hop caller/callee signatures are included. Do not assume unseen file contents; ask explicitly if another file is required._

{ast_blocks}

### 1-Hop Caller Signatures
{callers}

### 1-Hop Callee Signatures
{callees}

## 4. Failed Local Attempts (Do Not Repeat These Mistakes)
{_format_attempts(record.get("attempts") or [])}

## 5. Immutable Verification Gate
- **Command:** `{record.get("verification_cmd", "")}`
- **Contract SHA-256:** `{record.get("contract_hash", "")}`
- **Latest failing assertion diff (must be resolved without weakening tests):**
```
{_latest_error(record)}
```
{locals_block}
## 6. Strict Output Format Instruction
Reply **ONLY** with one of the following (no extra prose, and **do NOT** return a generic policy checklist):
1. A **unified diff** (` ```diff `) modifying ONLY the allowed write roots / active AST anchors above so the immutable verification gate passes, **OR**
2. A **`write_roots` JSON** object (` ```json `) with concrete `patches` or exact line-by-line fixes:
```json
{{"anchors": ["sym:..."], "root_cause": "one-line root cause", "advice_for_local_llm": "exact line-by-line surgical fix instructions", "patches": [{{"file": "path", "old": "exact snippet", "new": "replacement"}}]}}
```
"""


def write_escalation_bundle(ws: Path, failure_id: str, *, max_ast_chars: int = 10000) -> dict:
    """Write `.locarness/escalations/escalation_F-###.md` and mark `F-###` as escalated."""
    records = load_failures(ws)
    fid = failure_id.strip().upper()
    rec = next((r for r in records if r["id"] == fid), None)
    if rec is None:
        raise ValueError(f"unknown failure id: {failure_id!r}")
    md = render_escalation_md(ws, rec, max_ast_chars=max_ast_chars)
    esc_dir = ws / ESCALATIONS_DIR
    esc_dir.mkdir(parents=True, exist_ok=True)
    out_path = esc_dir / f"escalation_{fid}.md"
    out_path.write_text(md, encoding="utf-8")
    rec["status"] = "escalated"
    rec["escalation_bundle"] = out_path.relative_to(ws).as_posix()
    save_failures(ws, records)
    return {"ok": True, "failure_id": fid, "bundle_path": str(out_path), "relative_path": rec["escalation_bundle"], "bytes": len(md)}


def _reorder_for_self_rescue(raw: str) -> str:
    """D-106 ordering for Self-Rescue: current failure & crash locals FIRST, then task & source, old attempts LAST."""
    body = raw.split("\n## 6.", 1)[0]
    if "\n## 5." not in body or "\n## 3." not in body:
        return body
    head, rest5 = body.split("\n## 5.", 1)
    sec5 = "## 5." + rest5
    if "\n## 4." in head:
        before4, sec4_body = head.split("\n## 4.", 1)
        return f"{sec5}\n\n{before4}\n\n## 4.{sec4_body}"
    return f"{sec5}\n\n{head}"


def local_self_rescue_diagnosis(model, esc: dict | None, *, max_chars: int = 24000) -> str:
    """A7 Local Self-Rescue (No-Think): 1 fresh diagnostic call on `escalation_F-###.md` for root cause."""
    if not esc or not hasattr(model, "complete"):
        return ""
    bpath = Path(str(esc.get("bundle_path") or ""))
    if not bpath.is_file():
        return ""
    raw = _reorder_for_self_rescue(bpath.read_text(encoding="utf-8", errors="replace"))
    half = max_chars // 2
    report = raw if len(raw) <= max_chars else raw[:half] + "\n... [middle truncated] ...\n" + raw[-half:]
    sys_msg = (
        "You are a senior debugging advisor. Read the failure report and code slice carefully. "
        "Reply in 3 to 5 concise bullet points ONLY: (1) exact file, function, and line causing the bug, "
        "(2) why the current logic breaks the failing test and any regressions, (3) exact minimal edit needed. "
        "Do NOT dump full files."
    )
    try:
        nt_model = model.with_profile(False, None, "self_rescue") if hasattr(model, "with_profile") else model
        reply = nt_model.complete(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": report}],
            max_tokens=1536,
        )
        return (getattr(reply, "text", "") or "").strip()[:2000]
    except Exception:
        return ""


def try_local_self_rescue(ws: Path, store, model, repair_rc, slice_def: dict, rec: dict, esc: dict, *, run_fn, build_brief_fn, promote_fn, repair_hooks: list[str], adapted: list[str]) -> dict | None:
    """Run 1 final surgical repair attempt guided by a fresh No-Think diagnosis of `escalation_F-###.md`."""
    diag = local_self_rescue_diagnosis(model, esc)
    if not diag:
        return None
    fid = rec["id"]
    sr_brief = f"## Fresh Root-Cause Diagnosis (Self-Rescue)\n{diag[:1200]}\n\n" + build_brief_fn(ws, rec, original_goal=str(slice_def.get("goal") or slice_def.get("body") or ""), max_goal_chars=1200, max_ast_chars=1000)
    sid = store.add_item(f"Repair {fid} (self-rescue): {slice_def['title']}", sr_brief, primary="slice", accept=slice_def["accept_cmd"], budget=max(8, int(slice_def.get("budget") or getattr(repair_rc, "budget", 12))), author="user", hooks=repair_hooks)
    store.set_status(sid, "approved", note=f"self-rescue {fid}")
    out = run_fn(store, model, sid, ws, repair_rc, project=ws)
    if out.end_reason != "accepted":
        return None
    recs = load_failures(ws)
    for r in recs:
        if r["id"] == fid:
            r["status"] = "repaired"
    save_failures(ws, recs)
    promo = promote_fn(ws, fid, root_cause=f"Fixed in local self-rescue: {diag[:120]}")
    return {"repaired": True, "self_rescued": True, "failure_id": fid, "outcome": out, "promotion": promo, "adapted": adapted}
