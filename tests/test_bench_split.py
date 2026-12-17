"""D-202: an item's slices run through the product loop in one workspace, each held to its write roots and its brief."""
import json
import shutil
import subprocess

import pytest

from bench.kit import Project
from bench.runner import BenchOptions
from bench.slices import Slice, brief_spec, load_slices, run_split
from locarness.fake import ScriptedModel

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="needs docker")


def step(action, **args):
    return {"note": "", "call": {"action": action, "args": args}}


def test_the_e15_split_loads_with_its_roots_goals_and_background():
    parent, slices = load_slices(Project(), "E15")
    assert parent.id == "E15" and [s.id for s in slices] == ["E15a", "E15b"]
    assert slices[0].write_roots == ("sheet/tokens.py",) and "sheet/refs.py" not in slices[1].write_roots, (
        "SPLIT-roots: E15a writes the tokenizer only, E15b never refs.py (R-687 Q2 a)")
    assert slices[0].goals and slices[1].goals and "parse_ref" in slices[1].background


def test_a_brief_carries_the_background_and_the_slices_before():
    spec = brief_spec("# Project conventions", "keep parse_ref", ["- E15a Tokenizer: accepted. done Changed: sheet/tokens.py."])
    assert spec.index("# Project conventions") < spec.index("# This slice\nkeep parse_ref") < spec.index("# The slices before this one\n- E15a"), (
        "SPLIT-brief: conventions, then the slice's background, then the handover")


@pytest.mark.needs_hidden_tests
@docker
def test_the_slices_run_in_one_workspace_and_the_parent_is_scored(tmp_path):
    project = Project()
    ref = tmp_path / "ref"
    project.build_stage(15, ref)
    text = lambda p: (ref / p).read_text()  # noqa: E731
    model = ScriptedModel([
        step("write_file", path="sheet/tokens.py", content=text("sheet/tokens.py")), step("run_tests"), step("done", summary="tokens keep $"),
        step("write_file", path="sheet/refs.py", content="# not E15b's file\n"),
        step("write_file", path="sheet/ast.py", content=text("sheet/ast.py")),
        step("write_file", path="sheet/parser.py", content=text("sheet/parser.py")), step("run_tests"), step("done", summary="Ref flags"),
    ])
    model.label = "pl-test"
    out = tmp_path / "pl-split"
    entries = run_split(project, "E15", model, BenchOptions(hooks=["prove"]), out)
    refused = json.loads((out / "E15b.jsonl").read_text().splitlines()[0])["result"]
    assert "may be changed" in refused and (out / "ws/sheet/refs.py").read_text() != "# not E15b's file\n", (
        "SPLIT-write-roots: a write outside the slice's roots is refused, refs.py untouched")
    e15b_first = model.seen[3][0]["content"] + model.seen[3][1]["content"]
    assert "parse_ref" in e15b_first and "- E15a Tokenizer: absolute references: accepted. tokens keep $" in e15b_first, (
        "SPLIT-handover: the second slice's prompt carries its background and the first slice's handover")
    assert [entries[i]["end_reason"] for i in ("E15a", "E15b")] == ["accepted", "accepted"]
    assert entries["E15a"]["changed"] == ["sheet/tokens.py"] and entries["E15b"]["changed"] == ["sheet/ast.py", "sheet/parser.py"]
    e = entries["E15"]
    assert e["end_reason"] == "accepted" and e["hidden_passed"] == e["hidden_total"] > 0 and e["regressions"] == []


# -- D-206: the handoff and the restart of a slice, offline: the sandbox is a rule on the workspace, the model is scripted --
NEEDS = {"test_e15a_tokens.py": "sheet/tokens.py", "test_e15_absolute_refs.py": "sheet/parser.py"}  # an installed slice test is green once its file says GREEN


@pytest.fixture
def offline(monkeypatch):
    from locarness.sandbox import CmdResult

    def sandbox(cmd, workdir, **kw):
        ok = all("# GREEN" in (workdir / path).read_text() for test, path in NEEDS.items() if (workdir / "tests" / test).exists())
        return CmdResult(0 if ok else 1, "", 0.0, False)

    for module in ("locarness.run_actions", "locarness.handoff"):
        monkeypatch.setattr(f"{module}.run_in_sandbox", sandbox)
    monkeypatch.setattr(Project, "score", lambda self, item, ws, scratch: {"hidden_passed": 0, "hidden_total": 0, "regressions": []})


def stage14(tmp_path):
    ref = tmp_path / "ref14"
    Project().build_stage(14, ref)
    return lambda path, mark: step("write_file", path=path, content=(ref / path).read_text() + f"\n# {mark}\n")


def reads(tag, n=4):
    return [step("read_file", path=f"sheet/none_{tag}{i}.py") for i in range(n)]


def split_run(tmp_path, script, **opts):
    model = ScriptedModel(script)
    out = tmp_path / "pl-split"
    out.mkdir()
    options = BenchOptions(budget=5, hooks=[], **{"restarts": 1, "escalation": "think_second", **opts})
    return run_split(Project(), "E15", model, options, out), model, out


def start_state(tmp_path):
    from bench.slices import keep_state, start_workspace
    project, ws = Project(), tmp_path / "start"
    start_workspace(project, project.by_id["E15"], ws, BenchOptions(hooks=[]))
    return keep_state(ws)


def test_a_slice_that_is_red_after_its_attempt_is_restarted_once_on_the_kept_state_and_hands_on_when_green(tmp_path, offline):
    write = stage14(tmp_path)
    script = [write("sheet/tokens.py", "broken"), *reads("a1"), write("sheet/tokens.py", "GREEN"), step("done", summary="tokens"),
              write("sheet/parser.py", "GREEN"), step("done", summary="parser")]
    entries, model, out = split_run(tmp_path, script)
    a = entries["E15a"]
    assert (a["attempts"], a["first_end"], a["end_reason"], a["handed_on"]) == (2, "budget", "accepted", True), (
        "SPLIT-restart: a slice that ended budget on a red workspace is attempted once more, and its second attempt is the entry")
    assert model.seen[0] == model.seen[5], "SPLIT-restart-state: the second attempt starts from the state, and the prompt, the first started from"
    assert getattr(model, "profiles", []) == ["think"], "SPLIT-profile: the later attempt runs under the escalation's profile"
    assert (out / "E15a-a1.jsonl").exists(), "SPLIT-aside: the first attempt's steps move aside"
    assert (out / "E15a-a1-work" / "store.db").exists(), "SPLIT-aside-work: the first attempt's work folder moves aside"
    b, parent = entries["E15b"], entries["E15"]
    assert (b["attempts"], b["handed_on"], parent["end_reason"]) == (1, True, "accepted") and "stopped_at" not in parent, "the second slice runs and the parent is accepted"


def test_a_slice_still_red_after_its_last_attempt_gives_the_files_back_and_no_later_slice_runs(tmp_path, offline):
    write = stage14(tmp_path)
    attempt = [write("sheet/tokens.py", "broken"), *reads("a")]
    entries, model, out = split_run(tmp_path, [*attempt, *attempt, *reads("b", 5)])
    from bench.slices import keep_state
    assert keep_state(out / "ws") == start_state(tmp_path), "SPLIT-stop-restore: the workspace is byte for byte what it was before the slice"
    assert "E15b" not in entries, "SPLIT-stop: no later slice runs after a slice that is not handed on"
    a, parent = entries["E15a"], entries["E15"]
    assert (a["attempts"], a["first_end"], a["end_reason"], a["handed_on"]) == (2, "budget", "budget", False)
    assert (parent["end_reason"], parent["stopped_at"]) == ("budget", "E15a") and parent["slices"] == ["E15a", "E15b"], (
        "SPLIT-stopped-at: the parent names the slice it stopped at")


def test_a_slice_that_ends_budget_on_a_green_workspace_hands_on_without_a_restart_and_the_stop_carries_the_stopped_slices_ending(tmp_path, offline):
    write = stage14(tmp_path)
    stall = [step("read_file", path="sheet/refs.py")] * 4
    entries, model, out = split_run(tmp_path, [write("sheet/tokens.py", "GREEN"), *reads("a", 4), *stall, *stall], run_overrides={"final_check": False})  # D-218 off: the ending as it was
    a = entries["E15a"]
    assert (a["end_reason"], a["handed_on"], a["attempts"], "first_end" in a, (out / "E15a-a1.jsonl").exists()) == ("budget", True, 1, False, False), (
        "SPLIT-handoff SPLIT-handoff-ending: a green check hands the files on with the ending as it was, and nothing is restarted")
    b, parent = entries["E15b"], entries["E15"]
    assert (b["end_reason"], b["attempts"], b["first_end"], b["handed_on"]) == ("blocked", 2, "blocked", False) and getattr(model, "profiles", []) == ["think"]
    assert parent["end_reason"] == "blocked" and parent["stopped_at"] == "E15b", "SPLIT-stop-ending: the parent ends with the stopped slice's ending, not an earlier slice's"
    ws = out / "ws"
    assert "# GREEN" in (ws / "sheet/tokens.py").read_text() and "# GREEN" not in (ws / "sheet/parser.py").read_text(), "the first slice's files stay, the stopped slice's are back"


def test_restarts_zero_restarts_nothing_and_a_red_slice_still_stops_the_split(tmp_path, offline):
    write = stage14(tmp_path)
    entries, model, out = split_run(tmp_path, [write("sheet/tokens.py", "broken"), *reads("a"), *reads("again", 5)], restarts=0)
    a = entries["E15a"]
    assert (a["attempts"], a["end_reason"], a["handed_on"]) == (1, "budget", False) and "first_end" not in a and not (out / "E15a-a1.jsonl").exists(), (
        "SPLIT-restarts-zero: --restarts 0 attempts a slice once")
    assert len(model.seen) == 5 and entries["E15"]["stopped_at"] == "E15a" and "E15b" not in entries


def test_bench_split_takes_restarts_and_escalation_and_still_refuses_profiles(monkeypatch, capsys):
    import sys
    from bench import split
    monkeypatch.setattr(split, "run_preflight", lambda base_url, model: ("STOPPED-AT-THE-SERVER", ""))
    base = ["split", "--model", "m", "--label", "pl-x", "--restarts", "1", "--escalation", "same"]
    for argv, expected in (([*base, "--no-profiles"], "STOPPED-AT-THE-SERVER"), ([*base, "--profiles"], "pass --no-profiles")):
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit):
            split.main()
        assert expected in capsys.readouterr().err, "SPLIT-cli: --restarts and --escalation pass the guards, --profiles is refused"
