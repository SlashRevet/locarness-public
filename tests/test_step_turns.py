"""D-215 part 1: the continue turn, a unit of the step's call (`locarness/step_turns.py`), driven by the scripted fake model."""
import json
from dataclasses import replace

import pytest

from bench.kit import TEST_CMD, Project
from bench.runner import parse_overrides, run_config
from locarness.config import init_workspace, load_config
from locarness.fake import ScriptedModel
from locarness.llm import Completion
from locarness.register import config_flags
from locarness.reply_forms import reply_form
from locarness.run import RunConfig, run_item
from locarness.step_turns import ContinueTurn, SingleTurn, merge, step_turns
from locarness.store import Store

BASE = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)
CONT = replace(BASE, step_turns="continue")
TOLD = "NOTE: n\nACTION: to_plan\nREASON:\n<<<\nconflict\n>>>"
TODAYS_CUTOFF = "cut off at the token limit without an action; keep the next answer short"


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def capped(reasoning="I plan: read the file, then edit it.", prompt=3000, completion=4096, seconds=60.0, text=""):
    return Completion(text, None, reasoning, prompt, completion, seconds, "length", "invalid")


def answered(text, reasoning="", prompt=7200, completion=300, seconds=8.0):
    return Completion(text, None, reasoning, prompt, completion, seconds, "stop")


@pytest.fixture
def env(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=10)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    return store, item, ws


def metrics(store, name):
    return [r[0] for r in store.db.execute("SELECT value FROM metrics WHERE name = ?", (name,)).fetchall()]


def test_the_default_unit_is_one_call_a_step_and_a_capped_reply_is_todays_cutoff(env):
    store, item, ws = env
    assert RunConfig().step_turns == "single" and isinstance(step_turns("single"), SingleTurn), "TURNS-default: dark, today's step"
    model = ScriptedModel([capped(), step("to_plan", reason="x")])
    out = run_item(store, model, item, ws, BASE)
    rows = store.run_steps(out.run_id)
    assert len(model.seen) == 2 and [r["result"] for r in rows][0] == TODAYS_CUTOFF and [r["valid"] for r in rows] == [0, 1], (
        "TURNS-default: a capped reply with reasoning is one call and the cut-off of today; the next step calls again")
    assert metrics(store, "continue_turn") == [] and metrics(store, "length_cutoff") == [1.0]


def test_a_continue_turn_hands_the_reasoning_back_as_content_and_is_one_step(env):
    store, item, ws = env
    first = capped(reasoning="Plan: the file is short, replace the flag.", prompt=3000, completion=4096, seconds=60.0)
    model = ScriptedModel([first, Completion(json.dumps(step("to_plan", reason="x")), None, "Now the call.", 7200, 300, 8.0, "stop")])
    out = run_item(store, model, item, ws, CONT)
    assert len(model.seen) == 2 and model.seen[1] == [*model.seen[0], {"role": "assistant", "content": first.reasoning},
                                                      {"role": "user", "content": reply_form("json").continue_line()}], (
        "TURNS-send: the follow-up is the same messages, then the reasoning as the assistant's content, then the form's continue line")
    rows = store.run_steps(out.run_id)
    assert [(r["action"], r["valid"]) for r in rows] == [("to_plan", 1)] and out.steps == 1, "TURNS-one-step: both calls are one step"
    row = rows[0]
    assert json.loads(row["prompt"]) == model.seen[1], "TURNS-record: the step's prompt is the conversation the answer came from"
    assert first.reasoning in row["reasoning"] and "Now the call." in row["reasoning"], "TURNS-reasoning: both calls' reasoning are kept"
    assert (row["completion_tokens"], row["seconds"], row["prompt_tokens"]) == (4396, 68.0, 7200), (
        "TURNS-merge: the work of both calls is summed; the prompt tokens are the stored conversation's")
    assert metrics(store, "continue_turn") == [1.0] and metrics(store, "first_call_prompt_tokens") == [3000.0] and (
        metrics(store, "first_call_completion_tokens") == [4096.0] and metrics(store, "first_call_seconds") == [60.0]), (
        "TURNS-first-call: the first call's own numbers stay beside the sums")
    assert metrics(store, "length_cutoff") == [], "a continued step is not a cut-off"


@pytest.mark.parametrize("first", [
    capped(text='{"note": "x", "call": {"act'),  # cut inside the answer: there is text to repair, not reasoning to hand back
    capped(reasoning=""),  # cut with nothing to hand back
    Completion("", None, "reasoned and stopped", 3000, 400, 5.0, "stop"),  # not cut at the cap
], ids=["text", "no-reasoning", "stopped"])
def test_the_continue_turn_is_only_for_a_reply_cut_with_reasoning_and_no_answer(env, first):
    store, item, ws = env
    model = ScriptedModel([first, step("to_plan", reason="x")])
    run_item(store, model, item, ws, CONT)
    assert len(model.seen) == 2 and [len(m) for m in model.seen] == [2, 2] and metrics(store, "continue_turn") == [], (
        "TURNS-wants: no follow-up unless the reply was cut at the cap with no answer text and with reasoning; the next call is the next step")


def test_a_follow_up_that_is_cut_too_is_todays_cutoff_and_counts_once(env):
    store, item, ws = env
    script = [capped(), capped(reasoning="more"), step("read_file", path="sheet/__init__.py"), capped(), capped(reasoning="more"), step("to_plan", reason="x")]
    out = run_item(store, ScriptedModel(list(script)), item, ws, replace(CONT, cutoffs_per_run=2))
    rows = store.run_steps(out.run_id)
    assert out.end_reason == "error" and out.steps == 3, "TURNS-cut-counts: two cut follow-ups are two cutoffs, the cap of 2 ends the run at the third step"
    assert rows[0]["result"] == TODAYS_CUTOFF and rows[0]["valid"] == 0, "TURNS-cut-line: the cut-off line is today's"
    assert rows[2]["result"] == "cut off at the token limit without an action; 2 cutoffs in this run, the cap is 2"
    assert metrics(store, "length_cutoff") == [1.0, 1.0] and metrics(store, "continue_turn") == [1.0, 1.0], "TURNS-cut-record: a cut step still says it was continued, with the first call's numbers"
    assert rows[0]["completion_tokens"] == 8192 and "more" in rows[0]["reasoning"]


def test_a_follow_up_that_would_not_fit_or_failed_leaves_the_first_reply_cut_off_and_says_why(env):
    store, item, ws = env
    model = ScriptedModel([capped(completion=20000), step("to_plan", reason="x")])
    run_item(store, model, item, ws, CONT)
    assert [len(m) for m in model.seen] == [2, 2], "TURNS-fit: no follow-up when the reasoning leaves no room in the context"
    assert any("no continue turn" in r.body for r in store.records(kind="EV")), "TURNS-fit: the reason is an EV record"

    def broken(messages):
        raise RuntimeError("connection reset")
    store.set_status(item, "approved")
    model = ScriptedModel([capped(), broken, step("to_plan", reason="x")])
    out = run_item(store, model, item, ws, CONT)
    rows = store.run_steps(out.run_id)
    assert rows[0]["result"] == TODAYS_CUTOFF and rows[0]["output"] == "" and rows[0]["completion_tokens"] == 4096, (
        "TURNS-fail: a failed follow-up leaves the first reply as the step, cut off, with its own record")
    assert any("the continue call failed: connection reset" in r.body for r in store.records(kind="EV")), "TURNS-fail: the failure is an EV record"
    assert out.end_reason == "to_plan", "the run goes on with the next step"


def test_the_continue_turn_comes_before_the_repair_turn_and_the_repair_goes_on_the_follow_up(env):
    store, item, ws = env
    cfg = replace(CONT, reply_form="template", repair_turns=1)
    first = capped(reasoning="Plan: hand the task back.")
    model = ScriptedModel([first, answered("I will hand this back."), answered(TOLD)])
    out = run_item(store, model, item, ws, cfg)
    cont, rep = model.seen[1], model.seen[2]
    assert cont[-2:] == [{"role": "assistant", "content": first.reasoning}, {"role": "user", "content": reply_form("template").continue_line()}], (
        "TURNS-order: the first follow-up is the continue turn, in the template form's own line")
    assert rep[:len(cont)] == cont and rep[-2]["content"] == "I will hand this back." and "could not be read" in rep[-1]["content"], (
        "TURNS-order: the repair turn comes after, on the follow-up conversation, with the follow-up's reply")
    rows = store.run_steps(out.run_id)
    assert [(r["action"], r["valid"]) for r in rows] == [("to_plan", 1)], "three calls, one step"
    assert metrics(store, "continue_turn") == [1.0] and metrics(store, "repair_turn") == [1.0]


def test_merge_keeps_the_answer_both_reasonings_and_the_sums():
    a = Completion("", None, "first", 10, 100, 1.0, "length", "x")
    b = Completion("answer", {"k": 1}, "second", 30, 50, 2.0, "stop")
    m = merge(a, b)
    assert (m.text, m.data, m.finish_reason, m.prompt_tokens, m.completion_tokens, m.seconds) == ("answer", {"k": 1}, "stop", 30, 150, 3.0), "TURNS-merge"
    assert m.reasoning.startswith("first") and m.reasoning.endswith("second")
    assert merge(a, Completion("t", None, "", 1, 1, 1.0, "stop")).reasoning == "first", "no second reasoning, no mark"


def test_an_unknown_unit_fails_before_any_call_and_the_project_config_names_one(env, tmp_path):
    with pytest.raises(ValueError, match="unknown step_turns"):
        step_turns("twice")
    store, item, ws = env
    model = ScriptedModel([step("to_plan", reason="x")])
    with pytest.raises(ValueError, match="unknown step_turns"):
        run_item(store, model, item, ws, replace(BASE, step_turns="twice"))
    assert model.seen == [], "TURNS-unknown-run: nothing was sent"
    assert isinstance(step_turns("continue"), ContinueTurn)
    init_workspace(tmp_path)
    path = tmp_path / ".locarness" / "config.toml"
    text = path.read_text()
    assert "# step_turns" in text, "lc init writes the key commented out"
    assert load_config(tmp_path).run_config().step_turns == "single", "CONFIG-turns: the default reaches the run"
    path.write_text(text.replace("[model]\n", '[model]\nstep_turns = "continue"\n', 1))
    assert load_config(tmp_path).run_config().step_turns == "continue", "CONFIG-turns: [model] step_turns reaches the run"
    path.write_text(text.replace("[model]\n", '[model]\nstep_turns = "twice"\n', 1))
    with pytest.raises(ValueError, match="unknown step_turns"):
        load_config(tmp_path)


def test_the_bench_and_the_register_carry_the_unit(env):
    item = Project().by_id["E08"]
    from bench.runner import BenchOptions
    cfg = run_config(Project(), item, None, BenchOptions(run_overrides=parse_overrides(["step_turns=continue"])))
    assert cfg.step_turns == "continue" and run_config(Project(), item).step_turns == "single", "TURNS-bench: --cfg step_turns reaches the run"
    flags = {f.name: f for f in config_flags(__import__("pathlib").Path("."))}
    assert "step_turns" in flags and "D-215" in flags["step_turns"].comment, "TURNS-register: the SessionStart register lists the flag with its decision"
