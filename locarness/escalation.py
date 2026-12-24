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

from .ast_index import slice_ast_context
from .repair import load_failures, save_failures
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


def _fallback_source_blocks(ws: Path, record: dict, max_chars: int) -> str:
    """Include live or snapshotted target file contents when AST slicing finds no symbols (e.g. C/TS/new files)."""
    snaps = dict(record.get("file_snapshots") or {})
    root = ws.resolve()
    for rel in record.get("touched_files") or []:
        clean = rel.strip().lstrip("./")
        if clean in snaps:
            continue
        p = (root / clean).resolve()
        try:
            p.relative_to(root)
        except ValueError:
            continue
        if p.is_file():
            try:
                snaps[clean] = p.read_text(encoding="utf-8", errors="replace")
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


def render_escalation_md(ws: Path, record: dict, *, max_ast_chars: int = 10000) -> str:
    """Render the self-contained `escalation_F-###.md` markdown prompt for a cloud model."""
    fid = record["id"]
    ctx = slice_ast_context(ws, record.get("anchors") or record.get("touched_files", []), hops=1, max_chars=max_ast_chars)
    dec_lines = _decision_details(ws, record.get("violated_decisions") or [])
    ast_blocks = "\n\n".join(
        f"### `{s['anchor']}` ({s['lines']})\n```\n{s['code']}\n```"
        for s in ctx["snippets"]
    ) or _fallback_source_blocks(ws, record, max_ast_chars)
    callers = "\n".join(f"- `{c}`" for c in ctx["callers_1hop"]) or "- `(none)`"
    callees = "\n".join(f"- `{c}`" for c in ctx["callees_1hop"]) or "- `(none)`"
    allowed_roots = ", ".join(f"`{f}`" for f in record.get("touched_files", [])) or "`(see anchors)`"
    orig_goal = (record.get("original_goal") or "").strip()
    goal_section = f"\n- **Original slice specification:**\n```\n{orig_goal[:14000]}\n```\n" if orig_goal else ""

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
- **Failing assertion diff (must be resolved without weakening tests):**
```
{record.get("assertion_diff", "")}
```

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
