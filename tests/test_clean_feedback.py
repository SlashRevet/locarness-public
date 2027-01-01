"""Unit tests for Backlog #34.1 Arm A (`clean_feedback=True`)."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from locarness.feedback import auto_test_header, check_block, clean_actions, clean_rules, format_check_digest
from locarness.hooks import HookContext
from locarness.lang import PYTHON
from locarness.prove import Prove
from locarness.run_prompt import system_text
from locarness.run_types import ACTIONS, RunConfig
from locarness.testhistory import CheckHistory, newly_passing_for, newly_red_for

SEP = "=" * 70
DASH = "-" * 70


def _fail_block(name: str, where: str, msg: str = "AssertionError: boom") -> str:
    return (
        f"{SEP}\nFAIL: {name} ({where}.{name})\n{DASH}\n"
        f'Traceback (most recent call last):\n  File "/workspace/sheet/refs.py", line 12, in f\n    x()\n{msg}\n\n'
    )


def _out(total: int, fails: list[tuple[str, str]]) -> str:
    body = "".join(_fail_block(n, w) for n, w in fails)
    status = f"FAILED (failures={len(fails)})" if fails else "OK"
    return f"{body}{DASH}\nRan {total} tests in 0.001s\n\n{status}\n"


def test_clean_rules_omits_hidden_tools_and_aligns_read_file():
    active = [a for a in ACTIONS if a.name not in {"append_file", "to_plan"}]
    txt = system_text(active, clean_feedback=True)
    assert "append_file" not in txt and "to_plan" not in txt
    assert "NOT already shown under Current files" in txt
    assert "`replace` for targeted edits" in txt
    assert "open a workspace file NOT already shown under Current files" in clean_actions(active)[0].description
    # Legacy default stays untouched
    legacy = system_text(active, clean_feedback=False)
    assert "to_plan" in legacy and "append_file" in legacy


def test_universal_step0_progress_and_regression_diff():
    hist = CheckHistory()
    # Step 0 baseline (e.g., SWE-bench repro test failing)
    step0 = _out(10, [("test_bug", "tests.test_app.T")])
    hist.record_label("tests", 0, PYTHON.failure_ids(step0))

    # Step 2: still failing, 0 regressions
    txt2, _ = check_block(PYTHON, hist, 2, 1, step0, None, None, None, "", clean=True)
    assert "Test suite: 9/10 passed, 1 still failing (0 regressions):" in txt2
    assert "NEWLY BROKEN" not in txt2

    # Step 4: bug fixed (+1), another test broken (regression!)
    step4 = _out(10, [("test_old", "tests.test_app.T")])
    txt4, _ = check_block(PYTHON, hist, 4, 1, step4, None, None, None, "", clean=True)
    assert "Test suite: 9/10 passed (+1 fixed since step 2), 1 failing — 1 NEWLY BROKEN since step 2:" in txt4
    assert "(NEWLY BROKEN)" in txt4

    # Step 5: all green (+1 fixed)
    step5 = _out(10, [])
    txt5, _ = check_block(PYTHON, hist, 5, 0, step5, None, None, None, "", clean=True)
    assert txt5 == "Test suite: 10/10 passed (+1 fixed since step 4) (0 regressions)"


def test_proofs_and_regression_proofs_labels_and_import_crash_guard():
    hist = CheckHistory()
    p1 = _out(6, [("test_g1", "tests_proof.test_E06.P"), ("test_g2", "tests_proof.test_E06.P")])
    t1, _ = check_block(PYTHON, hist, 2, 1, p1, "proofs", "cmd", None, "", clean=True)
    assert "Task goals: 4/6 passed, 2 remaining (0 regressions):" in t1

    # Import crash must not falsely claim +2 fixed
    prev_ids = frozenset(["tests_proof.test_E06.P.test_g1", "tests_proof.test_E06.P.test_g2"])
    cur_ids = ["unittest.loader._FailedTest.tests_proof.test_E06"]
    assert newly_passing_for(cur_ids, prev_ids) == frozenset()
    assert "unittest.loader._FailedTest.tests_proof.test_E06" in newly_red_for(cur_ids, prev_ids)

    # Regression proofs failing always flags REGRESSION
    r1 = _out(20, [("test_old_goal", "tests_regress.test_E01.P")])
    tr = format_check_digest(PYTHON, 1, r1, "regression proofs", "cmd", None)
    assert "Earlier feature checks: 19/20 passed — 1 REGRESSION:" in tr
    assert auto_test_header(4, clean=True) == "Automatic test check after 4 edits:"
    assert auto_test_header(4, clean=False).startswith("LOOP-2:")


def test_prove_tail_updates_live_on_check(tmp_path: Path):
    pf = tmp_path / "tests_proof"
    pf.mkdir()
    (pf / "test_E01.py").write_text(
        'import unittest\nclass P(unittest.TestCase):\n'
        '    def test_g1(self):\n        """G1"""\n'
        '    def test_g2(self):\n        """G2"""\n'
    )
    ctx = HookContext(ws=tmp_path, run_check=lambda c, l: (0, ""), step=lambda: 1)
    hook = Prove(ctx, RunConfig(clean_feedback=True))
    assert "Task goals: 2 stated" in hook.tail()
    hook.on_check("proofs", 1, "test_g1 (tests_proof.test_E01.P.test_g1)\nG1 ... ok\ntest_g2 (tests_proof.test_E01.P.test_g2)\nG2 ... FAIL\n")
    assert hook.tail() == "Task goals: 1/2 passing; remaining: test_g2\n"
    hook.on_check("proofs", 0, "test_g1 (tests_proof.test_E01.P.test_g1)\nG1 ... ok\ntest_g2 (tests_proof.test_E01.P.test_g2)\nG2 ... ok\n")
    assert hook.tail() == "Task goals: 2/2 passing (all passing)\n"


def test_post_edit_hunk_and_python_locals_extraction():
    from locarness.feedback import post_edit_hunk, with_python_locals

    assert with_python_locals("python3 -m unittest discover -s tests") == "python3 -m unittest discover --locals -s tests"
    assert with_python_locals("python3 -m unittest discover --locals -s tests") == "python3 -m unittest discover --locals -s tests"
    assert with_python_locals("grep -q foo sheet && (python3 -m unittest discover -s tests)") == "grep -q foo sheet && (python3 -m unittest discover --locals -s tests)"
    assert with_python_locals("python3 -m unittest discover -s tests 2>&1") == "python3 -m unittest discover --locals -s tests 2>&1"
    assert with_python_locals('python3 -c "import pytest; print(1)"') == 'python3 -c "import pytest; print(1)"'
    assert with_python_locals("pytest -q tests/") == "pytest -q tests/"
    assert with_python_locals("cargo test") == "cargo test"

    before = "\n".join(f"line_{i} = {i}" for i in range(1, 20)) + "\n"
    after = before.replace("line_10 = 10", "line_10 = 999")
    hunk = post_edit_hunk(before, after, "sheet/parser.py", ctx=2)
    assert "Updated lines 8–12 of sheet/parser.py" in hunk
    assert "line_10 = 999" in hunk and "│" not in hunk

    tb = (
        f"{SEP}\nERROR: test_g2 (tests_proof.test_E09.ProveE09.test_g2)\n"
        f"{DASH}\nTraceback (most recent call last):\n"
        '  File "/workspace/sheet/parser.py", line 52, in expect\n'
        '    raise SheetSyntaxError(f"expected {kind} but found {tok.text!r}")\n'
        "    kind = 'RPAREN'\n"
        "    self = <sheet.parser._Parser object at 0x1234>\n"
        "    tok = Token(kind='COMMA', text=',', pos=5)\n"
        "sheet.errors.SheetSyntaxError: expected RPAREN but found ','\n\n"
        f"{DASH}\nRan 1 test in 0.001s\n\nFAILED (errors=1)\n"
    )
    out = format_check_digest(PYTHON, 1, tb, "proofs", "cmd", None)
    assert "locals: kind='RPAREN', tok=Token(kind='COMMA', text=',', pos=5)" in out
    assert "self=" not in out


def test_stuck_file_nudge_no_1step_lag_and_repair_try2_refresh(tmp_path: Path):
    from locarness.repair import build_repair_brief
    from locarness.triage import stuck_file_nudge

    s_tok = SimpleNamespace(action="replace", args={"path": "sheet/tokens.py"}, result="replaced in sheet/tokens.py")
    # 3 prior edits to tokens.py, now current step edits evaluate.py -> must NOT fire stale nudge!
    assert stuck_file_nudge([s_tok, s_tok, s_tok], ["sheet/tokens.py", "sheet/evaluate.py"], red=True, current_path="sheet/evaluate.py") == ""
    # 2 prior edits + current step is 3rd edit to tokens.py -> fires cleanly!
    assert "sheet/evaluate.py" in stuck_file_nudge([s_tok, s_tok], ["sheet/tokens.py", "sheet/evaluate.py"], red=True, current_path="sheet/tokens.py")

    rec = {
        "id": "F-001", "slice_title": "Cycles", "edge_case": "cycle",
        "verification_cmd": "pytest", "violated_decisions": [],
        "assertion_diff": "AssertionError: old try-0 error",
        "touched_files": ["sheet/sheet.py"], "anchors": [],
        "attempts": [
            {"attempt": 0, "error": "old try-0 error"},
            {"attempt": 1, "error": "AttributeError: fresh try-1 error"},
        ],
    }
    brief = build_repair_brief(tmp_path, rec, original_goal="x" * 5000)
    assert "Latest attempt error (try 1):" in brief and "fresh try-1 error" in brief
    assert len(brief) < 3500


def test_descriptive_tool_labels_roundtrip_and_rules():
    from locarness.actions import validate
    from locarness.find_symbol import FIND_SYMBOL_ACTION
    from locarness.run_types import GREP_ACTION
    from locarness.tool_labels import apply_tool_labels, to_canonical_step, to_display_call

    raw = [a for a in ACTIONS if a.name not in {"append_file", "to_plan"}] + [FIND_SYMBOL_ACTION, GREP_ACTION]
    labeled = apply_tool_labels(raw, True)
    names = {a.name for a in labeled}
    assert {"read_unshown_file", "edit_file_replace", "write_full_file", "run_test_suite", "submit_solution",
            "find_definition_and_callers", "search_code_text"} <= names
    assert "replace" not in names and "find_symbol" not in names

    # Validate & round-trip descriptive call back to canonical action/args
    payload = {
        "note": "Locate evaluate callers",
        "call": {"action": "find_definition_and_callers", "args": {"symbol_name": "evaluate", "directory": "sheet"}},
    }
    checked = validate(payload, labeled)
    assert to_canonical_step(checked, True) == ("find_symbol", {"name": "evaluate", "scope": "sheet"}, "Locate evaluate callers")

    edit_payload = {
        "note": "Fix bug",
        "call": {"action": "edit_file_replace", "args": {"file_path": "sheet/refs.py", "exact_old_text": "a", "replacement_text": "b"}},
    }
    assert to_canonical_step(validate(edit_payload, labeled), True) == ("replace", {"path": "sheet/refs.py", "old": "a", "new": "b"}, "Fix bug")
    assert to_display_call("replace", {"path": "x.py", "old": "a", "new": "b"}, True) == (
        "edit_file_replace", {"file_path": "x.py", "exact_old_text": "a", "replacement_text": "b"}
    )

    sys_txt = system_text(labeled, clean_feedback=True)
    assert "`edit_file_replace`" in sys_txt and "`run_test_suite`" in sys_txt and "`submit_solution`" in sys_txt
    assert "`replace`" not in sys_txt and "to_plan" not in sys_txt


def test_repair_adapt_keeps_json_on_cutoffs_and_continue_forces_nothink():
    from locarness.repair_adapt import adapt_repair_config
    from locarness.triage import select_step_model

    rc = RunConfig(reply_form="json")
    rc2, notes = adapt_repair_config(rc, ["cut off at the token limit without an action"] * 3, invalid_steps=3)
    assert rc2.reply_form == "json" and "reply_form=template" not in notes
    assert rc2.step_turns == "continue"

    rc3, notes3 = adapt_repair_config(rc, ["invalid JSON: bad", "invalid JSON: bad"], invalid_steps=2)
    assert rc3.reply_form == "template" and "reply_form=template" in notes3

    class _M:
        def with_profile(self, thinking, effort, name):
            return SimpleNamespace(thinking=thinking, name=name)
    m_cont = select_step_model(_M(), length_cutoffs=0, auto_think=True, steps=[], history=None, is_continue=True)
    assert m_cont.thinking is False and m_cont.name == "continue_json"
    base_m = _M()
    assert select_step_model(base_m, length_cutoffs=0, auto_think=True, steps=[SimpleNamespace(action="run_tests", args={}, result="err")] * 2, history=None, think_cooldown=2) is base_m
