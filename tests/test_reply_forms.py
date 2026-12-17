"""D-201 (R-658, R-662): the reply forms. The JSON form keeps today's prompt and request byte for byte; the template form
asks without `response_format` and reads the owner's labelled step."""
import json
from pathlib import Path

import httpx
import pytest

from bench.kit import TEST_CMD, Project
from bench.records import step_call
from bench.runner import _call, parse_overrides
from locarness.actions import Action, action_schema, validate
from locarness.config import init_workspace, load_config
from locarness.fake import ScriptedModel
from locarness.llm import Completion, OpenAICompatModel
from locarness.reply_forms import JsonForm, TemplateForm, reply_form
from locarness.run import Run, RunConfig, run_item
from locarness.run_prompt import system_text
from locarness.store import Store, stored_step
from locarness.web import steplog
from spikes.replay_calls import prompt_actions

FIXTURE = Path(__file__).parent / "fixtures" / "e15_system_prompt.txt"  # step 1 of pl-vanilla-lms-E15-r9, recorded 2026-10-15
ACTIONS = [Action("replace", "", {"path": "string", "old": "string", "new": "string"}), Action("done", "", {"summary": "string"}),
           Action("run_tests", "", {})]


def _body(schema: dict | None) -> dict:
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}], "usage": {}})
    model = OpenAICompatModel("m", "http://x/v1", thinking=False, http=httpx.Client(transport=httpx.MockTransport(handler)))
    model.complete([{"role": "user", "content": "u"}], schema, max_tokens=64, temperature=0.3)
    return sent


def test_the_json_form_keeps_todays_system_prompt_byte_for_byte():
    recorded = FIXTURE.read_text()
    rebuilt = system_text(prompt_actions([{"role": "system", "content": recorded}]), reply_rule=JsonForm().rule())
    assert rebuilt == recorded, "REPLY-json-prompt: with reply_form json the recorded E15 system prompt is rebuilt byte for byte"


def test_the_json_form_keeps_todays_request_and_the_template_form_sends_no_schema():
    assert _body(JsonForm().schema(ACTIONS)) == _body(action_schema(ACTIONS)), "REPLY-json-body: the JSON form's request is today's"
    assert "response_format" not in _body(TemplateForm().schema(ACTIONS)), (
        "REPLY-template-no-schema: the template form never sends response_format (FreeToken refuses it, R-601)")


def test_the_template_form_reads_a_labelled_step_and_names_a_missing_action():
    form = TemplateForm()
    data, err = form.read("NOTE: done\nACTION: done\nsummary: All tests pass.", ACTIONS)
    assert err is None and validate(data, ACTIONS) == ("done", {"summary": "All tests pass."}, "done"), (
        "REPLY-template-read: a known label in any case is read (R-656)")
    assert form.read("just prose", ACTIONS) == (None, "no ACTION: line"), "REPLY-template-read: no ACTION is an error"
    assert "<<<" in form.rule() and "<<<" in form.repair("x"), "the rule and the repair text show the block form"


def test_an_unknown_reply_form_fails_before_any_call():
    assert reply_form("json").name == "json" and reply_form("template").name == "template"
    with pytest.raises(ValueError, match="unknown reply_form"):
        reply_form("xml")


def _reply(text: str) -> Completion:
    return Completion(text=text, data=None, reasoning="", prompt_tokens=100, completion_tokens=40, seconds=0.0, finish_reason="stop")


@pytest.fixture
def env(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=3)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    return store, item, ws


CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)
TO_PLAN = "NOTE: The task conflicts with a decision.\nACTION: to_plan\nREASON:\n<<<\nconflict\n>>>"


def test_a_template_run_asks_without_a_schema_and_reads_the_labelled_step(env):
    store, item, ws = env
    model = ScriptedModel([_reply(TO_PLAN)])
    out = run_item(store, model, item, ws, RunConfig(**{**CFG.__dict__, "reply_form": "template"}))
    assert model.schemas[0] is None and "Reply in exactly this form" in model.seen[0][0]["content"], (
        "REPLY-run: a template run asks with the template rule and without response_format")
    rows = store.run_steps(out.run_id)
    assert [(r["action"], r["valid"]) for r in rows] == [("to_plan", 1)] and rows[0]["output"] == TO_PLAN, (
        "REPLY-read: the labelled reply is the step, the raw reply is what the store keeps")


def test_a_repair_turn_reads_the_second_reply_and_keeps_the_first_as_evidence(env):
    store, item, ws = env
    model = ScriptedModel([_reply("I will hand this back."), _reply(TO_PLAN)])
    out = run_item(store, model, item, ws, RunConfig(**{**CFG.__dict__, "reply_form": "template", "repair_turns": 1}))
    second = model.seen[1]
    assert second[-2] == {"role": "assistant", "content": "I will hand this back."} and "could not be read" in second[-1]["content"], (
        "REPAIR-turn: the failed reply goes back once with the form's repair message, inside the step")
    rows = store.run_steps(out.run_id)
    assert [(r["action"], r["valid"]) for r in rows] == [("to_plan", 1)], "the repaired reply is the step (one step, not two)"
    assert store.db.execute("SELECT COUNT(*) FROM metrics WHERE name = 'repair_turn'").fetchone()[0] == 1
    assert any(r.title.startswith("repair turn in") and r.body == "I will hand this back." for r in store.records(kind="EV")), (
        "REPAIR-turn: the first reply is kept as an EV record")


def test_without_repair_turns_an_unreadable_reply_is_an_invalid_step_as_today(env):
    store, item, ws = env
    model = ScriptedModel([_reply("I will hand this back."), _reply(TO_PLAN)])
    out = run_item(store, model, item, ws, RunConfig(**{**CFG.__dict__, "reply_form": "template"}))
    rows = store.run_steps(out.run_id)
    assert [r["valid"] for r in rows] == [0, 1] and rows[0]["result"] == "invalid action: unreadable reply: no ACTION: line", (
        "REPAIR-off: repair_turns 0 records the unreadable reply as an invalid step and calls again next step")


def test_the_project_config_names_the_reply_form_and_an_unknown_one_fails(tmp_path):
    init_workspace(tmp_path)
    path = tmp_path / ".locarness" / "config.toml"
    text = path.read_text()
    assert "# reply_form" in text and "# repair_turns" in text, "lc init writes both keys commented out"
    path.write_text(text.replace("[model]\n", '[model]\nreply_form = "template"\nrepair_turns = 1\n', 1))
    run = load_config(tmp_path).run_config()
    assert (run.reply_form, run.repair_turns) == ("template", 1), "CONFIG-reply: [model] reply_form and repair_turns reach the run"
    path.write_text(text.replace("[model]\n", '[model]\nreply_form = "xml"\n', 1))
    with pytest.raises(ValueError, match="unknown reply_form"):
        load_config(tmp_path)


def test_the_bench_names_the_reply_form_through_cfg_and_an_unknown_one_fails_before_the_run(env):
    store, item, ws = env
    assert parse_overrides(["reply_form=template", "repair_turns=1"]) == {"reply_form": "template", "repair_turns": 1}
    with pytest.raises(ValueError, match="unknown reply_form"):
        run_item(store, ScriptedModel([]), item, ws, RunConfig(**{**CFG.__dict__, "reply_form": "xml"}))
    assert store.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0, "REPLY-unknown-run: no run starts with an unknown form"


def test_a_template_runs_step_reads_back_through_every_consumer(env):
    store, item, ws = env
    cfg = RunConfig(**{**CFG.__dict__, "reply_form": "template"})
    out = run_item(store, ScriptedModel([_reply(TO_PLAN)]), item, ws, cfg)
    row = store.run_steps(out.run_id)[0]
    want = {"note": "The task conflicts with a decision.", "call": {"action": "to_plan", "args": {"reason": "conflict"}}}
    assert stored_step(row) == want, "CALL-stored: a valid step's read call is stored beside its raw reply"
    assert steplog.call_of(row) == (want["note"], {"reason": "conflict"}), "CALL-web: the web step log reads the stored call"
    assert step_call(row) == (want["note"], want["call"]) and _call(row) == want["call"], "CALL-bench: the bench reads it"
    resumed = Run(store, ScriptedModel([]), item, ws, cfg, None, resume_run_id=out.run_id)
    assert (resumed.steps[0].action, resumed.steps[0].args) == ("to_plan", {"reason": "conflict"}), (
        "CALL-resume: a resumed template run rebuilds its history from the stored call")


def test_a_step_recorded_before_the_column_still_reads_from_its_output():
    output = json.dumps({"note": "n", "call": {"action": "run_tests", "args": {}}})
    assert stored_step({"output": output, "call": ""}) == json.loads(output), "CALL-fallback: an empty call reads the raw JSON"
    assert stored_step({"output": output}) == json.loads(output), "CALL-fallback: a row without the column reads the raw JSON"
    assert stored_step({"output": "NOTE: n\nACTION: done", "call": ""}) is None, "neither holds an object: None"


def test_the_user_message_closes_with_the_forms_own_line(env):
    store, item, ws = env
    json_run = ScriptedModel([{"note": "n", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    run_item(store, json_run, item, ws, CFG)
    assert json_run.seen[0][1]["content"].endswith("Return the next action as one JSON object."), "the JSON form's line, unchanged"
    store2 = Store(ws.parent / "p2.db")
    store2.add_domain("expr", "Expressions", kind="code")
    item2 = store2.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=3)
    store2.set_status(item2, "approved")
    tpl = ScriptedModel([_reply(TO_PLAN)])
    run_item(store2, tpl, item2, ws, RunConfig(**{**CFG.__dict__, "reply_form": "template"}))
    user = tpl.seen[0][1]["content"]
    assert user.endswith("Return the next step in the form above.") and "JSON" not in user[-200:], (
        "CLOSING-form: a template run's user message never asks for JSON (R-668)")
