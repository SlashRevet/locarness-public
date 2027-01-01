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

import ast
import json
import re
from pathlib import Path

from .ast_index import index_workspace
from .sandbox import run_in_sandbox
from .slice_templates import render_edge_tests

AUDIT_FILE = "_edge_audit_tests.py"
ORACLE_FREE_KINDS = ("self_op", "inverse_pair", "isolation", "determinism")
AUDIT_KINDS = (*ORACLE_FREE_KINDS, "round_trip", "boundary")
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
                    "kind": {"type": "string", "enum": list(AUDIT_KINDS)},
                    "name": {"type": "string"},
                    "setup": {"type": "string"},
                    "action": {"type": "string"},
                    "observe": {"type": "string"},
                    "inverse": {"type": "string"},
                    "observe_original": {"type": "string"},
                    "call": {"type": "string"},
                    "assert_expr": {"type": "string"},
                    "expected": {"type": "string"},
                    "raises": {"type": "string"},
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


def _has_audit_harness_error(output: str) -> bool:
    """True if any ERROR block in unittest output originates inside the generated audit test itself."""
    audit_toks = (AUDIT_FILE, Path(AUDIT_FILE).name, "edge_audit", "/unittest/", "/importlib/", "<frozen", "<string>")
    for block in output.split("=" * 40):
        if "ERROR:" not in block:
            continue
        frames = re.findall(r'File "([^"]+)"', block)
        if not frames or any(tok in frames[-1] for tok in audit_toks):
            if _HARNESS_ERR_RE.search(block):
                return True
    return False


def classify_edge_result(exit_code: int, output: str) -> str:
    """Distinguish a genuine assertion failure or implementation crash from a buggy generated test."""
    if exit_code == 0:
        return "pass"
    if _has_audit_harness_error(output):
        return "harness_error"
    if "FAIL:" in output or "AssertionError" in output:
        return "assertion_fail"
    if "ERROR:" in output:
        frames = re.findall(r'File "([^"]+)"', output)
        if frames and not any(tok in frames[-1] for tok in (AUDIT_FILE, Path(AUDIT_FILE).name, "edge_audit", "/unittest/", "/importlib/", "<frozen")):
            return "impl_crash"
        if _HARNESS_ERR_RE.search(output):
            return "harness_error"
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
        "Propose 2 to 4 contract-grounded edge-case tests NOT already covered by the visible test, using ONLY the exact public API and imports shown.\n"
        f"Allowed template kinds: {', '.join(AUDIT_KINDS)}.\n"
        "- `round_trip`: setup, action (optional), observe, assert_expr (e.g. encode/decode or parse/format across large or multi-part inputs)\n"
        "- `boundary`: setup, action (optional), observe, expected (or raises) — test explicit spec clauses: every AST/input variant (e.g. unary ops), error propagation, operator precedence, case-insensitivity, large/unbounded indices\n"
        "- `self_op`: setup, action, observe (must equal value before action)\n"
        "- `inverse_pair`: setup, observe, action, inverse (must restore prior state)\n"
        "- `isolation`: setup, observe_original, action (must not mutate unrelated state)\n"
        "- `determinism`: setup, call (repeated calls must return equal results)\n"
        "Every Python expression must be valid single-line or clean 0-indented Python. Copy the exact imports from the example test below. Return ONLY JSON.\n\n"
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


def _valid_python_case(case: dict, imports: list[str]) -> bool:
    code, err = render_edge_tests([case], imports=imports, lang="python")
    if err or not code:
        return False
    try:
        ast.parse(code)
        return True
    except SyntaxError:
        return False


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
    imports = [ln.strip() for ln in (raw_imp if isinstance(raw_imp, list) else str(raw_imp).splitlines()) if ln.strip().startswith(("import ", "from "))]
    cleaned = [c for c in spec["cases"][:4] if isinstance(c, dict) and c.get("kind") in AUDIT_KINDS and _valid_python_case(c, imports)]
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
    tail = next((ln.strip() for ln in reversed(res.output.splitlines()) if ln.strip()), "")[:200]
    if verdict not in ("assertion_fail", "impl_crash"):
        test_path.unlink(missing_ok=True)
        return {"status": "passed" if verdict == "pass" else "skipped", "reason": verdict, "tail": tail, "cases": case_names}
    return {
        "status": "failed",
        "reason": verdict,
        "tail": tail,
        "test_file": AUDIT_FILE,
        "cases": case_names,
        "verify_cmd": f"{existing_test_cmd} && python3 {AUDIT_FILE} -v",
        "output": res.output,
    }


def cleanup_edge_audit(ws: Path) -> None:
    (ws / AUDIT_FILE).unlink(missing_ok=True)
