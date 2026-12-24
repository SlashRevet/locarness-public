"""Consume cloud/advisor escalation replies (`escalation_F-###.md` round-trip).

Supports zero-cost copy-paste replies (ChatGPT Free / Claude Free / Gemini web)
and optional 1-shot OpenAI-compatible advisor API calls:
- Parses `write_roots` JSON (`root_cause`, `advice_for_local_llm`, `patches`),
  fenced unified diffs, or plain-text advice.
- Restores the best captured local draft snapshot before patching/retrying.
- Enforces `touched_files` (`write_roots`) and the immutable `F-###` gate.
- Hands advice + surgical-edit nudge back to the local model when needed.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

from .repair import load_failures, promote_regression, save_failures
from .sandbox import CmdResult

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_DIFF_FENCE_RE = re.compile(r"```diff\s*(.*?)\s*```", re.DOTALL)


def _extract_json_obj(text: str) -> dict | None:
    """Extract a `write_roots` JSON object from fenced or raw reply text."""
    for m in _JSON_FENCE_RE.finditer(text):
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    return None


def parse_escalation_reply(text: str) -> dict:
    """Parse a cloud/advisor reply into a normalized `{format, root_cause, advice, patches, unified_diff}` dict."""
    raw = (text or "").strip()
    obj = _extract_json_obj(raw)
    if obj is not None and any(k in obj for k in ("advice_for_local_llm", "patches", "root_cause", "advice")):
        patches = obj.get("patches") if isinstance(obj.get("patches"), list) else []
        clean_patches = [
            {"file": str(p.get("file", "")).strip(), "old": str(p.get("old", "")), "new": str(p.get("new", ""))}
            for p in patches if isinstance(p, dict) and p.get("file")
        ]
        return {
            "format": "json",
            "anchors": [str(a) for a in (obj.get("anchors") or [])],
            "root_cause": str(obj.get("root_cause") or "").strip(),
            "advice": str(obj.get("advice_for_local_llm") or obj.get("advice") or "").strip(),
            "patches": clean_patches,
            "unified_diff": "",
            "raw": raw,
        }
    if m := _DIFF_FENCE_RE.search(raw):
        return {
            "format": "diff",
            "anchors": [],
            "root_cause": "",
            "advice": "",
            "patches": [],
            "unified_diff": m.group(1).strip(),
            "raw": raw,
        }
    return {
        "format": "text",
        "anchors": [],
        "root_cause": "",
        "advice": raw,
        "patches": [],
        "unified_diff": "",
        "raw": raw,
    }


def _is_allowed_root(ws: Path, rel_path: str, allowed_roots: list[str]) -> Path | None:
    """Resolve `rel_path` inside `ws` and verify it falls inside `allowed_roots`."""
    root = ws.resolve()
    clean = rel_path.strip().lstrip("./")
    if not clean or clean.startswith("/"):
        return None
    target = (root / clean).resolve()
    try:
        rel_norm = target.relative_to(root).as_posix()
    except ValueError:
        return None
    for allowed in allowed_roots:
        a = allowed.strip().lstrip("./").rstrip("/")
        if not a:
            continue
        if rel_norm == a or rel_norm.startswith(a + "/"):
            return target
    return None


def restore_failure_snapshots(ws: Path, record: dict, *, overwrite: bool = False) -> list[str]:
    """Restore saved draft snapshots from `F-###` into allowed `touched_files` so repair starts from the best draft."""
    snaps = record.get("file_snapshots") or {}
    allowed = list(record.get("touched_files") or [])
    restored: list[str] = []
    for rel, content in snaps.items():
        target = _is_allowed_root(ws, rel, allowed)
        if target is None:
            continue
        if target.exists() and not overwrite:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(content), encoding="utf-8")
        restored.append(rel)
    return restored


def apply_escalation_patches(ws: Path, record: dict, patches: list[dict]) -> dict:
    """Apply `write_roots` JSON patches strictly within `record['touched_files']`."""
    allowed = list(record.get("touched_files") or [])
    applied: list[str] = []
    failed: list[str] = []
    refused: list[str] = []
    for p in patches:
        rel = str(p.get("file", "")).strip()
        old = str(p.get("old", ""))
        new = str(p.get("new", ""))
        target = _is_allowed_root(ws, rel, allowed)
        if target is None:
            refused.append(f"{rel}: outside allowed write_roots")
            continue
        if not target.is_file():
            if not old:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(new, encoding="utf-8")
                applied.append(rel)
            else:
                failed.append(f"{rel}: file does not exist")
            continue
        text = target.read_text(encoding="utf-8", errors="replace")
        if old and old not in text:
            failed.append(f"{rel}: exact `old` snippet not found")
            continue
        updated = text.replace(old, new, 1) if old else new
        target.write_text(updated, encoding="utf-8")
        applied.append(rel)
    return {"applied": applied, "failed": failed, "refused": refused}


def build_advised_repair_brief(
    ws: Path,
    record: dict,
    parsed: dict,
    *,
    remaining_error: str = "",
    patch_report: dict | None = None,
) -> str:
    """Build a focused surgical-edit brief for the local model incorporating advisor diagnosis and instructions."""
    parts = [
        f"ADVISED SURGICAL REPAIR FOR {record['id']} ({record.get('slice_title', '')})",
        f"Immutable verification gate: `{record.get('verification_cmd', '')}`",
        f"Allowed write roots: {', '.join(record.get('touched_files') or [])}",
    ]
    if parsed.get("root_cause"):
        parts.append(f"Advisor root cause:\n{parsed['root_cause']}")
    if parsed.get("advice"):
        parts.append(f"Advisor instructions (follow strictly):\n{parsed['advice']}")
    if patch_report and (patch_report.get("failed") or patch_report.get("refused")):
        notes = patch_report.get("failed", []) + patch_report.get("refused", [])
        parts.append("Patch notes:\n" + "\n".join(f"- {n}" for n in notes))
    err = remaining_error.strip() or str(record.get("assertion_diff") or "").strip()
    if err:
        parts.append(f"Current failing output (fix these exact errors):\n```\n{err[:2000]}\n```")
    if (record.get("original_goal") or "").strip():
        parts.append(f"Original slice specification:\n{record['original_goal'][:5000]}")
    parts.append(
        "SURGICAL EDIT RULE: Your draft file is already in the workspace. "
        "Inspect the failing line numbers with `read_part` and fix ONLY the reported errors using `replace`. "
        "Do NOT rewrite the entire file from scratch with `write_file` unless the file is missing."
    )
    return "\n\n".join(parts)


def _mark_advised_pass(ws: Path, failure_id: str, root_cause: str) -> dict:
    """Mark `F-###` repaired after advisor patch/retry passes the immutable gate and promote regression."""
    records = load_failures(ws)
    fid = failure_id.strip().upper()
    rec = next((r for r in records if r["id"] == fid), None)
    if rec is None:
        raise ValueError(f"unknown failure id: {failure_id!r}")
    rec["status"] = "repaired"
    rec["advisor_resolved"] = True
    save_failures(ws, records)
    return promote_regression(ws, fid, root_cause=root_cause or "Resolved via escalation advisor")


def _run_gate(cmd: str, ws: Path, timeout: int = 120) -> CmdResult:
    """Run the immutable verification gate command in `ws`."""
    t0 = time.monotonic()
    try:
        p = subprocess.run(["sh", "-c", cmd], cwd=str(ws), capture_output=True, text=True, timeout=timeout)
        return CmdResult(p.returncode, (p.stdout or "") + (p.stderr or ""), time.monotonic() - t0, False)
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or "") if isinstance(e.stdout, str) else "") + ((e.stderr or "") if isinstance(e.stderr, str) else "")
        return CmdResult(124, out + "\n[timeout]", time.monotonic() - t0, True)


def apply_escalation_reply(
    ws: Path,
    failure_id: str,
    reply_text: str,
    *,
    verify_fn=None,
    run_local_fn=None,
    overwrite_snapshots: bool = False,
) -> dict:
    """Apply an advisor reply to `F-###`: restore draft, apply safe patches, verify gate, or run advised local retry."""
    records = load_failures(ws)
    fid = failure_id.strip().upper()
    rec = next((r for r in records if r["id"] == fid), None)
    if rec is None:
        raise ValueError(f"unknown failure id: {failure_id!r}")
    parsed = parse_escalation_reply(reply_text)
    restored = restore_failure_snapshots(ws, rec, overwrite=overwrite_snapshots)
    patch_report = apply_escalation_patches(ws, rec, parsed["patches"]) if parsed["patches"] else None
    remaining_error = ""
    if patch_report and patch_report["applied"]:
        runner = verify_fn or (lambda cmd, root: _run_gate(cmd, root, timeout=120))
        res = runner(rec["verification_cmd"], ws)
        if getattr(res, "exit_code", getattr(res, "code", 1)) == 0:
            promo = _mark_advised_pass(ws, fid, parsed["root_cause"] or "Resolved by escalation patches")
            return {"ok": True, "stage": "patches", "failure_id": fid, "restored": restored,
                    "patch_report": patch_report, "promotion": promo}
        remaining_error = str(getattr(res, "output", "") or "")
    brief = build_advised_repair_brief(ws, rec, parsed, remaining_error=remaining_error, patch_report=patch_report)
    if run_local_fn is None:
        return {"ok": False, "stage": "brief_ready", "failure_id": fid, "restored": restored,
                "parsed": parsed, "patch_report": patch_report, "brief": brief}
    out = run_local_fn(brief, rec)
    passed = getattr(out, "end_reason", "") == "accepted"
    promo = _mark_advised_pass(ws, fid, parsed["root_cause"] or "Resolved by local model with advisor guidance") if passed else None
    return {"ok": passed, "stage": "local_advised", "failure_id": fid, "restored": restored,
            "patch_report": patch_report, "outcome": out, "promotion": promo, "brief": brief}


def query_advisor_api(
    bundle_md: str,
    *,
    base_url: str,
    model: str,
    api_key: str = "",
    timeout: float = 120.0,
) -> str:
    """Send an `escalation_F-###.md` bundle to any OpenAI-compatible advisor endpoint (1-shot)."""
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"
    payload = json.dumps({
        "model": model,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": "You are a surgical debugging advisor. Follow Section 6 output format strictly."},
            {"role": "user", "content": bundle_md},
        ],
    }).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"] or "")
