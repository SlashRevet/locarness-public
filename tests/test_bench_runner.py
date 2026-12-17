"""The product-loop benchmark runner (D-052): items through locarness/run.py, output in the spike's layout."""
import json
import shutil
import subprocess

import pytest

from bench.kit import Project
from bench.runner import BenchOptions, run_bench_item, write_summary
from locarness.fake import ScriptedModel
from spikes.p0 import trace

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
E01_RULE_TEST = "import unittest\nfrom sheet.tokens import tokenize\n\n\nclass T(unittest.TestCase):\n    def test_n(self):\n        self.assertEqual(tokenize('1')[0].kind, 'NUMBER')\n"


def step(action, **args):
    return {"note": "", "call": {"action": action, "args": args}}


def solve(project, tmp_path):
    ref = tmp_path / "ref"
    project.build_stage(1, ref)
    return [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]


@pytest.mark.needs_hidden_tests
@docker
def test_an_item_runs_through_the_product_loop_and_is_scored(tmp_path, monkeypatch):
    project = Project()
    model = ScriptedModel(solve(project, tmp_path) + [step("run_tests"), step("done", summary="tokenizer")])
    model.label = "pl-test"
    out = tmp_path / "pl-test"
    out.mkdir()
    e = run_bench_item(project, project.by_id["E01"], model, BenchOptions(), out)
    write_summary(out, {"loop": "product"}, {"E01": e})

    assert e["end_reason"] == "accepted" and e["loop"] == "product" and e["hidden_passed"] == e["hidden_total"] > 0
    assert e["steps"] == 5 and e["invalid_steps"] == 0 and e["regressions"] == []
    first = model.seen[0][1]["content"]
    assert "# Project conventions" in first and "tests/test_e01_tokens.py" in first  # spec and the acceptance test shown
    monkeypatch.setattr(trace, "RUNS", tmp_path)  # READ-1 reads the exported steps unchanged
    steps = trace.load_steps(out, "E01")
    assert [s["action"] for s in steps] == ["write_file"] * 3 + ["run_tests", "done"] and steps[0]["args"]["path"]
    assert json.loads((out / "summary.json").read_text())["items"]["E01"]["end_reason"] == "accepted"


@docker
def test_a_blocked_attempt_is_restarted_and_the_last_attempt_is_scored(tmp_path):
    """D-105: attempt 1 stalls on four identical reads (LOOP-5 blocks it), attempt 2 solves E01; the item is scored on the
    second attempt, the first keeps its steps aside, and studies do not see it unless asked."""
    from bench.records import item_runs
    project = Project()
    stall = [step("read_file", path="sheet/__init__.py")] * 4
    model = ScriptedModel(stall + solve(project, tmp_path) + [step("run_tests"), step("done", summary="tokenizer")])
    out = tmp_path / "pl-restart"
    out.mkdir()
    e = run_bench_item(project, project.by_id["E01"], model, BenchOptions(restarts=1), out)
    assert (e["attempts"], e["first_end"], e["end_reason"]) == (2, "blocked", "accepted") and e["hidden_passed"] == e["hidden_total"], (
        "D-105: the blocked attempt is restarted and the item is scored on the last attempt")
    assert (out / "E01-a1.jsonl").exists() and (out / "E01-a1-work" / "store.db").exists() and e["steps"] == 5
    write_summary(out, {"loop": "product"}, {"E01": e})
    assert [r.item for r in item_runs([out])] == ["E01"] and {r.item for r in item_runs([out], attempts=True)} == {"E01", "E01-a1"}, (
        "D-105: an earlier attempt is left out of studies unless asked for")


@docker
def test_hooks_reach_the_plan_item_and_the_phase_is_exported(tmp_path):
    project = Project()
    script = [step("write_file", path="tests_model/test_rules.py", content=E01_RULE_TEST), step("tests_ready")]
    model = ScriptedModel(script + solve(project, tmp_path) + [step("done", summary="x")])
    e = run_bench_item(project, project.by_id["E01"], model, BenchOptions(hooks=["test_first"]), tmp_path)
    assert e["end_reason"] == "accepted" and e["t1_ready_step"] == 2 and e["hooks"]["test_first"]["tests"] == 1
    phases = [json.loads(line).get("phase") for line in (tmp_path / "E01.jsonl").read_text().splitlines()]
    assert phases[:2] == ["tests", "implement"] and set(phases[2:]) == {"implement"}


@docker
def test_a_refused_run_is_recorded_not_raised(tmp_path, monkeypatch):
    project = Project()
    solved = lambda item, dest: project.build_stage(item.n, dest) or _with_tests(project, item, dest)  # noqa: E731
    monkeypatch.setattr(project, "make_workspace", solved)  # acceptance passes before any work: ACCEPT-0 refuses
    e = run_bench_item(project, project.by_id["E01"], ScriptedModel([]), BenchOptions(), tmp_path)
    assert e["end_reason"] == "refused" and "ACCEPT-0" in e["refused"] and e["steps"] == 0


def _with_tests(project, item, dest):
    tests = dest / "tests"
    tests.mkdir()
    (tests / "__init__.py").write_text("")
    shutil.copy(project.root / "tests_visible" / item.visible, tests / item.visible)


def test_server_problem_is_loud_when_no_server_or_model_answers():
    from bench.runner import server_problem
    assert server_problem("http://127.0.0.1:9", "p0").startswith("no model server at http://127.0.0.1:9"), "PRIN-12: a run must refuse loudly without a server"


def test_budget_per_goal_scales_the_items_budget_with_its_proofs(tmp_path):
    from bench.kit import Project
    from bench.runner import BenchOptions, run_bench_item
    from locarness.fake import ScriptedModel
    from locarness.store import Store
    project = Project()
    model = ScriptedModel([{"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    run_bench_item(project, project.by_id["E06"], model, BenchOptions(hooks=["prove"], budget_per_goal=2), tmp_path)
    store = Store(tmp_path / "E06-work" / "store.db")
    assert store.item("P-001")["budget_steps"] == 20 + 2 * 7, "BUDGET-1: E06 has 7 goals, so 20 + 2 per goal"


@docker
def test_the_bench_names_every_earlier_test_file_in_the_prompt(tmp_path):
    """INV-1 (D-084): E08's workspace has eight test files; the prompt showed one. Now the other seven are named."""
    project = Project()
    model = ScriptedModel([{"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    run_bench_item(project, project.by_id["E08"], model, BenchOptions(), tmp_path)
    prompt = model.seen[0][1]["content"]
    names = ", ".join(f"tests/{it.visible}" for it in project.items if it.n < 8)
    assert f"Files in tests/ (read_file shows one): {names}, tests/test_e08_cycles.py (shown above)" in prompt, (
        "D-084: the model must see which test files exist"
    )


def test_the_cli_takes_the_adopted_defaults_from_bench_options():
    """D-088: a store-true flag once overrode the adopted regression-proofs default; a screening ran without them."""
    from bench.run import build_parser
    base = ["--model", "p0", "--label", "pl-x"]
    assert build_parser().parse_args(base).regression_proofs is True, "the adopted default, not argparse's False"
    assert build_parser().parse_args(base + ["--no-regression-proofs"]).regression_proofs is False
    assert build_parser().parse_args(base + ["--regression-proofs"]).regression_proofs is True
    assert build_parser().parse_args(base).restarts == 1, "D-105: one restart by default since R-260"
    assert build_parser().parse_args(base + ["--restarts", "0"]).restarts == 0, "0 = the plain arm"
    assert build_parser().parse_args(base).escalation == "think_second", "D-117: think_second by default since R-370"
    from bench.run import build_model
    assert build_model(build_parser().parse_args(base)).effort is None and build_model(build_parser().parse_args(base)).thinking is False
    on = build_model(build_parser().parse_args(base + ["--thinking", "--effort", "medium"]))
    assert on.thinking is True and on.effort == "medium", "D-109: --effort reaches the model"
    assert build_model(build_parser().parse_args(base + ["--effort", "medium"])).effort is None, "effort without thinking is nothing"


@docker
def test_a_budget_ending_restarts_with_thinking_under_think_second(tmp_path):
    """D-117: attempt 1 spends its budget on reads, attempt 2 runs under THINK and solves E01; the item is scored on it."""
    project = Project()
    reads = [step("read_file", path=f"sheet/missing_{n}.py") for n in range(5)]  # five distinct steps: no stall, the budget ends it
    model = ScriptedModel(reads + solve(project, tmp_path) + [step("run_tests"), step("done", summary="tokenizer")])
    out = tmp_path / "pl-think-second"
    out.mkdir()
    e = run_bench_item(project, project.by_id["E01"], model, BenchOptions(budget=5, restarts=1, escalation="think_second"), out)
    assert (e["attempts"], e["first_end"], e["end_reason"]) == (2, "budget", "accepted") and getattr(model, "profiles", []) == ["think"], (
        "D-117: a budget ending runs once more, with thinking, and the last attempt is scored")
