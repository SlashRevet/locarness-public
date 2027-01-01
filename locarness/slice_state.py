"""Persistent plan and handover storage for `locarness-slice-mcp` (`.locarness/slice_plans.json`, `handover.json`, `HANDOVER.md`)."""
from __future__ import annotations

import json
import re
import time
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Callable

_HARNESS_ERR_RE = re.compile(
    r"(?im)(command not found|no such file or directory|fatal error:|no rule to make target"
    r"|^(?:SyntaxError|IndentationError|ModuleNotFoundError|ImportError):"
    r"|error: could not compile|error\[E\d+\]|cannot find -l|undefined reference to"
    r"|FAIL:\s+\S+\s+not found)"
)


def _failure_signature(text: str) -> str:
    """Compact normalized signature of a failing test output for repeat detection."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    lines = [ln for ln in lines if not ln.startswith(("make: Entering", "make: Leaving", "make: ***"))]
    return " | ".join(lines[-3:])[:240]


def diagnose_failure(end_reason: str, last_test: str, report: dict | None = None, steps: list | None = None) -> dict:
    """Classify a non-accepted slice run into actionable planner feedback."""
    rep = report or {}
    summary = str(rep.get("model_said") or rep.get("summary") or "")
    combined = f"{summary}\n{last_test or ''}"
    evidence = _failure_signature(last_test or summary)
    prove_reg = (rep.get("hooks") or {}).get("prove", {}).get("regression_red") if isinstance(rep.get("hooks"), dict) else None
    if rep.get("regression_red") or prove_reg or "earlier rules broken:" in combined.lower():
        return {
            "kind": "regression",
            "evidence": evidence,
            "hint": "The slice broke earlier tests or rules. Inspect the broken checks or tighten write_roots before re-running.",
        }
    if _HARNESS_ERR_RE.search(last_test or ""):
        return {
            "kind": "harness_error",
            "evidence": evidence,
            "hint": "The acceptance command failed to build or invoke (tooling/path/compile error), not on a domain assertion. Fix the build/test setup or slice write_roots.",
        }
    sigs = []
    for st in steps or ():
        act = st["action"] if isinstance(st, dict) or hasattr(st, "__getitem__") else getattr(st, "action", "")
        res = st["result"] if isinstance(st, dict) or hasattr(st, "__getitem__") else getattr(st, "result", "")
        res_s = str(res or "")
        failed = (
            (res_s.startswith("exit ") and not res_s.startswith("exit 0"))
            or any(m in res_s for m in (": exit 1", "- FAIL ", "- ERROR ", "NEWLY BROKEN", "REGRESSION", " still failing", " remaining"))
        )
        if act == "run_tests" and failed:
            sig = _failure_signature(res_s)
            if sig and not _HARNESS_ERR_RE.search(res_s):
                sigs.append(sig)
    top_sig, top_count = Counter(sigs).most_common(1)[0] if sigs else ("", 0)
    if top_count >= 2:
        return {
            "kind": "stalled_on_assertion",
            "repeated_failures": top_count,
            "evidence": top_sig,
            "hint": "Code compiled and ran, but failed repeatedly on the same assertion. Verify the slice spec and acceptance test against real inputs/ground truth before re-running.",
        }
    if end_reason == "budget":
        return {
            "kind": "budget_exhausted",
            "evidence": evidence,
            "hint": "Coder ran out of steps while making progress. Split this slice into smaller pieces.",
        }
    return {
        "kind": "blocked_other",
        "evidence": evidence,
        "hint": "Coder stalled before completing the slice. Inspect .locarness/project.db steps and tighten the brief or split the slice.",
    }


def load_plans(ws: Path) -> dict[str, list[dict]]:
    p = ws / ".locarness" / "slice_plans.json"
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_plans(ws: Path, plans: dict[str, list[dict]]) -> None:
    p = ws / ".locarness" / "slice_plans.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(plans, indent=2) + "\n", encoding="utf-8")


def load_handover(ws: Path) -> dict:
    p = ws / ".locarness" / "handover.json"
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def render_handover_md(data: dict) -> str:
    lines = ["# Locarness Handover", ""]
    if data.get("updated_at"):
        lines += [f"_Updated: {data['updated_at']}_", ""]
    for heading, key in (("Goal", "goal"), ("Done", "done"), ("Next Steps", "next_steps")):
        if data.get(key):
            lines += [f"## {heading}", data[key], ""]
    if data.get("key_facts"):
        lines += ["## Key Facts", *(f"- {f}" for f in data["key_facts"]), ""]
    if data.get("completed_slices"):
        lines += ["## Completed Slices"]
        for s in data["completed_slices"][-30:]:
            sha = (s.get("commit") or "")[:7] or "no-commit"
            lines.append(f"- `{sha}` {s.get('title')} ({', '.join(s.get('write_roots') or [])}, {s.get('steps')} steps)")
        lines.append("")
    return "\n".join(lines)


def save_handover_data(ws: Path, data: dict) -> dict:
    p = ws / ".locarness" / "handover.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (ws / ".locarness" / "HANDOVER.md").write_text(render_handover_md(data), encoding="utf-8")
    return data


def record_completed_slice(ws: Path, entry: dict) -> None:
    data = load_handover(ws)
    slices = list(data.get("completed_slices") or [])
    slices.append(entry)
    data["completed_slices"] = slices[-100:]
    save_handover_data(ws, data)


def extract_identifier(load_args: list[str]) -> str:
    """Return the `--identifier` value from `lms load` args, or empty string."""
    for i, tok in enumerate(load_args):
        if tok == "--identifier" and i + 1 < len(load_args):
            return load_args[i + 1]
        if tok.startswith("--identifier="):
            return tok.split("=", 1)[1]
    return ""


def wait_unloaded(ps_fn: Callable[[], list], timeout: float = 15.0, interval: float = 0.5, settle: float = 1.0) -> bool:
    """Poll `lms ps` until no model instances remain loaded, then settle briefly so CUDA VRAM frees."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if not ps_fn():
                if settle > 0:
                    time.sleep(settle)
                return True
        except Exception:
            return False
        time.sleep(interval)
    return False


def _fetch_model_ids(base_url: str) -> list[str]:
    url = base_url.rstrip("/") + "/models"
    with urllib.request.urlopen(url, timeout=3) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return [str(m.get("id", "")) for m in data.get("data", []) if isinstance(m, dict)]


def wait_model_ready(
    base_url: str,
    identifier: str,
    *,
    timeout: float = 30.0,
    interval: float = 0.5,
    fetch_ids: Callable[[str], list[str]] | None = None,
) -> bool:
    """Poll `{base_url}/models` until `identifier` is listed as loaded and ready."""
    if not identifier:
        return True
    reader = fetch_ids or _fetch_model_ids
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if identifier in reader(base_url):
                return True
        except Exception:
            pass
        time.sleep(interval)
    return False


_GOAL_EDIT_RE = re.compile(
    r"(?i)\b(?:create|add|update|edit|modify|write)\s+(?:the\s+|a\s+|an\s+)?`?("
    r"(?:[\w.-]+/)*Makefile|(?:[\w.-]+/)+[\w.-]+\.(?:py|c|h|rs|js|ts|mk|toml|s|ld)"
    r")`?(?![\w./-])"
)


def check_goal_write_roots(goal: str, roots: list[str], protected: list[str]) -> str | None:
    """Catch when a slice's goal explicitly asks to create/edit a file outside write_roots or inside protected."""
    norm_roots = [r.strip().lstrip("./").rstrip("/") for r in roots]
    norm_prot = [p.strip().lstrip("./").rstrip("/") for p in protected]
    for raw in dict.fromkeys(_GOAL_EDIT_RE.findall(goal or "")):
        t = raw.lstrip("./")
        if any(t == p or t.startswith(p + "/") for p in norm_prot):
            return f"goal asks to modify {t!r}, which is protected"
        if not any(r in (".", "") or t == r or t.startswith(r + "/") for r in norm_roots):
            return f"goal asks to modify {t!r}, which is outside write_roots {roots}"
    return None
