"""D-218 (R-869): the step budget's end is checked by what a `done` runs, once, by code; a state that passes ends the run as accepted with a mark."""
import ast
import inspect
import textwrap
import shutil
import subprocess

import pytest
from test_bench_split import offline, reads, split_run, stage14
from test_prove import PROVE_CFG, WEAK_ACCEPT, install_e01_proof, reference_writes, step

from bench.kit import TEST_CMD, Project
from locarness import run_actions, run_finish
from locarness.attempts import THINK_SECOND, run_attempts
from locarness.fake import ScriptedModel
from locarness.run import RunConfig, resume_run, run_item
from locarness.store import Store
from locarness.web.views import report

assert offline  # the fixture of test_bench_split, used by the slice test

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)
WRONG = [step("write_file", path="sheet/tokens.py", content="x = 1\n")]


def called(fn) -> set[str]:
    """The names a function calls (its code, not its docstring)."""
    return {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "") for n in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(fn)))) if isinstance(n, ast.Call)}


def make(tmp_path, budget, hooks=None, accept=TEST_CMD):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=accept, budget=budget, hooks=hooks)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    return store, item, ws


def evs(store):
    return [r for r in store.records(kind="EV") if r.title.startswith("final check at the budget's end")]


def metric(store, name):
    return [r[0] for r in store.db.execute("SELECT value FROM metrics WHERE name = ?", (name,)).fetchall()]


@docker
def test_the_right_edit_on_the_last_step_without_a_done_ends_accepted_and_carries_the_mark(tmp_path):
    right = reference_writes(tmp_path)
    store, item, ws = make(tmp_path, len(right))
    model = ScriptedModel(list(right))
    out = run_item(store, model, item, ws, CFG)
    assert out.end_reason == "accepted" and out.steps == len(right) and store.record(item).status == "done", (
        f"FINAL-accept: the right state at the last step is accepted by code: {out.end_reason}")
    assert out.report["guards"]["budget_done"] == 1 and out.report["guards"]["green_done"] == 0, "FINAL-mark: the mark is in the report's guards, beside GREEN-1's"
    text = store.resolve(out.summary_anchor)[0].text
    assert "- Done by: code at the budget's end (D-218)" in text and "**accepted**" in text, f"FINAL-mark-text: the summary block says who said done: {text}"
    assert report(store, out.run_id)["fields"]["Done by"] == "code at the budget's end (D-218)", "FINAL-mark-view: the UI's reading of the run carries it"
    last = store.run_steps(out.run_id)[-1]["id"]
    assert metric(store, "final_check") == [1.0] and [e.title for e in evs(store)] == [f"final check at the budget's end, {item}: passed"], (
        "FINAL-record: the check's result is an EV record and a metric on the last step, so a reader sees it ran and what it returned")
    assert len(model.seen) == len(right) and not any("final check" in m["content"].lower() or "D-218" in m["content"] for msgs in model.seen for m in msgs), (
        "FINAL-unseen: no new step, no prompt line: the model is never shown the check")
    assert last and store.run(out.run_id)["end_reason"] == "accepted"


@docker
def test_a_wrong_final_state_ends_budget_as_today_and_the_restart_follows(tmp_path):
    store, item, ws = make(tmp_path, len(WRONG))
    out = run_item(store, ScriptedModel(list(WRONG)), item, ws, CFG)
    assert out.end_reason == "budget" and store.record(item).status == "blocked", "FINAL-reject: a state that does not pass ends as `budget`, as before"
    assert out.report["guards"]["budget_done"] == 0 and "Done by" not in store.resolve(out.summary_anchor)[0].text, "FINAL-reject-mark: no mark"
    assert metric(store, "final_check") == [0.0] and [e.title for e in evs(store)] == [f"final check at the budget's end, {item}: failed"], (
        "FINAL-record: a failed check is recorded too, with what it returned")
    assert "FAIL" in evs(store)[0].body, "FINAL-record: the body is what the acceptance said"
    restarts = run_attempts(lambda k: out, lambda o: o.end_reason, 1, THINK_SECOND)
    assert len(restarts) == 2, "FINAL-restart: a run that ended `budget` is restarted as today (D-105, D-117)"
    right = type("O", (), {"end_reason": "accepted"})()
    assert len(run_attempts(lambda k: right, lambda o: o.end_reason, 1, THINK_SECOND)) == 1, "FINAL-restart: an accepted run is not restarted"


@docker
def test_with_the_flag_off_the_same_right_state_ends_budget_and_nothing_is_recorded(tmp_path):
    right = reference_writes(tmp_path)
    store, item, ws = make(tmp_path, len(right))
    assert RunConfig().final_check is True, "FINAL-default: on by default (D-218)"
    out = run_item(store, ScriptedModel(list(right)), item, ws, RunConfig(**{**CFG.__dict__, "final_check": False}))
    assert out.end_reason == "budget" and out.report["guards"]["budget_done"] == 0, "FINAL-flag: off = `budget` as before, on the same right final state"
    assert evs(store) == [] and metric(store, "final_check") == [], "FINAL-flag: and the check did not run at all"


@docker
def test_with_the_prove_hook_a_failing_proof_keeps_the_budget_ending_and_a_passing_one_accepts(tmp_path):
    store, item, ws = make(tmp_path, 1, hooks=["prove"], accept=WEAK_ACCEPT)
    install_e01_proof(tmp_path, ws)
    weak = [step("write_file", path="sheet/errors.py", content="class SheetSyntaxError(Exception):\n    pass\n")]
    out = run_item(store, ScriptedModel(list(weak)), item, ws, PROVE_CFG)
    assert out.end_reason == "budget", "FINAL-prove: the acceptance passes and a proof fails: the check is the veto of a `done`, so `budget`"
    assert "unproven goals" in evs(store)[0].body, f"FINAL-prove: the record says which goal: {evs(store)[0].body}"
    right = reference_writes(tmp_path)
    tmp2 = tmp_path / "second"
    tmp2.mkdir()
    store2, item2, ws2 = make(tmp2, len(right), hooks=["prove"], accept=WEAK_ACCEPT)
    install_e01_proof(tmp2, ws2)
    out2 = run_item(store2, ScriptedModel(list(right)), item2, ws2, PROVE_CFG)
    assert out2.end_reason == "accepted" and out2.report["guards"]["budget_done"] == 1, "FINAL-prove: with every goal proven the budget's end is accepted"


@docker
def test_the_budgets_end_and_done_go_through_the_same_function(tmp_path, monkeypatch):
    calls = []
    real = run_actions.RunActions.check_done

    def spy(self, step_id):
        calls.append(("budget" if len(self.steps) >= self.budget and self.steps[-1].action != "done" else "done", step_id))
        return real(self, step_id)
    monkeypatch.setattr(run_actions.RunActions, "check_done", spy)
    right = reference_writes(tmp_path)
    store, item, ws = make(tmp_path, len(right) + 5)
    run_item(store, ScriptedModel([*right, step("done", summary="d")]), item, ws, CFG)
    assert len(calls) == 1 and calls[0][0] == "done", f"FINAL-same-done: a `done` calls check_done: {calls}"
    calls.clear()
    tmp2 = tmp_path / "b"
    tmp2.mkdir()
    store2, item2, ws2 = make(tmp2, len(right))
    run_item(store2, ScriptedModel(list(right)), item2, ws2, CFG)
    assert len(calls) == 1 and calls[0][0] == "budget", f"FINAL-same-budget: the budget's end calls the same function, once: {calls}"
    assert not {"after_accept", "_accept"} & called(run_actions.RunActions.execute), "FINAL-same-source: `done` has no inline copy of the check"
    assert "check_done" in called(run_finish.budget_end) and not {"after_accept", "_accept"} & called(run_finish.budget_end), (
        "FINAL-same-source: nor has the budget's end")


@docker
def test_a_resumed_run_that_is_already_at_its_budget_takes_the_same_check(tmp_path, monkeypatch):
    right = reference_writes(tmp_path)
    store, item, ws = make(tmp_path, len(right))
    started = []

    def stop(run):
        raise KeyboardInterrupt  # the harness stopped after the last step, before the run was finished
    monkeypatch.setattr("locarness.run.budget_end", stop)
    with pytest.raises(KeyboardInterrupt):
        run_item(store, ScriptedModel(list(right)), item, ws, CFG, on_start=started.append)
    monkeypatch.undo()
    assert store.run(started[0])["ended"] is None, "the run is unfinished, with every step used"
    model = ScriptedModel([])
    out = resume_run(store, model, started[0], ws, CFG)
    assert out.end_reason == "accepted" and out.report["guards"]["budget_done"] == 1 and model.seen == [], (
        "FINAL-resume: a resumed run at its budget is checked, without a model call")


def test_a_slice_that_uses_its_budget_on_a_green_workspace_now_ends_accepted_and_hands_on(tmp_path, offline):
    write = stage14(tmp_path)
    stall = [step("read_file", path="sheet/refs.py")] * 4
    entries, model, out = split_run(tmp_path, [write("sheet/tokens.py", "GREEN"), *reads("a", 4), *stall, *stall])
    a = entries["E15a"]
    assert (a["end_reason"], a["handed_on"], a["attempts"], a["guards"]["budget_done"]) == ("accepted", True, 1, 1), (
        f"FINAL-slice: the slice runner's own case (D-206) is now the loop's: the green slice ends accepted, marked, and nothing restarts: {a}")
