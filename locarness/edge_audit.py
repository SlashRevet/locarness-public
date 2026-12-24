"""Post-acceptance deterministic edge-case audit (`build_edge_tests` + `F-###` repair bridge).

Runs AFTER `prove` passes on a workspace without ever peeking at hidden tests:
1. Summarizes public AST symbols in touched files (`ast_index`).
2. Asks the local model (1 short JSON call) to propose 1-3 contract-grounded edge cases
   using the 7 universal templates in `slice_templates.py` (`self_op`, `empty_noop`,
   `round_trip`, `boundary`, `inverse_pair`, `isolation`, `determinism`).
3. Renders deterministic `unittest` code into `_edge_audit_tests.py` and runs it in sandbox.
4. Anti-false-positive guard: only genuine `AssertionError` (`FAIL:`) failures trigger
   `F-###` bounded repair; setup/syntax/import errors in the generated test are discarded.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .ast_index import index_workspace
from .sandbox import run_in_sandbox
from .slice_templates import render_edge_tests

AUDIT_FILE = "_edge_audit_tests.py"
ORACLE_FREE_KINDS = ("self_op", "inverse_pair", "isolation", "determinism")
_HARNESS_ERR_RE = re.compile(r"\b(SyntaxError|IndentationError|ImportError|ModuleNotFoundError|NameError|AttributeError|TypeError)\b")
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", flags=re.S)

EDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "imports": {"type": "string"},
        "cases": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": list(ORACLE_FREE_KINDS)},
                    "name": {"type": "string"},
                    "setup": {"type": "string"},
                    "action": {"type": "string"},
                    "observe": {"type": "string"},
                    "inverse": {"type": "string"},
                    "observe_original": {"type": "string"},
                    "call": {"type": "string"},
                },
                "required": ["kind", "name"],
            },
        },
    },
    "required": ["imports", "cases"],
}


def _extract_json(text: str) -> dict | None:
    if m := _JSON_FENCE_RE.search(text):
        text = m.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        obj = json.loads(text[start : end + 1])
        return obj if isinstance(obj, dict) else None
    except ValueError:
        return None


def classify_edge_result(exit_code: int, output: str) -> str:
    """Distinguish a genuine assertion failure from a buggy generated test (anti-false-positive guard)."""
    if exit_code == 0:
        return "pass"
    if "ERROR:" in output and "FAIL:" not in output and _HARNESS_ERR_RE.search(output):
        return "harness_error"
    if "FAIL:" in output or "AssertionError" in output:
        return "assertion_fail"
    return "harness_error"


def _sample_test_snippet(ws: Path) -> str:
    """Read imports + first test example from the newest visible test file (never tests_hidden)."""
    tdir = ws / "tests"
    if not tdir.is_dir():
        return ""
    files = sorted(tdir.glob("test_*.py"))
    if not files:
        return ""
    lines = files[-1].read_text(errors="replace", encoding="utf-8").splitlines()
    return "\n".join(lines[:30])


def _propose_edge_cases(ws: Path, model, request_text: str, symbols: list[dict]) -> dict | None:
    sig_lines = "\n".join(f"- {s['file']}: `{s['signature']}`" for s in symbols[:30]) or "(no symbols)"
    sample = _sample_test_snippet(ws)
    prompt = (
        "Propose 1 to 3 ORACLE-FREE self-verifying invariant tests for the task below using ONLY the exact public API and calling style shown.\n"
        f"Allowed template kinds (NO guessed expected values): {', '.join(ORACLE_FREE_KINDS)}.\n"
        "- `self_op`: setup, action (e.g. copy(cell, cell) or self-assign on a relative formula), observe (must equal value before action)\n"
        "- `inverse_pair`: setup, observe, action, inverse (must restore prior state)\n"
        "- `isolation`: setup, observe_original, action (must not mutate unrelated/source state)\n"
        "- `determinism`: setup, call (repeated calls must return equal results)\n"
        "If none apply cleanly, return an empty `cases` list. Copy the exact imports and method names from the example test below. Return ONLY JSON.\n\n"
        f"Example visible test (exact imports & API style):\n```python\n{sample or '(none)'}\n```\n\n"
        f"Task:\n{request_text[:2500]}\n\nPublic API:\n{sig_lines}"
    )
    reply = model.complete([
        {"role": "system", "content": "You generate minimal contract-grounded edge-case specs as JSON."},
        {"role": "user", "content": prompt},
    ], schema=EDGE_SCHEMA, schema_name="edge_audit", max_tokens=2048)
    if isinstance(getattr(reply, "data", None), dict):
        return reply.data
    return _extract_json(getattr(reply, "text", "") or "")


def run_edge_audit(
    ws: Path,
    model,
    request_text: str,
    touched_files: list[str],
    existing_test_cmd: str,
    *,
    runner=None,
) -> dict:
    """Run deterministic template edge-case audit; returns pass/skip or failure details for `F-###` repair."""
    idx = index_workspace(ws, roots=touched_files or None)
    spec = _propose_edge_cases(ws, model, request_text, idx.get("symbols", []))
    if not spec or not spec.get("cases"):
        return {"status": "skipped", "reason": "no_cases_proposed"}
    raw_imp = spec.get("imports") or ""
    imports = raw_imp if isinstance(raw_imp, list) else [ln for ln in str(raw_imp).splitlines() if ln.strip()]
    cleaned = []
    for c in spec["cases"][:3]:
        if not isinstance(c, dict) or c.get("kind") not in ORACLE_FREE_KINDS:
            continue
        if not render_edge_tests([c], imports=imports, lang="python")[1]:
            cleaned.append(c)
    if not cleaned:
        return {"status": "skipped", "reason": "no_valid_cases"}
    code, err = render_edge_tests(cleaned, imports=imports, lang="python")
    if err or not code:
        return {"status": "skipped", "reason": err or "render_failed"}
    case_names = [str(c.get("name", "")) for c in cleaned]

    test_path = ws / AUDIT_FILE
    test_path.write_text(code, encoding="utf-8")
    cmd = f"python3 {AUDIT_FILE} -v"
    run_fn = runner or (lambda c, w, t: run_in_sandbox(c, w, timeout=t))
    res = run_fn(cmd, ws, 30)
    verdict = classify_edge_result(res.exit_code, res.output)
    if verdict != "assertion_fail":
        test_path.unlink(missing_ok=True)
        return {"status": "passed" if verdict == "pass" else "skipped", "reason": verdict, "cases": case_names}
    return {
        "status": "failed",
        "test_file": AUDIT_FILE,
        "cases": case_names,
        "verify_cmd": f"{existing_test_cmd} && python3 {AUDIT_FILE} -v",
        "output": res.output,
    }


def cleanup_edge_audit(ws: Path) -> None:
    (ws / AUDIT_FILE).unlink(missing_ok=True)
