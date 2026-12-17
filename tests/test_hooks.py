"""Moment hooks in the product loop (D-047 b): GATE-1 and the opt-in TEST-1 hook (D-049)."""
import json
import shutil
import subprocess

import pytest

from bench.kit import TEST_CMD, Project
from locarness.fake import ScriptedModel
from locarness.run import Run, RunConfig, resume_run, run_item
from locarness.fileview import READ_PART
from locarness.run_prompt import SYSTEM, system_text
from locarness.run_types import ACTIONS
from locarness.store import Store, StoreError

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)
E01_RULE_TEST = '''import unittest
from sheet.tokens import tokenize


class TestRules(unittest.TestCase):
    def test_number_token(self):
        self.assertEqual(tokenize("12")[0].kind, "NUMBER")
'''


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def make(tmp_path, hooks=None):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=20, hooks=hooks)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    return store, item, ws


def reference_writes(tmp_path):
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    return [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]


def results(store, run_id):
    return [row["result"] for row in store.run_steps(run_id)]


def test_no_hooks_means_the_plain_prompt_and_schema(tmp_path):
    store, item, ws = make(tmp_path)
    run = Run(store, ScriptedModel([]), item, ws, CFG, None)
    assert run.prompt.system == system_text(ACTIONS + [READ_PART]) and run.actions == ACTIONS + [READ_PART] and json.loads(store.item(item)["hooks"]) == []  # D-076: the whole view adds read_part

    (tmp_path / "t1").mkdir()
    store2, item2, ws2 = make(tmp_path / "t1", hooks=["test_first"])
    run2 = Run(store2, ScriptedModel([]), item2, ws2, CFG, None)
    names = [a.name for a in run2.actions]
    assert "Tests first (TEST-1)" in run2.prompt.system and names[-2:] == ["tests_ready", "read_part"]  # hook actions, then the view's
    assert run2.write_roots == ["sheet", "tests_model"]


@docker
def test_test_first_phases_are_enforced_in_the_product_loop(tmp_path):
    store, item, ws = make(tmp_path, hooks=["test_first"])
    script = [
        step("write_file", path="sheet/errors.py", content="x = 1\n"),  # refused: tests first
        step("tests_ready"),  # refused: no test files
        step("write_file", path="tests_model/test_bad.py", content="def broken(:\n"),
        step("tests_ready"),  # refused: does not compile
        step("write_file", path="tests_model/test_bad.py", content="import unittest\nclass T(unittest.TestCase):\n    def test_x(self):\n        pass\n"),
        step("tests_ready"),  # refused: already passes on the start state
        step("write_file", path="tests_model/test_bad.py", content=E01_RULE_TEST),
        step("done", summary="too early"),  # refused: still in phase tests
        step("tests_ready"),  # accepted: fails on the start state
        step("write_file", path="tests_model/test_more.py", content="x"),  # refused: frozen
    ] + reference_writes(tmp_path) + [step("done", summary="x")]
    model = ScriptedModel(script)
    out = run_item(store, model, item, ws, CFG)

    res = results(store, out.run_id)
    # first: the loop guard hashes tests_model/ too, so writing a test file is no false "going in circles"
    # (the spike's bug; here two false notices would also trip LOOP-4 and block the run)
    test_writes = [r for r, s in zip(res, script) if s["call"]["args"].get("path", "").startswith("tests_model/")]
    assert not any("LOOP: the files" in r for r in test_writes) and len(test_writes) == 4, "a test-file write got a false circle notice"
    assert res[0].startswith("TEST-1: tests first"), "TEST-1: a code edit before tests_ready must be refused"
    assert "no test files" in res[1] and res[2].startswith("not applied: tests_model/test_bad.py would not parse") and "no test files" in res[3], (
        "D-098: a test file that would not parse is refused before it lands, so tests_ready still finds none")
    assert "already PASS" in res[5], "TEST-1: tests that pass on the start state must be refused"
    assert "call tests_ready before done" in res[7]
    assert res[8].startswith("TEST-1: accepted") and "frozen" in res[9]
    assert out.end_reason == "accepted"
    assert out.report["hooks"]["test_first"] == {"phase": "implement", "ready_step": 9, "tests": 1, "ready_refused": 3, "edits_refused": 2}
    assert "Phase: TESTS FIRST" in model.seen[0][1]["content"] and "Phase: IMPLEMENT" in model.seen[-1][1]["content"]
    assert "tests_model/test_bad.py" in model.seen[-1][1]["content"]  # the model's tests are shown with the files


@docker
def test_done_needs_the_models_own_tests_and_resume_keeps_the_phase(tmp_path):
    store, item, ws = make(tmp_path, hooks=["test_first"])
    strict = E01_RULE_TEST + "\n    def test_impossible(self):\n        self.assertEqual(tokenize('1')[0].text, 'nope')\n"
    first = Run(store, ScriptedModel([step("write_file", path="tests_model/test_rules.py", content=strict), step("tests_ready")]), item, ws, CFG, None)
    first.step(1)
    first.step(2)  # the harness dies here, after tests_ready was accepted
    [row] = store.unfinished_runs()

    model = ScriptedModel(reference_writes(tmp_path) + [step("done", summary="x"), step("to_plan", reason="my own test is wrong")])
    out = resume_run(store, model, row["id"], ws, CFG)

    assert "Phase: IMPLEMENT" in model.seen[0][1]["content"]  # the phase survived the restart
    assert out.end_reason == "to_plan", "TEST-1: done must not be accepted while the model's own tests fail"
    done_result = results(store, out.run_id)[-2]
    assert done_result.startswith("acceptance tests FAIL") and "model tests `python3 -m unittest discover -s tests_model`: exit 1" in done_result
    assert out.end_reason == "to_plan" and out.last_test == "model tests failed"


def test_unknown_hooks_are_refused_by_the_service(tmp_path):
    from locarness.config import init_workspace
    from locarness.service import Harness

    ws = tmp_path / "repo"
    ws.mkdir()
    init_workspace(ws)
    h = Harness(ws, model_factory=lambda: ScriptedModel([]))
    h.store.add_domain("expr", "Expressions", kind="code")
    with pytest.raises(StoreError, match="unknown hook"):
        h.add_item("x", "y", "expr", "true", hooks=["nope"])
    rid = h.add_item("x", "y", "expr", "true", hooks=["test_first"])
    assert json.loads(h.store.item(rid)["hooks"]) == ["test_first"]


# -- LOOP-STAGES (D-055 b, D-061): the routine before the steps and the routine after the acceptance -----
from locarness.hooks import Hook, register

SEEN: dict = {}


@register("probe_stages")
class ProbeStages(Hook):
    """A test hook: a notice before step 1; the first accepted `done` is vetoed, the second passes."""
    name = "probe_stages"

    def __init__(self, ctx, cfg):
        self.vetoed = False

    def before_steps(self) -> str:
        return "PROBE: caller map goes here."

    def after_accept(self, files):
        SEEN["files"] = files
        if not self.vetoed:
            self.vetoed = True
            return "PROBE: contract check failed"
        return None


def test_before_steps_is_a_notice_in_the_first_prompt_only_and_not_on_resume(tmp_path):
    store, item, ws = make(tmp_path, hooks=["probe_stages"])
    model = ScriptedModel([step("read_file", path="sheet/__init__.py"), step("read_file", path="sheet/__init__.py")])
    run = Run(store, model, item, ws, CFG, None)
    run.step(1)
    run.step(2)  # the harness dies here
    assert "- PROBE: caller map goes here." in model.seen[0][1]["content"]
    assert "PROBE" not in model.seen[1][1]["content"], "before_steps must fire once, before step 1"
    [row] = store.unfinished_runs()
    resumed = ScriptedModel([step("to_plan", reason="x")])
    resume_run(store, resumed, row["id"], ws, CFG)
    assert "PROBE" not in resumed.seen[0][1]["content"], "before_steps must not fire on resume (Q3 a)"


@docker
def test_after_accept_can_veto_an_accepted_done(tmp_path):
    store, item, ws = make(tmp_path, hooks=["probe_stages"])
    script = reference_writes(tmp_path) + [step("run_tests"), step("done", summary="first"), step("done", summary="second")]
    out = run_item(store, ScriptedModel(script), item, ws, CFG)
    res = results(store, out.run_id)
    assert res[-2] == "acceptance tests pass, but: PROBE: contract check failed\nKeep working."
    assert res[-1] == "acceptance tests pass" and out.end_reason == "accepted"
    assert "sheet/tokens.py" in SEEN["files"] and out.report["model_said"] == "second"
