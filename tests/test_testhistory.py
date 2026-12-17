"""D-095: the run's check history and the guards that read it (`locarness/testhistory.py`, `run_actions`)."""
from bench.kit import Project
from locarness.fake import ScriptedModel
from locarness.run import RunConfig, run_item
from locarness.run_actions import STALL_LINE
from locarness.store import Store
from locarness.testhistory import CheckHistory

OK = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, auto_tests=False)
STALL = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, auto_tests=False, stall_repeats=3)


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def put(text):
    return step("write_file", path="sheet/ok.txt", content=text)


def _run(tmp_path, script, cfg, accept="grep -q yes sheet/ok.txt"):
    """An item whose acceptance is green exactly when sheet/ok.txt says yes."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Ok", "write yes", primary="expr", accept=accept, budget=10)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    out = run_item(store, ScriptedModel(script), item, ws, cfg)
    return out, [r["result"] for r in store.run_steps(out.run_id)]


def test_a_state_s_verdict_is_its_latest_check():
    h = CheckHistory()
    assert h.verdict("s1") is None, "D-095: a state never checked is untested, not red"
    h.record(3, "s1", False, ["t.T.test_a"])
    h.record(5, "s2", True)
    h.record(7, "s1", True)
    assert h.verdict("s1") is True and h.verdict("s2") is True and h.checks[0].failing == frozenset({"t.T.test_a"}), (
        "D-095: a state's verdict is its latest check")


def test_a_return_to_untested_files_is_tested_first_and_no_circle_when_green(tmp_path):
    out, res = _run(tmp_path, [put("yes\n"), put("no\n"), put("yes\n"), step("to_plan", reason="x")], OK)
    assert "never tested before; the harness ran the checks" in res[2] and "LOOP: the files" not in res[2], (
        "D-095: a return to files never tested is tested first, and green files are no circle")
    assert out.end_reason == "to_plan" and out.report["guards"]["circles"] == 0


def test_a_return_to_files_found_red_is_still_a_circle(tmp_path):
    script = [put("no\n"), step("run_tests"), put("maybe\n"), put("no\n"), put("maybe\n"), step("to_plan", reason="x")]
    out, res = _run(tmp_path, script, OK)
    assert "LOOP: the files are now exactly as they were after step 1" in res[3] and "never tested" not in res[3], (
        "D-095: a return to files found red counts as a circle, as before")
    assert "never tested before" in res[4] and "LOOP: the files" in res[4], "an untested return found red counts too"
    assert out.end_reason == "blocked" and out.steps == 5, "LOOP-4 still blocks at the second circle"


def test_a_return_to_files_that_passed_is_named_and_not_a_circle(tmp_path):
    out, res = _run(tmp_path, [put("yes\n"), step("run_tests"), put("no\n"), put("yes\n"), step("to_plan", reason="x")], OK)
    assert "which passed every check; call done" in res[3], "D-095: a return to files that passed is said, not counted"
    assert out.report["guards"]["circles"] == 0


def test_loop5_tries_done_on_files_never_found_red(tmp_path):
    reads = [step("read_file", path="sheet/ok.txt")] * 4
    out, res = _run(tmp_path, [put("yes\n"), *reads, step("to_plan", reason="never reached")], STALL)
    assert out.end_reason == "accepted" and out.steps == 5, "D-095: LOOP-5 tries done first on files never found red"
    assert STALL_LINE in res[-1] and res[-1].endswith("acceptance tests pass")
    out, res = _run(tmp_path / "red", [put("no\n"), *reads, step("to_plan", reason="never reached")], STALL)
    assert out.end_reason == "blocked" and STALL_LINE in res[-1] and "LOOP-5: the last 3 steps" in res[-1], (
        "a failing acceptance on the done path still ends the stall as blocked")


def test_newly_red_is_failing_now_and_not_at_the_previous_check_and_never_an_unimported_module():
    from locarness.testhistory import Check, newly_red
    previous = Check(3, "h3", False, frozenset({"tests.test_a.T.test_old", "unittest.loader._FailedTest.tests.test_b"}))
    now = ["tests.test_a.T.test_old", "tests.test_a.T.test_new", "tests.test_b.T.test_x"]
    assert newly_red(now, previous) == {"tests.test_a.T.test_new"}, (
        "D-095-newly: a test failing now and not at the previous check is newly red; one still failing is not")
    assert "tests.test_b.T.test_x" not in newly_red(now, previous), "a test whose module did not import before never ran there"
    assert newly_red(now, None) == frozenset(), "with no previous check nothing is newly red"


def test_edit_steps_are_written_as_runs():
    from locarness.run_actions import _steps_text
    assert _steps_text([4, 5, 6, 8]) == "4–6, 8" and _steps_text([7]) == "7" and _steps_text([]) == "", (
        "D-095-steps: the count line names the edit steps as runs")
