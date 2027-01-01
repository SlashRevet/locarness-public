"""End-to-end deterministic workflow & benchmark-failure regression suite (zero GPU, < 1s).

Pins every recurring failure class and harness interaction uncovered across our 9B/27B benchmarks
so future edits can never silently reintroduce conflicts or regressions:
1. Think-ON cutoff -> 1-step No-Think fallback + `_dedup_read` unblinding (7eee405)
2. Static AST guardrails: EDIT-RETURN-ARITY, EDIT-ANCHORED-REGEX, EDIT-VARARG-SIG, EDIT-DROPPED-CODE, NameError refusal
3. Workspace-aware grounded `autosplit`: No-Think JSON split, deferred-symbol skip, no LLM grep on final test suite
4. Item #26 Auto-Think Router: edit-thrash flip, contract-hint flip, reset on progress, cutoff override
5. Adaptive `test_timeout` calibration from ACCEPT-0 baseline (fc2a691)
6. Dead-Ends Ledger extraction across restarts
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from locarness.autosplit import build_sub_accept_cmd, propose_sub_slices
from locarness.editcheck import ANCHORED_REGEX, DROPPED_CODE, VARARG_SIG_CHANGE, edit_hints, refusal
from locarness.hints import RETURN_ARITY
from locarness.run_types import StepView
from locarness.triage import dead_ends_notice, select_step_model, should_auto_think


class _ProfileModel:
    def __init__(self, thinking: bool = False, name: str = "base"):
        self.thinking = thinking
        self.name = name

    def with_profile(self, thinking: bool, effort, name: str):
        return _ProfileModel(thinking=thinking, name=name)


def _hist(*checks):
    return SimpleNamespace(_checks=[SimpleNamespace(passed=p, failing=f) for p, f in checks])


def test_benchmark_failure_ast_guardrails_all_fire_cleanly(tmp_path: Path) -> None:
    """Pins E06 (^...$ regex), E11 (*args drift), E13 (dropped isinstance & EOF NameError), E15 (return arity)."""
    # 1. E06: $-anchored regex with 2-arg .match(s, pos)
    tok_src = 'import re\n_R = re.compile(r"^[A-Za-z]+[0-9]+$")\ndef tok(s, i):\n    return _R.match(s, i)\n'
    assert ANCHORED_REGEX in {h.code for h in edit_hints(None, tok_src, "sheet/tokens.py", ws=tmp_path)}

    # 2. E15: parse_ref return tuple arity 2 -> 4 with caller file named
    (tmp_path / "sheet").mkdir()
    (tmp_path / "sheet" / "parser.py").write_text("from .refs import parse_ref\nc, r = parse_ref('A1')\n", encoding="utf-8")
    r_before = "def parse_ref(s: str):\n    return 0, 0\n"
    r_after = "def parse_ref(s: str):\n    return 0, 0, False, False\n"
    arity_hints = edit_hints(r_before, r_after, "sheet/refs.py", ws=tmp_path)
    assert any(h.code == RETURN_ARITY and "sheet/parser.py" in h.text for h in arity_hints)

    # 3. E11: *vararg leading param drift
    v_before = "def _call(name, *args):\n    return _call('SUM', 1, 2)\n"
    v_after = "def _call(resolve, name, *args):\n    return _call('SUM', 1, 2)\n"
    assert VARARG_SIG_CHANGE in {h.code for h in edit_hints(v_before, v_after, "sheet/evaluate.py", ws=tmp_path)}

    # 4. E13: dropped isinstance branch on rewrite
    d_before = "def refs(n):\n    if isinstance(n, (Ref, Neg)):\n        return []\n"
    d_after = "def refs(n):\n    if isinstance(n, Ref):\n        return []\n"
    assert DROPPED_CODE in {h.code for h in edit_hints(d_before, d_after, "sheet/sheet.py", ws=tmp_path)}

    # 5. E13 r14b: stray top-level NameError refused before landing
    bad_eof = "def f(op):\n    return op\nprint(op)\n"
    assert refusal("def f(op):\n    return op\n", bad_eof, "sheet/evaluate.py") is not None


def test_autosplit_think_safe_workspace_aware_and_deferred_filtered(tmp_path: Path) -> None:
    """Pins E15 deferred-symbol bug (53203ff), E13 blind-split bug (0afe235), and Think-ON JSON cutoff (029a2a9)."""
    (tmp_path / "sheet").mkdir()
    (tmp_path / "sheet" / "tokens.py").write_text("def tokenize(s):\n    return []\n", encoding="utf-8")
    (tmp_path / "sheet" / "evaluate.py").write_text("def evaluate(n):\n    return 0\n", encoding="utf-8")
    seen_thinking: list[bool] = []
    seen_prompts: list[str] = []

    class _SplitModel:
        def __init__(self, thinking: bool = True):
            self.thinking = thinking

        def with_profile(self, thinking: bool, effort, name: str):
            return _SplitModel(thinking=thinking)

        def complete(self, messages, schema=None, max_tokens=2048):
            seen_thinking.append(self.thinking)
            seen_prompts.append(messages[-1]["content"])
            return SimpleNamespace(text=json.dumps({
                "sub_slices": [
                    {"title": "Pass 1", "goal": "Update tokens.py", "required_symbols": ["Ref", "copy"]},
                    {"title": "Pass 2", "goal": "Update evaluate.py", "required_symbols": ["evaluate"]},
                ]
            }))

    goal = "Add `Ref` flags; absoluteness only matters later, for `Sheet.copy` (E16)."
    subs = propose_sub_slices(_SplitModel(True), {"title": "E15", "goal": goal, "write_roots": ["sheet"], "required_symbols": [], "accept_cmd": "pytest"}, "blocked", ws=tmp_path)
    assert len(subs) == 2
    assert seen_thinking == [False]  # 029a2a9: never burn thinking tokens on JSON split
    assert "sheet/tokens.py" in seen_prompts[0] and "sheet/evaluate.py" in seen_prompts[0]  # 0afe235
    cmd = build_sub_accept_cmd(tmp_path, "python3 -m compileall -q sheet", ["sheet"], subs[0]["required_symbols"], source_goal=goal)
    assert r"\bRef\b" in cmd and r"\bcopy\b" not in cmd  # 53203ff


def test_auto_think_and_cutoff_fallback_interaction() -> None:
    """Pins #26 Auto-Think Router + 7eee405 1-step No-Think cutoff fallback with zero conflict."""
    base = _ProfileModel(thinking=False)
    thrash = [StepView(i, "", "replace", {"path": "sheet/tokens.py"}, "replaced in sheet/tokens.py") for i in (1, 2, 3)]
    h_stuck = _hist((False, ["test_abs"]), (False, ["test_abs"]))

    # Thrash -> flips Think-ON
    m1 = select_step_model(base, length_cutoffs=0, auto_think=True, steps=thrash, history=h_stuck)
    assert m1.thinking is True and m1.name == "auto_think"

    # Cutoff during Think-ON -> overrides to 1-step No-Think fallback
    m2 = select_step_model(m1, length_cutoffs=1, auto_think=True, steps=thrash, history=h_stuck)
    assert m2.thinking is False and m2.name == "cutoff_fallback"

    # Contract warning with red tests -> flips Think-ON even with < 3 edits
    hint_step = [StepView(1, "", "replace", {"path": "sheet/refs.py"}, "EDIT-RETURN-ARITY: parse_ref changed")]
    assert should_auto_think(hint_step, _hist((False, ["test_a"]))) is True

    # Green tests -> drops back to No-Think
    assert should_auto_think(thrash, _hist((False, ["test_abs"]), (True, []))) is False


def test_adaptive_timeout_formula_and_dead_ends_ledger() -> None:
    """Pins fc2a691 adaptive timeout bounds and Dead-Ends Ledger trap capture."""
    clamp = lambda cfg_t, base_s: max(15, min(cfg_t, int(base_s * 10) + 5))
    assert clamp(120, 0.3) == 15   # fast Python unittest -> 15s (8x faster fail-fast)
    assert clamp(120, 18.0) == 120  # slow Rust/C++ build -> preserves full 120s

    rows = [
        {"action": "replace", "result": "replaced in sheet/tokens.py"},
        {"action": "replace", "result": "nothing changed: `new` is the same as `old`"},
        {"action": "run_tests", "result": "- FAIL test_abs: AssertionError"},
    ]
    note = dead_ends_notice(rows, "blocked", "")
    assert "sheet/tokens.py" in note and "no-op resend" in note and "FAIL test_abs" in note


def test_empty_show_roots_does_not_fallback_to_write_roots(tmp_path: Path) -> None:
    """Large-repo guard: explicit show_roots=[] must NOT fall back to write_roots=['.']."""
    from locarness.fake import ScriptedModel
    from locarness.run import run_item
    from locarness.run_types import RunConfig
    from locarness.store import Store

    for i in range(25):
        (tmp_path / f"mod_{i}.py").write_text(f"VAL_{i} = {i}\n" * 40, encoding="utf-8")
    (tmp_path / ".locarness").mkdir()
    store = Store(tmp_path / ".locarness" / "project.db")
    try:
        store.add_domain("headless", "Headless", kind="code")
        iid = store.add_item("Big repo", "Fix bug", primary="headless", accept="true", budget=2, author="user")
        store.set_status(iid, "approved", note="ok")
        fake = ScriptedModel([{"note": "ok", "call": {"action": "done", "args": {"summary": "ok"}}}])
        rc = RunConfig(write_roots=["."], show_roots=[], list_roots=[], git=False, accept_must_fail=False, sandbox_local_exec=True, enable_grep=True)
        out = run_item(store, fake, iid, tmp_path, rc, project=tmp_path)
        assert out.end_reason == "accepted" and fake.seen
        first_prompt = fake.seen[0][-1]["content"]
        assert "mod_0.py" not in first_prompt and "VAL_0" not in first_prompt
    finally:
        store.close()


def test_editcheck_allows_except_as_lambda_and_nested_defs_at_top_level() -> None:
    """Regression: top-level `except Exception as e:`, `lambda x:`, and nested defs/imports must not false-reject as NameError."""
    from locarness.editcheck import refusal

    valid_script = (
        "try:\n"
        "    import math\n"
        "    fn = lambda x: math.sqrt(x)\n"
        "    def helper(p):\n"
        "        return p + 1\n"
        "    res = helper(fn(4))\n"
        "except Exception as exc:\n"
        "    print(exc)\n"
    )
    assert refusal(None, valid_script, "script.py") is None

    real_bug = "VAL = MISSING_SYMBOL_XYZ + 1\n"
    hit = refusal(None, real_bug, "script.py")
    assert hit is not None and "MISSING_SYMBOL_XYZ" in hit.text


def test_fileview_keeps_read_ref_and_extension_reads_and_hook_hides_actions(tmp_path: Path) -> None:
    """Item #32/#33: WholeView.keep preserves read_ref/c_read up to 8000 chars, and Hook.hide_actions trims Run.actions."""
    from locarness.fileview import make_view
    from locarness.hooks import Hook, REGISTRY
    from locarness.run import Run
    from locarness.run_types import RunConfig
    from locarness.store import Store

    rc = RunConfig(result_clip=1500)
    view = make_view("whole", tmp_path, [], rc)
    big = "X" * 5000
    assert view.keep("read_ref", big) == big
    assert view.keep("c_read", big) == big
    assert view.keep("run_python", big) == big
    assert len(view.keep("write_file", big)) < 1600

    class _HideHook(Hook):
        name = "hide_test"
        def hide_actions(self) -> set[str]:
            return {"read_file", "write_file", "to_plan"}

    REGISTRY["hide_test"] = lambda ctx, cfg: _HideHook()
    try:
        store = Store(tmp_path / "project.db")
        store.add_domain("code", "Code", kind="code")
        iid = store.add_item("Test", "Goal", primary="code", accept="true", budget=2, author="user")
        store.set_status(iid, "approved", note="ok")
        run = Run(store, None, iid, tmp_path, RunConfig(git=False, accept_must_fail=False, extensions=["hide_test"]), None)
        names = {a.name for a in run.actions}
        assert "read_file" not in names and "write_file" not in names and "to_plan" not in names and "done" in names
        store.close()
    finally:
        REGISTRY.pop("hide_test", None)


def test_replace_lines_applies_strips_gutters_and_detects_noop():
    from locarness.editcheck import apply_edit
    from locarness.noop import noop_answer

    src = "a = 1\nb = 2\nc = 3\n"
    after, msg = apply_edit("replace_lines", {"path": "x.py", "start_line": 2, "end_line": 2, "new": "2│ b = 20"}, src)
    assert after == "a = 1\nb = 20\nc = 3\n"
    assert "replaced lines 2-2" in msg
    # No-op detection
    noop = noop_answer("replace_lines", {"path": "x.py", "start_line": 2, "end_line": 2, "new": "b = 2"}, src, "update b")
    assert noop is not None and "already match" in noop.text
    # Out-of-range refusal
    bad, err = apply_edit("replace_lines", {"path": "x.py", "start_line": 5, "end_line": 6, "new": "z = 0"}, src)
    assert bad is None and "invalid line range" in err


def test_faulthandler_frame_extracts_python_hang_lines_only():
    from locarness.sandbox import faulthandler_frame

    raw = (
        "Fatal Python error: Aborted\n\n"
        "Current thread 0x7f1234 [python3] (most recent call first):\n"
        '  File "/workspace/sheet/parser.py", line 114 in parse_args\n'
        '  File "/workspace/tests/test_e09.py", line 22 in test_sum\n\n'
        "Current thread's C stack trace (most recent call first):\n"
        '  Binary file "/usr/lib/libc.so.6"\n'
    )
    frame = faulthandler_frame(raw)
    assert "sheet/parser.py" in frame and "line 114 in parse_args" in frame
    assert "C stack trace" not in frame and "libc.so.6" not in frame


def test_dedup_read_never_stamps_too_big_refusal():
    from types import SimpleNamespace
    from locarness.run_actions import RunActions

    ra = RunActions()
    ra.steps = [
        SimpleNamespace(action="read_file", args={"path": "big.py"}, result="big.py has 400 lines (16196 chars), too big to show whole; use read_part"),
        SimpleNamespace(action="read_file", args={"path": "big.py"}, result=""),
    ]
    out = "big.py has 400 lines (16196 chars), too big to show whole; use read_part"
    assert ra._dedup_read("read_file", {"path": "big.py"}, out) == out


def test_consecutive_timeout_circuit_breaker_blocks_at_three():
    from types import SimpleNamespace
    from locarness.run_actions import RunActions
    from locarness.run_types import RunConfig

    ra = RunActions()
    ra.cfg = RunConfig(max_consecutive_timeouts=3)
    ra.consecutive_timeouts = 3
    res, end = ra._loop5("exit 124", None, None)
    assert end == "blocked" and "TIMEOUT-CIRCUIT" in res


def test_post_error_blindness_alert_and_auto_think_trigger():
    from types import SimpleNamespace
    from locarness.triage import post_error_tail, should_auto_think

    s1 = SimpleNamespace(action="replace", args={"path": "a.py"}, result="nothing changed: `new` is the same text as `old`")
    s2 = SimpleNamespace(action="replace", args={"path": "a.py"}, result="nothing changed: `new` is the same text as `old`")
    assert "ALERT:" in post_error_tail([s1, s2]) and "(noop)" in post_error_tail([s1, s2])
    assert should_auto_think([s1, s2], SimpleNamespace(_checks=[])) is True


def test_stuck_file_nudge_fires_only_when_other_files_untouched():
    from types import SimpleNamespace
    from locarness.triage import stuck_file_nudge

    steps = [
        SimpleNamespace(action="replace", args={"path": "sheet/tokens.py"}, result="replaced in sheet/tokens.py"),
        SimpleNamespace(action="replace", args={"path": "sheet/tokens.py"}, result="replaced in sheet/tokens.py"),
        SimpleNamespace(action="replace", args={"path": "sheet/tokens.py"}, result="replaced in sheet/tokens.py"),
    ]
    nudge = stuck_file_nudge(steps, ["sheet/tokens.py", "sheet/parser.py", "sheet/evaluate.py"], red=True)
    assert "MULTI-FILE NOTE" in nudge and "sheet/parser.py" in nudge
    assert stuck_file_nudge(steps + [steps[-1]], ["sheet/tokens.py", "sheet/parser.py"], red=True) == ""
    assert stuck_file_nudge(steps, ["sheet/tokens.py"], red=True) == ""


def test_outside_roots_refusal_detects_code_stuffed_into_path():
    from locarness.run_actions import outside_roots_refusal

    msg = outside_roots_refusal(["sheet"], "    def dependents(self, ref):\n        pass")
    assert "invalid path:" in msg and "not source code" in msg
    assert outside_roots_refusal(["sheet"], "tests/test_x.py").startswith("only files under sheet")


def test_edge_audit_filters_broken_generated_test_even_when_mixed_with_fail():
    from locarness.edge_audit import classify_edge_result

    mixed = (
        "======================================================================\n"
        "FAIL: test_one (_edge_audit_tests.EdgeAuditTests)\n"
        "AssertionError: 1 != 2\n"
        "======================================================================\n"
        "ERROR: test_two (_edge_audit_tests.EdgeAuditTests)\n"
        '  File "/workspace/_edge_audit_tests.py", line 18, in test_two\n'
        "    x = Sheet()\n"
        "NameError: name 'Sheet' is not defined\n"
    )
    assert classify_edge_result(1, mixed) == "harness_error"


