"""Regression tests for Backlog #37 (Best-Checkpoint Ratchet, note maxLength, budget ext, GREEN-1 syntax guard) and bench parallel workers."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from bench.run import build_parser, parse_base_urls
from locarness.actions import Action, action_schema
from locarness.lang import language_for
from locarness.ratchet import BestCheckpoint, is_syntax_only_cmd, make_score, settle_if_worse
from locarness.run_types import StepView
from locarness.triage import progress_budget_extension
from locarness.workspace import snapshot_workspace


def test_action_schema_caps_note_length():
    schema = action_schema([Action("run_tests", "run", {})])
    assert schema["properties"]["note"]["maxLength"] == 350
    schema700 = action_schema([Action("run_tests", "run", {})], note_max_length=700)
    assert schema700["properties"]["note"]["maxLength"] == 700


def test_is_syntax_only_cmd_detects_compileall_and_py_compile():
    assert is_syntax_only_cmd("python3 -m compileall -q sheet") is True
    assert is_syntax_only_cmd("python3 -m py_compile a.py") is True
    assert is_syntax_only_cmd("true") is True
    assert is_syntax_only_cmd("python3 -m unittest discover -s tests -t .") is False


def test_make_score_orders_regressions_then_failures_then_passing():
    lang = language_for("python3 -m unittest discover -s tests -t .")
    ok_out = "......\n----------------------------------------------------------------------\nRan 6 tests in 0.01s\n\nOK\n"
    fail_out = (
        "FAIL: test_a (tests.test_x.T)\n----------------------------------------------------------------------\n"
        "Traceback (most recent call last):\n  AssertionError\n\n"
        "----------------------------------------------------------------------\nRan 6 tests in 0.01s\n\nFAILED (failures=1)\n"
    )
    s_green, _ = make_score(0, ok_out, lang)
    s_one_fail, ids = make_score(1, fail_out, lang)
    s_reg, _ = make_score(1, fail_out, lang, extra_checks=[("regression proofs", 1, fail_out)])
    s_crash, _ = make_score(1, "SyntaxError: bad", lang)
    assert s_green < s_one_fail < s_crash < s_reg
    assert len(ids) == 1


def test_best_checkpoint_ratchets_and_restores_on_regression(tmp_path: Path):
    f = tmp_path / "mod.py"
    f.write_text("v = 0\n")
    rat = BestCheckpoint(tmp_path)
    rat.seed((0, 4, -2), label="step-0")

    f.write_text("v = 1\n")
    assert rat.observe((0, 1, -5), label="step-5") is True  # strictly better

    f.write_text("v = 2\n")
    assert rat.observe((2, 3, -3), label="step-8") is False  # regressed

    reverted = rat.restore_if_regressed()
    assert reverted and f.read_text() == "v = 1\n"
    assert rat.summary()["best_label"] == "step-5" and rat.summary()["restored"] is True


def test_settle_if_worse_keeps_improved_workspace_and_reverts_regressed(tmp_path: Path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "__init__.py").write_text("")
    (tmp_path / "tests" / "test_m.py").write_text(
        "import unittest\nimport mod\nclass T(unittest.TestCase):\n"
        "    def test_1(self): self.assertEqual(mod.x, 1)\n"
        "    def test_2(self): self.assertEqual(mod.y, 2)\n"
    )
    (tmp_path / "mod.py").write_text("x = 1\ny = 0\n")
    prev_snap = snapshot_workspace(tmp_path)
    cmd = "python3 -m unittest discover -s tests -t ."
    sb = {"local_exec": True}

    # Case 1: improved (2/2 passing vs 1/2) -> KEEP improved workspace!
    (tmp_path / "mod.py").write_text("x = 1\ny = 2\n")
    assert settle_if_worse(tmp_path, prev_snap, (0, 1, -1), cmd, sandbox=sb) is False
    assert (tmp_path / "mod.py").read_text() == "x = 1\ny = 2\n"

    # Case 2: regressed (0/2 passing vs 1/2) -> RESTORE prev_snap!
    (tmp_path / "mod.py").write_text("x = 0\ny = 0\n")
    assert settle_if_worse(tmp_path, prev_snap, (0, 1, -1), cmd, sandbox=sb) is True
    assert (tmp_path / "mod.py").read_text() == "x = 1\ny = 0\n"


def test_progress_budget_extension_allows_single_circle_on_shrinking_failures():
    run = SimpleNamespace(
        budget=20,
        circles=1,
        steps=[
            StepView(19, "n", "replace", {"path": "a.py", "old": "1", "new": "2"}, "replaced in a.py"),
            StepView(20, "n", "replace", {"path": "a.py", "old": "2", "new": "3"}, "replaced in a.py"),
        ],
        history=SimpleNamespace(checks=[
            SimpleNamespace(failing=frozenset({"t1", "t2", "t3", "t4"})),
            SimpleNamespace(failing=frozenset({"t1", "t2"})),
        ]),
    )
    assert progress_budget_extension(run) == 6
    run.circles = 2
    assert progress_budget_extension(run) == 0


def test_bench_run_parses_workers_and_multi_urls():
    ap = build_parser()
    a = ap.parse_args(["--model", "m", "--label", "pl-x", "--workers", "4", "--base-url", "http://127.0.0.1:8001/v1, http://127.0.0.1:8002/v1"])
    assert a.workers == 4 and a.edge_audit is False
    assert parse_base_urls(a.base_url) == ["http://127.0.0.1:8001/v1", "http://127.0.0.1:8002/v1"]
    a2 = ap.parse_args(["--model", "m", "--label", "pl-x", "--repair", "--edge-audit"])
    assert a2.repair is True and a2.edge_audit is True


def test_import_error_failed_test_scores_as_crash_not_single_failure():
    lang = language_for("python3 -m unittest discover -s tests -t .")
    import_err = (
        "ERROR: tests.test_e06_refs (unittest.loader._FailedTest)\n"
        "----------------------------------------------------------------------\n"
        "ImportError: cannot import name 'Ref' from 'sheet.ast'\n\n"
        "----------------------------------------------------------------------\n"
        "Ran 17 tests in 0.01s\n\nFAILED (errors=1)\n"
    )
    four_fails = (
        "FAIL: test_a (tests.test_e06_refs.T)\n----------------------------------------------------------------------\nAssertionError\n\n"
        "FAIL: test_b (tests.test_e06_refs.T)\n----------------------------------------------------------------------\nAssertionError\n\n"
        "FAIL: test_c (tests.test_e06_refs.T)\n----------------------------------------------------------------------\nAssertionError\n\n"
        "FAIL: test_d (tests.test_e06_refs.T)\n----------------------------------------------------------------------\nAssertionError\n\n"
        "----------------------------------------------------------------------\n"
        "Ran 21 tests in 0.01s\n\nFAILED (failures=4)\n"
    )
    s_import, _ = make_score(1, import_err, lang)
    s_real, _ = make_score(1, four_fails, lang)
    assert s_real < s_import  # real 17/21 working state MUST beat an ImportError module crash!


def test_pick_best_workspace_preserves_better_earlier_attempt(tmp_path: Path):
    from locarness.ratchet import pick_best_workspace

    def _mk_ws(name: str, code: str) -> Path:
        ws = tmp_path / name
        (ws / "tests").mkdir(parents=True)
        (ws / "tests" / "__init__.py").write_text("")
        (ws / "tests" / "test_m.py").write_text(
            "import unittest\nimport mod\nclass T(unittest.TestCase):\n"
            "    def test_1(self): self.assertEqual(mod.x, 1)\n"
            "    def test_2(self): self.assertEqual(mod.y, 2)\n"
        )
        (ws / "mod.py").write_text(code)
        return ws

    ws1 = _mk_ws("a1", "x = 1\ny = 0\n")  # 1/2 passing
    ws2 = _mk_ws("a2", "x = 0\ny = 0\n")  # 0/2 passing (worse restart!)
    cmd = "python3 -m unittest discover -s tests -t ."
    assert pick_best_workspace([ws1, ws2], cmd, sandbox={"local_exec": True}) == 0

    ws3 = _mk_ws("a3", "x = 1\ny = 0\n")  # tie -> prefers latest
    assert pick_best_workspace([ws1, ws3], cmd, sandbox={"local_exec": True}) == 1


def test_noop_circuit_breaker_and_loop5_syntax_guard():
    from locarness.run_actions import RunActions
    from locarness.run_types import RunConfig

    class _Dummy(RunActions):
        def __init__(self, accept: str, max_noops: int):
            self.cfg = RunConfig(max_consecutive_noops=max_noops, stall_repeats=3)
            self.accept = accept
            self.steps = []
            self.view = SimpleNamespace(keep=lambda _a, r: r)
            self.history = SimpleNamespace(verdict=lambda _s: None)
            self.called_done = False

        def _state(self) -> str:
            return "s"

        def execute(self, name: str, args: dict, step_id: str):
            if name == "done":
                self.called_done = True
            return "ok", "accepted"

    d = _Dummy("python3 -m unittest discover -s tests", max_noops=3)
    for idx, msg in enumerate(["nothing changed: same", "nothing changed: same", "replaced in a.py", "nothing changed: same", "nothing changed: same"], 1):
        d.steps.append(StepView(idx, "n", "replace", {"path": "a.py", "old": str(idx), "new": str(idx)}, ""))
        assert d._loop5(msg, None)[1] is None
    d.steps.append(StepView(6, "n", "replace", {"path": "a.py", "old": "6", "new": "6"}, ""))
    res, end = d._loop5("nothing changed: same", None)
    assert end == "blocked" and "NOOP-CIRCUIT" in res

    # LOOP-5 stall must NOT auto-accept syntax-only compileall commands
    d2 = _Dummy("python3 -m compileall -q sheet", max_noops=0)
    d2.steps = [
        StepView(1, "n", "read_file", {"path": "a.py"}, "x"),
        StepView(2, "n", "read_file", {"path": "a.py"}, "x"),
        StepView(3, "n", "read_file", {"path": "a.py"}, "x"),
        StepView(4, "n", "read_file", {"path": "a.py"}, "x"),
    ]
    res2, end2 = d2._loop5("x", None)
    assert end2 == "blocked" and d2.called_done is False and "LOOP-5:" in res2


def test_bench_run_parses_no_self_rescue():
    ap = build_parser()
    a1 = ap.parse_args(["--model", "m", "--label", "pl-x"])
    a2 = ap.parse_args(["--model", "m", "--label", "pl-x", "--no-self-rescue"])
    assert a1.self_rescue is True and a2.self_rescue is False


