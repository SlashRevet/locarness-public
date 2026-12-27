"""Contract-grounded edge-case test templates for `locarness-slice-mcp`.

Separates deterministic test structure (self-op/no-op, empty baseline, round-trip, boundary)
from repo-specific facts observed against the live workspace in the Docker sandbox, so generated
tests never guess wrong about existing conventions (e.g. `""` vs `None` for an empty cell).
"""
from __future__ import annotations

import json
import re
import shlex
import textwrap
from pathlib import Path

from .config import Config
from .sandbox import run_in_sandbox

TEMPLATE_KINDS = ("self_op", "empty_noop", "round_trip", "boundary", "inverse_pair", "isolation", "determinism")


def probe_python_baselines(ws: Path, setup: str, exprs: dict[str, str], cfg: Config, *, runner=None) -> dict:
    """Evaluate read-only Python expressions in the sandbox to observe real baseline values (`repr`)."""
    if not exprs:
        return {"ok": True, "values": {}}
    lines = ["import json", *(ln for ln in setup.splitlines() if ln.strip()), "_out = {}"]
    for name, expr in exprs.items():
        lines.append(f"_out[{name!r}] = repr({expr})")
    lines.append("print('__PROBES__' + json.dumps(_out))")
    script = "\n".join(lines)
    cmd = f"python3 -c {shlex.quote(script)}"
    run_fn = runner or (lambda c, w, t: run_in_sandbox(c, w, timeout=t, **cfg.run_config().sandbox))
    res = run_fn(cmd, ws, 30)
    for line in reversed(res.output.splitlines()):
        if line.startswith("__PROBES__"):
            try:
                return {"ok": True, "values": json.loads(line.removeprefix("__PROBES__"))}
            except ValueError:
                pass
    return {"ok": False, "error": res.output.strip()[-400:], "values": {}}


def _indent_block(raw: object, prefix: str = "        ", default: str = "pass") -> str:
    txt = textwrap.dedent(str(raw or "")).strip() or default
    return textwrap.indent(txt, prefix)


def _safe_name(raw: object, fallback: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_]+", "_", str(raw or "")).strip("_")
    return clean if clean and not clean[0].isdigit() else fallback


def _render_python_state_case(kind: str, name: str, setup: str, spec: dict) -> str:
    if kind == "inverse_pair":
        obs = str(spec["observe"]).strip()
        do_act = _indent_block(spec["action"])
        undo_act = _indent_block(spec["inverse"])
        return (
            f"    def test_{name}(self):\n{setup}\n"
            f"        before = {obs}\n{do_act}\n{undo_act}\n"
            f"        self.assertEqual({obs}, before, 'inverse_pair must restore prior state')\n"
        )
    if kind == "isolation":
        obs = str(spec["observe_original"]).strip()
        action = _indent_block(spec["action"])
        return (
            f"    def test_{name}(self):\n{setup}\n"
            f"        before = {obs}\n{action}\n"
            f"        self.assertEqual({obs}, before, 'isolation violated: original state mutated')\n"
        )
    if kind == "determinism":
        expr = str(spec["call"]).strip()
        return (
            f"    def test_{name}(self):\n{setup}\n"
            f"        first = {expr}\n        second = {expr}\n"
            f"        self.assertEqual(first, second, 'determinism violated: repeated calls differed')\n"
        )
    raise ValueError(f"unknown template kind {kind!r}; valid: {TEMPLATE_KINDS}")


def _render_python_case(kind: str, spec: dict, idx: int) -> str:
    name = _safe_name(spec.get("name"), f"{kind}_{idx}")
    setup = _indent_block(spec.get("setup"))
    if kind in ("inverse_pair", "isolation", "determinism"):
        return _render_python_state_case(kind, name, setup, spec)
    if kind == "self_op":
        obs = str(spec["observe"]).strip()
        action = _indent_block(spec["action"])
        return (
            f"    def test_{name}(self):\n"
            f"{setup}\n"
            f"        before = {obs}\n"
            f"{action}\n"
            f"        after = {obs}\n"
            f"        self.assertEqual(after, before, 'self_op must be a no-op')\n"
        )
    if kind == "empty_noop":
        baseline = str(spec["baseline"]).strip()
        action = _indent_block(spec["action"])
        obs = str(spec["observe"]).strip()
        return (
            f"    def test_{name}(self):\n"
            f"{setup}\n"
            f"        expected_empty = {baseline}\n"
            f"{action}\n"
            f"        self.assertEqual({obs}, expected_empty, 'empty_noop must match observed empty baseline')\n"
        )
    if kind == "round_trip":
        action = _indent_block(spec.get("action"))
        obs = str(spec["observe"]).strip()
        check = str(spec["assert_expr"]).strip()
        return (
            f"    def test_{name}(self):\n"
            f"{setup}\n"
            f"{action}\n"
            f"        actual = {obs}\n"
            f"        self.assertTrue({check}, f'round_trip invariant failed: {{actual!r}}')\n"
        )
    if kind == "boundary":
        action = _indent_block(spec.get("action"))
        if spec.get("raises"):
            return (
                f"    def test_{name}(self):\n"
                f"{setup}\n"
                f"        with self.assertRaises({str(spec['raises']).strip()}):\n"
                f"{_indent_block(spec['action'], '            ')}\n"
            )
        obs = str(spec["observe"]).strip()
        expected = str(spec["expected"]).strip()
        return (
            f"    def test_{name}(self):\n"
            f"{setup}\n"
            f"{action}\n"
            f"        self.assertEqual({obs}, {expected}, 'boundary check failed')\n"
        )
    raise ValueError(f"unknown template kind {kind!r}; valid: {TEMPLATE_KINDS}")


def _render_c_case(kind: str, spec: dict, idx: int) -> str:
    name = spec.get("name") or f"{kind}_{idx}"
    body = textwrap.indent(str(spec.get("body") or "assert(1);").strip(), "    ")
    return f"static void test_{name}(void) {{\n{body}\n}}\n"


def _render_rust_case(kind: str, spec: dict, idx: int) -> str:
    name = spec.get("name") or f"{kind}_{idx}"
    body = textwrap.indent(str(spec.get("body") or "assert!(true);").strip(), "    ")
    return f"#[test]\nfn test_{name}() {{\n{body}\n}}\n"


def render_edge_tests(cases: list[dict], *, lang: str = "python", imports: list[str] | None = None) -> tuple[str, str | None]:
    """Render deterministic, contract-grounded edge-case tests from structured template specs."""
    if not cases:
        return "", "cases must be a non-empty list of template specs"
    lang_norm = lang.strip().lower()
    if lang_norm not in ("python", "c", "rust"):
        return "", f"unsupported lang {lang!r}; use python, c, or rust"
    for i, c in enumerate(cases, 1):
        if not isinstance(c, dict) or c.get("kind") not in TEMPLATE_KINDS:
            return "", f"case {i}: kind must be one of {TEMPLATE_KINDS}"
    try:
        if lang_norm == "python":
            hdr = ["import unittest", *(imports or [])]
            methods = [_render_python_case(c["kind"], c, i) for i, c in enumerate(cases, 1)]
            body = "\n".join(hdr) + "\n\n\nclass TestEdgeContracts(unittest.TestCase):\n" + "\n".join(methods) + "\n\nif __name__ == '__main__':\n    unittest.main()\n"
            return body, None
        if lang_norm == "c":
            hdr = ["#include <assert.h>", "#include <stdio.h>", *(imports or [])]
            fns = [_render_c_case(c["kind"], c, i) for i, c in enumerate(cases, 1)]
            calls = "\n".join(f"    test_{c.get('name') or c['kind'] + '_' + str(i)}();" for i, c in enumerate(cases, 1))
            return "\n".join(hdr) + "\n\n" + "\n".join(fns) + f"\nint main(void) {{\n{calls}\n    puts(\"edge_tests: OK\");\n    return 0;\n}}\n", None
        hdr = [*(imports or [])]
        fns = [_render_rust_case(c["kind"], c, i) for i, c in enumerate(cases, 1)]
        return ("\n".join(hdr) + "\n\n" if hdr else "") + "\n".join(fns), None
    except KeyError as e:
        return "", f"missing required template field {e}"
