"""The service layer and its frontends (P2 step 5): the G2 loop, one run at a time, MCP over stdio, CLI."""
import asyncio
import shutil
import subprocess
import sys
import threading

import pytest

from bench.kit import TEST_CMD, Project
from locarness import gitops
from locarness.cli import main as lc
from locarness.config import init_workspace, load_config
from locarness.fake import ScriptedModel
from locarness.run import Run, RunRefused
from locarness.service import Harness

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def git(ws, *args):
    return subprocess.run(["git", "-C", str(ws), *args], capture_output=True, text=True, check=True).stdout


def make_repo(tmp_path):
    """The E01 workspace as a git repo with a Locarness config writing only to sheet/."""
    ws = tmp_path / "repo"
    Project().make_workspace(Project().by_id["E01"], ws)
    git(ws, "init", "-q", "-b", "main")
    git(ws, "config", "user.name", "Test")
    git(ws, "config", "user.email", "test@example.invalid")
    git(ws, "add", "-A")
    git(ws, "commit", "-q", "-m", "start")
    cfg = init_workspace(ws)
    text = cfg.read_text().replace('write_roots = ["."]', 'write_roots = ["sheet"]')
    cfg.write_text(text.replace("accept_must_fail = true", "accept_must_fail = false"))  # ACCEPT-0 has its own tests
    return ws


class Models:
    """A model factory that hands out scripted models and keeps them for assertions."""

    def __init__(self, *scripts):
        self.scripts = list(scripts)
        self.made: list[ScriptedModel] = []

    def __call__(self):
        m = ScriptedModel(self.scripts.pop(0))
        self.made.append(m)
        return m


def test_g2_loop_delegate_review_correct(tmp_path):
    ws = make_repo(tmp_path)
    models = Models(
        [step("write_file", path="sheet/tokens.py", content="wrong = 1\n"), step("to_plan", reason="unsure about kinds")],
        [step("to_plan", reason="second try")],
    )
    h = Harness(ws, model_factory=models)
    h.add_domain("expr", "Expressions")
    d = h.add_decision("Numbers are Decimal", "never float", ["expr"], touches=["sheet/calc.py"])
    item = h.add_item("Tokenizer", Project().by_id["E01"].request, "expr", TEST_CMD)
    h.approve_item(item, via="MCP")
    assert "approved via MCP" in [e for e in h.record(item)["history"] if "approved" in e][0]

    run = h.start_run(item)
    h.wait(10)
    st = h.run_status(run)
    assert st["state"] == "ended" and st["end_reason"] == "to_plan" and st["branch"] == f"locarness/{item}-try-1"
    assert "unsure about kinds" in st["summary"] and [s["action"] for s in st["steps"]] == ["write_file", "to_plan"]
    assert "+wrong = 1" in h.get_diff(run)
    assert gitops.is_clean(ws)

    s = h.add_correction(item, "Token kinds are NUMBER, OP, LPAREN, RPAREN; read the spec again.")
    h.approve_item(item, via="MCP")
    h.start_run(item)
    h.wait(10)
    second_prompt = models.made[1].seen[0][1]["content"]
    assert f"{s} (steer, expr)" in second_prompt and "Token kinds are NUMBER" in second_prompt
    assert f"{d} (decision, expr): Numbers are Decimal" in second_prompt
    assert [i["runs"] for i in h.list_items()] == [[1, 2]]


@docker
def test_g2_accepted_run_has_a_reviewable_commit(tmp_path):
    ws = make_repo(tmp_path)
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    script = [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]
    h = Harness(ws, model_factory=Models([*script, step("done", summary="tokenizer")]))
    h.add_domain("expr", "Expressions")
    item = h.add_item("Tokenizer", "build it", "expr", TEST_CMD)
    h.approve_item(item, via="MCP")
    run = h.start_run(item)
    h.wait(30)
    st = h.run_status(run)
    assert st["end_reason"] == "accepted" and st["commit"]
    diff = h.get_diff(run)
    assert f"{item}: Tokenizer" in diff and "sheet/tokens.py" in diff


def test_one_run_at_a_time(tmp_path):
    ws = make_repo(tmp_path)
    release = threading.Event()

    def slow(messages):
        release.wait(10)
        return step("to_plan", reason="done waiting")

    h = Harness(ws, model_factory=Models([slow], [step("to_plan", reason="x")]))
    h.add_domain("expr", "Expressions")
    a = h.add_item("A", "g", "expr", "true")
    b = h.add_item("B", "g", "expr", "true")
    h.approve_item(a, via="test")
    h.approve_item(b, via="test")
    run = h.start_run(a)
    assert h.run_status(run)["state"] == "running"
    with pytest.raises(RunRefused, match="one run at a time"):
        h.start_run(b)
    release.set()
    h.wait(10)
    assert h.run_status(run)["state"] == "ended"


def test_no_loaded_model_refuses_to_run(tmp_path):
    ws = make_repo(tmp_path)
    cfg = load_config(ws)
    cfg.base_url = "http://127.0.0.1:9/v1"  # nothing listens here
    h = Harness(ws, cfg=cfg)
    h.add_domain("expr", "Expressions")
    item = h.add_item("A", "g", "expr", "true")
    h.approve_item(item, via="test")
    with pytest.raises(RunRefused, match="lc model up"):
        h.start_run(item)
    assert h.store.runs_of(item) == []


def test_interrupted_run_shows_up_and_resumes(tmp_path):
    ws = make_repo(tmp_path)
    h = Harness(ws, model_factory=Models([step("to_plan", reason="resumed")]))
    h.add_domain("expr", "Expressions")
    item = h.add_item("A", "g", "expr", "true")
    h.approve_item(item, via="test")
    r = Run(h.store, ScriptedModel([step("read_file", path="sheet/__init__.py")]), item, ws, h.cfg.run_config(), None)
    r.step(1)  # the harness dies here
    assert h.run_status(r.run_id)["state"].startswith("interrupted")
    h.start_run(item, resume=r.run_id)
    h.wait(10)
    st = h.run_status(r.run_id)
    assert st["state"] == "ended" and len(st["steps"]) == 2


def test_mcp_server_over_stdio(tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    ws = make_repo(tmp_path)

    async def session():
        params = StdioServerParameters(command=sys.executable, args=["-m", "locarness.mcp_server", "--workspace", str(ws)])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as s:
                await s.initialize()
                tools = {t.name for t in (await s.list_tools()).tools}
                await s.call_tool("add_domain", {"tag": "expr", "title": "Expressions"})
                created = await s.call_tool("add_item", {"title": "T", "goal": "g", "primary_domain": "expr", "accept_cmd": "true"})
                listed = await s.call_tool("list_items", {})
                return tools, created, listed

    tools, created, listed = asyncio.run(session())
    assert {"start_run", "run_status", "get_diff", "add_correction", "add_item"} <= tools
    assert "P-001" in str(created.content) and "proposed" in str(listed.content)


def test_cli_commands(tmp_path, monkeypatch, capsys):
    ws = make_repo(tmp_path)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(ws))
    monkeypatch.delenv("LOCARNESS_DB", raising=False)
    assert lc(["init"]) == 0
    assert lc(["domain", "add", "expr", "Expressions", "--code"]) == 0
    assert lc(["item", "add", "T", "--goal", "g", "--primary", "expr", "--accept", "true"]) == 0
    assert lc(["approve", "P-001"]) == 0
    assert lc(["record", "add", "D", "Rule", "--domain", "expr"]) == 0
    assert lc(["link", "D-001", "file:sheet/x.py", "touches"]) == 0
    capsys.readouterr()
    assert lc(["runs"]) == 0 and capsys.readouterr().out == ""
    cfg = ws / ".locarness" / "config.toml"
    cfg.write_text(cfg.read_text().replace("http://127.0.0.1:1234/v1", "http://127.0.0.1:9/v1"))
    assert lc(["model", "status"]) == 0 and "not loaded" in capsys.readouterr().out
    assert lc(["run", "P-001"]) == 2  # refused cleanly: no model loaded
    assert "lc model up" in capsys.readouterr().err


def _solve_e01(tmp_path):
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    return [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]


STALL = [step("write_file", path="sheet/tokens.py", content="wrong = 1\n")] + [step("read_file", path="sheet/__init__.py")] * 4


@docker
def test_a_blocked_lc_run_runs_again_on_the_start_state(tmp_path):
    """D-117 (R-359 Q1, R-370): on the product path a blocked attempt runs once more (think_second, the default since
    R-370), the lost edits on its try branch and the second attempt on the clean start state; one line per attempt."""
    ws = make_repo(tmp_path)
    assert load_config(ws).escalation == "think_second", "D-117: a new project restarts with thinking by default (R-370)"
    h = Harness(ws, model_factory=Models([*STALL, *_solve_e01(tmp_path), step("done", summary="tokenizer")]))
    h.add_domain("expr", "Expressions")
    item = h.add_item("Tokenizer", "build it", "expr", TEST_CMD)
    h.approve_item(item, via="test")
    ends = []
    last = h.run_foreground(item, on_attempt=ends.append)
    assert [o.end_reason for o in ends] == ["blocked", "accepted"] and last is ends[-1] and ends[0].branch and last.commit_sha, (
        "D-117: lc run restarts a blocked attempt on the start state")
    assert git(ws, "show", f"{ends[0].branch}:sheet/tokens.py") == "wrong = 1\n" and "wrong = 1" not in (ws / "sheet/tokens.py").read_text()
    assert h.run_status(ends[0].run_id)["next_run"] == last.run_id


@docker
def test_think_second_in_the_config_restarts_in_the_background_with_thinking(tmp_path):
    ws = make_repo(tmp_path)
    cfg = ws / ".locarness" / "config.toml"
    text = cfg.read_text()
    cfg.write_text(text.replace('escalation = "think_second"', 'escalation = "same"'))
    assert load_config(ws).escalation == "same", "D-117: the project's [run] escalation is read, not only its default"
    cfg.write_text(text)
    models = Models([*STALL, *_solve_e01(tmp_path), step("done", summary="tokenizer")])
    h = Harness(ws, model_factory=models)
    h.add_domain("expr", "Expressions")
    item = h.add_item("Tokenizer", "build it", "expr", TEST_CMD)
    h.approve_item(item, via="test")
    first = h.start_run(item)
    h.wait(60)
    nxt = h.run_status(first)["next_run"]
    assert nxt and h.run_status(nxt)["end_reason"] == "accepted" and models.made[0].profiles == ["think"], (
        "D-117: the configured escalation reaches start_run, the second attempt with thinking")


def test_no_restart_outside_git(tmp_path):
    ws = tmp_path / "plain"
    Project().make_workspace(Project().by_id["E01"], ws)
    cfg = init_workspace(ws)
    cfg.write_text(cfg.read_text().replace('write_roots = ["."]', 'write_roots = ["sheet"]').replace("accept_must_fail = true", "accept_must_fail = false"))
    h = Harness(ws, model_factory=Models([step("read_file", path="sheet/__init__.py")] * 4))
    h.add_domain("expr", "Expressions")
    item = h.add_item("Tokenizer", "build it", "expr", "false")  # red: a stall must end it blocked
    h.approve_item(item, via="test")
    ends = []
    h.run_foreground(item, on_attempt=ends.append)
    assert [o.end_reason for o in ends] == ["blocked"], "D-117: without git nothing restores the start state, so no restart"


def _recording_model(actions, bodies, thinking=False):
    """D-118: the real client against a recorded server: every request body kept, the scripted actions answered in order."""
    import json as _json

    import httpx

    from locarness.llm import OpenAICompatModel

    def handler(request):
        bodies.append(_json.loads(request.content))
        action = actions[min(len(bodies), len(actions)) - 1]
        return httpx.Response(200, json={"choices": [{"message": {"content": _json.dumps(action)}, "finish_reason": "stop"}],
                                         "usage": {"prompt_tokens": 10, "completion_tokens": 10}})
    return OpenAICompatModel("m", "http://test/v1", thinking=thinking, http=httpx.Client(transport=httpx.MockTransport(handler)))


def _capped_repo(tmp_path, model_lines, thinking=False):
    ws = make_repo(tmp_path)
    cfg = ws / ".locarness" / "config.toml"
    text = cfg.read_text().replace('profile = "fast-16k"', 'profile = "wide-32k"')  # room for a 16k cap
    text = text.replace("thinking = false", f"thinking = {str(thinking).lower()}")
    cfg.write_text(text.replace('effort = ""', 'effort = ""\n' + "\n".join(model_lines)))
    return ws


def test_a_project_run_sends_the_owners_cap_per_profile(tmp_path):
    for lines, thinking, cap in (([], True, 16384), (["max_output = 6000"], False, 6000), (["think_max_output = 9000"], True, 9000)):
        bodies = []
        ws = _capped_repo(tmp_path / str(cap), lines, thinking)
        h = Harness(ws, model_factory=lambda: _recording_model([step("to_plan", reason="x")], bodies, thinking))
        h.add_domain("expr", "Expressions")
        item = h.add_item("T", "g", "expr", "false")
        h.approve_item(item, via="test")
        h.run_foreground(item)
        assert bodies and bodies[0]["max_tokens"] == cap, "D-118: the request carries the owner's cap of the run's profile"


@docker
def test_the_thinking_attempt_sends_the_think_cap(tmp_path):
    bodies = []
    ws = _capped_repo(tmp_path, ["max_output = 5000", "think_max_output = 7000"])
    cfg = ws / ".locarness" / "config.toml"
    stall = [step("read_file", path="sheet/__init__.py")] * 4  # think_second is the default (R-370)
    h = Harness(ws, model_factory=lambda: _recording_model([*stall, step("to_plan", reason="x")], bodies))
    h.add_domain("expr", "Expressions")
    item = h.add_item("T", "g", "expr", "false")
    h.approve_item(item, via="test")
    ends = []
    h.run_foreground(item, on_attempt=ends.append)
    later = bodies[len(stall):]
    assert [o.end_reason for o in ends] == ["blocked", "to_plan"] and bodies[0]["max_tokens"] == 5000 and later[0]["max_tokens"] == 7000 \
        and later[0]["chat_template_kwargs"]["enable_thinking"] is True, "D-118: attempt 1 sends the arm's cap, the thinking attempt the think cap"


def test_add_item_with_goals_sets_the_budget_and_reaches_the_store(tmp_path):
    """D-124 through the service (and so MCP's add_item): the budget follows the item's own goals file."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "goals_L9a.rs").write_text("/// one\n#[test]\nfn g1() {}\n/// two\n#[test]\nfn g2() {}\n")
    h = Harness(tmp_path)
    h.add_domain("issues", "Issues")
    item = h.add_item("L9a", "g", "issues", "cargo test", budget=20, hooks=["prove"], goals="tests/goals_L9a.rs")
    row = h.store.item(item)
    assert row["budget_steps"] == 24 and row["goals"] == "tests/goals_L9a.rs", "SERVICE-budget: the service sets the budget from the goals"

