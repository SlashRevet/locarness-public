"""D-215 part 3: a model profile is one named entry (`backend.PROFILES`) that the load, the preflight (D-213) and the step call all read.

For gpt-oss-20b: 32,768 tokens, one slot, a step cap of 8,192, reasoning "low", the model card's sampling (runs/r803). The fake seams
are the same as elsewhere: httpx's mock transport for the request, `lmstudio.run_lms` for the load check.
"""
import json
import sys
from argparse import Namespace
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from bench import run as bench_run
from bench.kit import TEST_CMD, Project
from bench.runner import BenchOptions, run_config
from locarness.backend import PROFILES, LMStudioBackend, StepSettings, step_settings
from locarness.config import DEFAULT_MAX_OUTPUT, Config, init_workspace, load_config
from locarness.llm import OpenAICompatModel, Sampling
from locarness.preflight import Expected, LoadLog, expected_for, verdict
from locarness.run import run_item
from locarness.store import Store

GPT = "gpt-oss-20b"
CARD = {"temperature": 1.0, "top_p": 1.0}  # the probes' card-sampling: exactly these two fields were sent (runs/r803/feasibility2.py)
STEP = json.dumps({"note": "x", "call": {"action": "to_plan", "args": {"reason": "x"}}})


def recording_http(bodies):
    def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": STEP}, "finish_reason": "stop"}], "usage": {}})
    return httpx.Client(transport=httpx.MockTransport(handler))


def project(tmp_path, model=(), run=()):
    """A workspace whose config has these `[model]` and `[run]` lines added; a key the default config already sets is replaced."""
    init_workspace(tmp_path)
    path = tmp_path / ".locarness" / "config.toml"
    lines = path.read_text().splitlines()
    for line in (*model, *run):
        key = line.split("=")[0].strip()
        lines = [l for l in lines if l.split("=")[0].strip() != key]
    text = "\n".join(lines) + "\n"
    path.write_text(text.replace("[model]\n", "[model]\n" + "".join(f"{l}\n" for l in model), 1).replace("[run]\n", "[run]\n" + "".join(f"{l}\n" for l in run), 1))
    return tmp_path


SAME_RESTART = ['escalation = "same"']


def test_the_profile_table_holds_the_load_and_the_step_settings_of_a_model():
    p = PROFILES[GPT]
    assert (p["context"], p["parallel"]) == (32768, 1) and p["lms"][:4] == ["-c", "32768", "--parallel", "1"], "PROFILE-table: the load's numbers"
    assert step_settings(GPT) == StepSettings(8192, "low", Sampling.only(**CARD)), "PROFILE-table: the step call's numbers, the owner's and the card's"
    assert step_settings("fast-16k") == StepSettings() == step_settings("wide-32k"), "PROFILE-today: the two profiles of D-034 fix nothing for the step"
    assert Sampling.only(**CARD).fields() == CARD, "PROFILE-sampling: only the two card fields are sent, none of the other four"
    assert list(Sampling().fields()) == ["temperature", "top_k", "top_p", "min_p", "repeat_penalty", "presence_penalty"], "D-200: today's sampling sends all six"


def test_the_load_and_the_preflight_read_the_profile():
    cmd = LMStudioBackend("http://x/v1", "gpt-oss-20b", "locarness", GPT).command()
    assert cmd[2:10] == ["gpt-oss-20b", "-c", "32768", "--parallel", "1", "--gpu", "max", "--identifier"] and "--no-speculative-draft-mtp" not in cmd, (
        f"PROFILE-load: `lms load` carries the profile's context and slots, not another model's flags: {cmd}")
    want = expected_for("gpt-oss-20b", "locarness", GPT)
    assert want == Expected("gpt-oss-20b", "locarness", 32768, 1), "PROFILE-preflight: the preflight expects the profile's context and slots"
    from locarness.lmstudio import Instance
    right = Instance("gpt-oss-20b", "locarness", 32768, 1, "openai/gpt-oss-20b")
    wrong = Instance("gpt-oss-20b", "locarness", 16384, 1, "openai/gpt-oss-20b")
    log = LoadLog("models/openai/gpt-oss-20b", 1, 32768)
    assert verdict([right], log, "", want) == [] and any("contextLength" in f for f in verdict([wrong], log, "", want)), (
        "PROFILE-preflight: a 16k load of the 32k profile is a failure")


def test_a_client_with_a_reasoning_level_sends_it_top_level_and_the_card_sampling_alone():
    bodies = []
    m = OpenAICompatModel("locarness", reasoning="low", http=recording_http(bodies))
    m.complete([{"role": "user", "content": "x"}], {"type": "object"}, max_tokens=8192, temperature=0.3, sampling=Sampling.only(**CARD))
    b = bodies[0]
    assert b["reasoning_effort"] == "low" and "chat_template_kwargs" not in b, "REASONING-body: the level is top-level, as the probes sent it, and no Qwen switch"
    assert (b["max_tokens"], b["temperature"], b["top_p"]) == (8192, 1.0, 1.0) and not {"top_k", "min_p", "repeat_penalty", "presence_penalty"} & set(b), (
        f"PROFILE-body: the card's temperature and top_p replace the loop's 0.3 and nothing else is added: {sorted(b)}")
    assert set(b) == {"model", "messages", "max_tokens", "temperature", "top_p", "stream", "reasoning_effort", "response_format"}, "the probe's request, key for key"
    with pytest.raises(ValueError, match="two ways to set one thing"):
        OpenAICompatModel("m", thinking=True, reasoning="low")
    plain = []
    OpenAICompatModel("m", thinking=False, http=recording_http(plain)).complete([{"role": "user", "content": "x"}])
    assert plain[0]["reasoning_effort"] == "none", "a client without a level is as before: Qwen's switch"


def test_a_project_on_the_profile_runs_with_its_context_cap_sampling_and_level(tmp_path):
    ws = project(tmp_path, [f'profile = "{GPT}"', 'key = "gpt-oss-20b"'], SAME_RESTART)
    cfg = load_config(ws)
    rc = cfg.run_config()
    assert (rc.context_tokens, rc.max_output_tokens, rc.sampling) == (32768, 8192, Sampling.only(**CARD)), "PROFILE-config: the run's numbers come from the profile"
    bodies = []
    model = cfg.model()
    model._http = recording_http(bodies)
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("T", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=3)
    store.set_status(item, "approved")
    wsdir = tmp_path / "w"
    Project().make_workspace(Project().by_id["E01"], wsdir)
    run_item(store, model, item, wsdir, replace(rc, write_roots=["sheet"], protected=["tests"], accept_must_fail=False))
    b = bodies[0]
    assert (b["max_tokens"], b["temperature"], b["top_p"], b["reasoning_effort"]) == (8192, 1.0, 1.0, "low") and "chat_template_kwargs" not in b, (
        f"PROFILE-step: the step call sends the profile's cap, sampling and level: {b}")


def test_the_projects_own_keys_override_the_profile_and_the_default_projects_are_as_before(tmp_path):
    ws = project(tmp_path / "a", [f'profile = "{GPT}"', "max_output = 6000"], SAME_RESTART)
    assert load_config(ws).run_config().max_output_tokens == 6000, "PROFILE-override: the project's own [model] max_output wins"
    table = tmp_path / "b"
    ws = project(table, [f'profile = "{GPT}"'], SAME_RESTART)
    path = ws / ".locarness" / "config.toml"
    text = path.read_text().replace("# [model.sampling]", "[model.sampling]").replace("# temperature = 0.3", "temperature = 0.5")
    path.write_text(text)
    assert load_config(ws).run_config().sampling.temperature == 0.5 and load_config(ws).run_config().sampling.top_p == 0.95, (
        "PROFILE-override: a project's [model.sampling] is sent whole, as D-200 made it, and replaces the profile's")
    plain = load_config(init_and(tmp_path / "c"))
    assert (plain.run_config().max_output_tokens, plain.run_config().sampling, plain.reasoning()) == (DEFAULT_MAX_OUTPUT, None, None), (
        "PROFILE-today: the default project (fast-16k) has today's 4096, no sampling and no level")
    assert plain.model().reasoning is None and plain.model().thinking is False, "PROFILE-today: and today's client"
    wide = load_config(project(tmp_path / "d", ['profile = "wide-32k"']))
    assert (wide.run_config().context_tokens, wide.run_config().max_output_tokens, wide.cap(True)) == (32768, 4096, 16384)


def init_and(path):
    init_workspace(path)
    return path


def test_a_level_profile_refuses_the_thinking_switch_and_the_thinking_restart(tmp_path):
    with pytest.raises(ValueError, match="thinking = true"):
        load_config(project(tmp_path / "a", [f'profile = "{GPT}"', "thinking = true"], SAME_RESTART))
    with pytest.raises(ValueError, match="would restart with Qwen's thinking"):
        load_config(project(tmp_path / "b", [f'profile = "{GPT}"']))  # the default escalation, think_second, with the default one restart
    assert load_config(project(tmp_path / "c", [f'profile = "{GPT}"'], SAME_RESTART)).profile == GPT, "CONFIG-reasoning: the plain restart is fine"
    path = project(tmp_path / "d", [f'profile = "{GPT}"'])
    text = (path / ".locarness" / "config.toml").read_text().replace("restarts = 1", "restarts = 0")
    (path / ".locarness" / "config.toml").write_text(text)
    assert load_config(path).restarts == 0, "CONFIG-reasoning: no restart, no thinking escalation"


def args(*extra):
    return bench_run.build_parser().parse_args(["--model", "locarness", "--label", "pl-x", *extra])


def test_the_bench_takes_the_profiles_numbers_and_says_what_it_cannot_do(tmp_path, monkeypatch):
    a = args("--model-profile", GPT, "--no-profiles", "--restarts", "0")
    opts = bench_run.bench_options(a, {})
    assert (opts.context_tokens, opts.max_output_tokens, opts.model_profile) == (32768, 8192, GPT) and opts.run_overrides == {"sampling": Sampling.only(**CARD)}, (
        "PROFILE-bench: the options carry the profile's numbers")
    rc = run_config(Project(), Project().by_id["E08"], None, opts)
    assert (rc.context_tokens, rc.max_output_tokens, rc.sampling) == (32768, 8192, Sampling.only(**CARD)), "PROFILE-bench: and so does the run's config"
    mine = Sampling(top_k=7)
    assert bench_run.bench_options(a, {"sampling": mine}).run_overrides["sampling"] == mine, "an explicit --cfg sampling= wins"
    model = bench_run.build_model(a)
    assert (model.reasoning, model.thinking) == ("low", None), "REASONING-bench: the client has the level and no thinking switch"
    assert bench_run.model_profile_problem(a) is None
    assert "pass --no-profiles and no --thinking" in bench_run.model_profile_problem(args("--model-profile", GPT)), "PROFILE-bench-problem: per-item thinking profiles are Qwen's"
    assert "pass --no-profiles and no --thinking" in bench_run.model_profile_problem(args("--model-profile", GPT, "--no-profiles", "--thinking")), "PROFILE-bench-problem"
    assert "restart with Qwen's thinking" in bench_run.model_profile_problem(args("--model-profile", GPT, "--no-profiles")), "the default restart escalates with thinking"
    assert "two answers" in bench_run.model_profile_problem(args("--model-profile", GPT, "--no-profiles", "--restarts", "0", "--context", "20000"))
    assert bench_run.model_profile_problem(args()) is None and bench_run.bench_options(args(), {}) == BenchOptions(), "PROFILE-today: no profile, today's options"
    monkeypatch.chdir(tmp_path)
    assert bench_run.preflight_args(args())[:2] == ("http://127.0.0.1:1234/v1", "locarness") and len(bench_run.preflight_args(args())) == 2
    assert bench_run.preflight_args(a)[2].profile == GPT, "PROFILE-preflight-bench: the load is checked against the run's profile"


def test_a_replay_and_the_results_table_and_the_help_know_the_profile(monkeypatch):
    replay = pytest.importorskip("spikes.replay_run", reason="the replay is a spike the public export does not carry")
    _cli_args = replay._cli_args
    cli_args = _cli_args({"model": "locarness", "context": 32768, "max_output": 8192, "model_profile": GPT}, "E08", [])
    assert cli_args[cli_args.index("--model-profile") + 1] == GPT, "PROFILE-replay: the recorded profile is the replay's"
    parsed = bench_run.build_parser().parse_args(cli_args)
    assert bench_run.bench_options(parsed, {}).context_tokens == 32768 and bench_run.model_profile_problem(replace_flags(parsed)) is None
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    results_table = pytest.importorskip("results_table", reason="the results table is a tool the public export does not carry")
    assert results_table.PROFILES[GPT] == 32768 and results_table.PROFILES["fast-16k"] == 16384, "PROFILE-results-table: derived from the load profiles, not a copy"


def replace_flags(parsed):
    parsed.profiles, parsed.restarts = False, 0
    return parsed
