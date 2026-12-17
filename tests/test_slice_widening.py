"""D-212 (R-791, R-792): a slice refused a write to a file an earlier handed-on slice owns is attempted once more with that file, by code."""
import json
import shutil

import pytest

from bench.kit import Project
from bench.proofs import goals, proof_file
from bench.runner import BenchOptions
from bench.slices import Slice, run_split
from bench.widen import refused_writes, widening, widening_owners
from locarness.fake import ScriptedModel
from locarness.run_actions import outside_roots_refusal
from locarness.sandbox import CmdResult
from locarness.slicer_check import generate

PROJECT = Project()
# a goals test is green once its file says GREEN; the item's own test (last slice) needs every file green
MARK = {"test_e04a_goals.py": "sheet/errors.py", "test_e04b_goals.py": "sheet/calc.py", "test_e04c_goals.py": "sheet/parser.py", "test_e04_errors.py": None}
OLD_KEYS = {"item", "end_reason", "steps", "invalid_steps", "seconds", "budget", "changed", "summary", "guards", "attempts", "handed_on"}


def step(action, **args):
    return {"note": "", "call": {"action": action, "args": args}}


def split_text(three: bool) -> str:
    """E04 as a split of goals tests: two slices as the slicer cuts it, or three by hand (errors.py, calc.py, parser.py)."""
    parent = PROJECT.by_id["E04"]
    names = goals(proof_file(PROJECT, parent))
    if not three:
        return ""
    def sub(i, root, g, last):
        return (f'[[sub]]\nid = "E04{i}"\ntitle = "t {i}"\nvisible = "test_e04{i}_goals.py"\nwrite_roots = ["{root}"]\ngoals = {json.dumps(g)}\n'
                f'request = """\nChange only `{root}`.\n"""\n')
    return 'parent = "E04"\n' + sub("a", "sheet/errors.py", names[:1], False) + sub("b", "sheet/calc.py", names[1:2], False) + sub("c", "sheet/parser.py", names[2:], True)


@pytest.fixture
def world(tmp_path, monkeypatch):
    root = tmp_path / "spreadsheet"
    shutil.copytree(PROJECT.root, root)
    parent = PROJECT.by_id["E04"]
    ws0 = tmp_path / "ws0"
    PROJECT.make_workspace(parent, ws0)
    _, text = generate(ws0, proof_file(PROJECT, parent), "E04", parent.title, parent.visible, [], ["sheet"])
    (root / "splits" / "E04.toml").write_text(text)
    (root / "splits" / "E04-three.toml").write_text(split_text(True))
    project = Project()
    project.root = root
    monkeypatch.setattr(Project, "score", lambda self, item, ws, scratch: {"hidden_passed": 0, "hidden_total": 0, "regressions": []})
    ref = tmp_path / "ref3"
    PROJECT.build_stage(3, ref)

    def sandbox(cmd, workdir, **kw):
        present = [p.name for p in (workdir / "tests").iterdir() if p.name in MARK]

        def ok(name):
            files = [MARK[n] for n in present if MARK[n]] if MARK[name] is None else [MARK[name]]  # the item's own test needs every slice's file
            return all("# GREEN" in (workdir / f).read_text() for f in files)
        return CmdResult(0 if all(ok(n) for n in present) else 1, "", 0.0, False)

    for module in ("locarness.run_actions", "locarness.handoff"):
        monkeypatch.setattr(f"{module}.run_in_sandbox", sandbox)
    content = lambda path, mark: step("write_file", path=path, content=(ref / path).read_text() + f"\n# {mark}\n")  # noqa: E731
    return project, content


def run(project, tmp_path, script, parent="E04", **opts):
    model = ScriptedModel(script)
    out = tmp_path / "pl-widen"
    out.mkdir()
    return run_split(project, parent, model, BenchOptions(budget=opts.pop("budget", 4), hooks=[], **{"restarts": 1, "escalation": "think_second", **opts}), out), model, out


GREEN_A = lambda c: [c("sheet/errors.py", "GREEN"), step("done", summary="errors")]  # noqa: E731
REFUSED = [step("write_file", path="sheet/errors.py", content="x = 1\n"), step("to_plan", reason="I need sheet/errors.py")]


def test_the_e13_shape_a_second_slice_refused_the_first_slices_file_is_attempted_once_more_with_it_and_lands_the_edit(tmp_path, world):
    project, c = world
    script = [*GREEN_A(c), *REFUSED, c("sheet/errors.py", "GREEN\n# the line b needed"), c("sheet/calc.py", "GREEN"), step("done", summary="calc")]
    entries, model, out = run(project, tmp_path, script)
    a, b, parent = entries["E04a"], entries["E04b"], entries["E04"]
    assert (b["attempts"], b["first_end"], b["end_reason"], b["handed_on"]) == (2, "to_plan", "accepted", True), (
        "WIDEN-restart: a slice refused a write to an earlier handed-on slice's file is attempted once more, whatever its ending (to_plan restarts nothing else)")
    assert b["widened"] == [{"file": "sheet/errors.py", "owner": "E04a"}] and "widened" not in a, "WIDEN-record: the entry says which file and which slice owned it"
    assert parent["widened"] == {"E04b": b["widened"]} and parent["end_reason"] == "accepted" and "stopped_at" not in parent, "WIDEN-record-parent: the parent's summary carries it"
    assert getattr(model, "profiles", []) == [], "WIDEN-profile: the widened attempt runs with the first attempt's profile, not the escalation's thinking"
    assert "the line b needed" in (out / "ws" / "sheet" / "errors.py").read_text(), "the edit to the first slice's file landed"
    assert (out / "E04b-a1.jsonl").exists(), "the first attempt's steps are kept aside, as for any restart"


def test_a_refused_write_to_a_file_no_slice_owns_widens_nothing_and_the_run_ends_as_it_does_today(tmp_path, world):
    project, c = world
    script = [*GREEN_A(c), step("write_file", path="sheet/refs.py", content="x = 1\n"), step("to_plan", reason="needs refs.py"), *REFUSED]
    entries, _, _ = run(project, tmp_path, script)
    b, parent = entries["E04b"], entries["E04"]
    assert (b["attempts"], b["end_reason"], b["handed_on"]) == (1, "to_plan", False) and "widened" not in b and parent["stopped_at"] == "E04b", (
        "WIDEN-owned-run: a file no earlier slice owns (E15's refs.py) stays refused: no further attempt, the split stops as before")


def test_only_a_handed_on_slice_owns_a_file_for_widening_and_only_a_refusal_by_the_write_roots_counts():
    s = [Slice("Xa", "t", "t.py", "r", ("a.py",)), Slice("Xb", "t", "t.py", "r", ("b.py", "a.py"))]
    assert widening_owners(s, {"Xa": {"handed_on": False}}) == {}, "WIDEN-owners-handed-on: a slice that was not handed on owns nothing for this"
    assert widening_owners(s, {"Xa": {"handed_on": True}, "Xb": {"handed_on": True}}) == {"a.py": "Xa", "b.py": "Xb"}, "the first owner of a file keeps it"
    roots = ["sheet/calc.py"]
    rows = [
        {"valid": 1, "call": json.dumps({"call": {"action": "write_file", "args": {"path": "sheet/errors.py"}}}), "result": outside_roots_refusal(roots, "sheet/errors.py")},
        {"valid": 1, "call": json.dumps({"call": {"action": "read_file", "args": {"path": "sheet/ast.py"}}}), "result": outside_roots_refusal(roots, "sheet/ast.py")},
        {"valid": 1, "call": json.dumps({"call": {"action": "replace", "args": {"path": "tests/t.py"}}}), "result": "'tests/t.py' is protected and may not be changed"},
        {"valid": 1, "call": json.dumps({"call": {"action": "replace", "args": {"path": "sheet/tokens.py"}}}), "result": "replaced 1 occurrence"},
        {"valid": 1, "call": json.dumps({"call": {"action": "replace", "args": {"path": "sheet/ast.py"}}}), "result": outside_roots_refusal(roots, "sheet/other.py")},
        {"valid": 1, "call": json.dumps({"call": {"action": "append_file", "args": {"path": "sheet/errors.py"}}}), "result": outside_roots_refusal(roots, "sheet/errors.py")},
    ]
    assert refused_writes(rows, roots) == ["sheet/errors.py"], (
        "WIDEN-refused-only WIDEN-edit-only WIDEN-refused-roots: only an edit whose stored result is the loop's write-roots refusal of its own path counts, each file once; a read, a protected path, "
        "a landed edit and another file's refusal do not")
    assert refused_writes(rows[:1], ["sheet/calc.py", "sheet/ast.py"]) == [], "WIDEN-refused-roots: the refusal is judged against the roots the attempt ran with"
    assert widening(["a.py", "b.py", "tests/t.py", "c.py"], {"a.py": "Xa", "tests/t.py": "Xa", "c.py": "Xa"}, ["c.py"], ["tests"]) == {"a.py": "Xa"}, (
        "WIDEN-roots WIDEN-protected WIDEN-owned: owned, not already a root, not protected, nothing else")


def test_with_restarts_zero_nothing_widens_and_the_entry_is_the_one_it_always_was(tmp_path, world):
    project, c = world
    entries, _, _ = run(project, tmp_path, [*GREEN_A(c), *REFUSED, *REFUSED], restarts=0)
    b = entries["E04b"]
    assert set(b) == OLD_KEYS and b["attempts"] == 1 and b["end_reason"] == "to_plan" and b["handed_on"] is False, (
        f"WIDEN-restarts-zero: --restarts 0 attempts a slice once and its entry has no new key; got {sorted(set(b) ^ OLD_KEYS)}")
    assert "widened" not in entries["E04"], "WIDEN-restarts-zero: nor does the parent's"


def test_a_widened_attempt_that_breaks_the_first_slices_goals_test_is_not_handed_on_and_the_files_come_back(tmp_path, world):
    project, c = world
    breaking = [c("sheet/errors.py", "broken"), c("sheet/calc.py", "GREEN"), step("done", summary="calc"), step("read_file", path="sheet/none.py")]
    entries, model, out = run(project, tmp_path, [*GREEN_A(c), *REFUSED, *breaking], parent="E04-three")
    b = entries["E04b"]
    assert (b["attempts"], b["handed_on"]) == (2, False) and entries["E04"]["stopped_at"] == "E04b", (
        "WIDEN-guard: the first slice's goals test is still in tests/ during the widened attempt, so a slice that breaks what the first was accepted on is not handed on")
    steps = [json.loads(line) for line in (out / "E04b.jsonl").read_text().splitlines()]
    assert any(s["action"] == "done" and s["result"].startswith("acceptance tests FAIL") for s in steps), "WIDEN-guard: `done` was refused by the acceptance in the widened attempt"
    assert "# GREEN" in (out / "ws" / "sheet" / "errors.py").read_text() and "# broken" not in (out / "ws" / "sheet" / "errors.py").read_text(), (
        "WIDEN-files-back: the first slice's file is back as it was when the slice's attempts are spent")


def test_a_slice_is_widened_at_most_once_however_many_restarts_it_has(tmp_path, world):
    project, c = world
    refused_calc = [step("write_file", path="sheet/calc.py", content="x = 1\n"), step("to_plan", reason="needs calc.py")]
    script = [*GREEN_A(c), c("sheet/calc.py", "GREEN"), step("done", summary="calc"), *REFUSED, *refused_calc, *REFUSED]
    entries, _, _ = run(project, tmp_path, script, parent="E04-three", restarts=2)
    c3 = entries["E04c"]
    assert c3["attempts"] == 2 and [w["file"] for w in c3["widened"]] == ["sheet/errors.py"] and c3["handed_on"] is False, (
        "WIDEN-once: the second refusal (calc.py, owned by E04b) widens nothing and there is no third attempt, though a restart was left")


def test_the_escalations_own_restart_and_the_widening_are_one_attempt_and_a_later_restart_thinks(tmp_path, world):
    project, c = world
    stall = [step("read_file", path="sheet/none.py")] * 4
    refused_then_stall = [step("write_file", path="sheet/errors.py", content="x = 1\n"), *stall]
    entries, model, _ = run(project, tmp_path, [*GREEN_A(c), *refused_then_stall, c("sheet/errors.py", "GREEN\n# more"), c("sheet/calc.py", "GREEN"), step("done", summary="calc")], budget=6)
    b = entries["E04b"]
    assert (b["attempts"], b["first_end"], b["end_reason"]) == (2, "blocked", "accepted") and getattr(model, "profiles", []) == [], (
        "WIDEN-one-attempt: a `blocked` ending that the escalation restarts anyway, with a widening that applies, is ONE further attempt, widened, with the first profile")
    (tmp_path / "second").mkdir()
    script = [*GREEN_A(c), *refused_then_stall, *stall, c("sheet/errors.py", "GREEN\n# more"), c("sheet/calc.py", "GREEN"), step("done", summary="calc")]
    entries, model, _ = run(project, tmp_path / "second", script, budget=6, restarts=2)
    b = entries["E04b"]
    assert b["attempts"] == 3 and b["end_reason"] == "accepted" and getattr(model, "profiles", []) == ["think"], (
        "WIDEN-profile: after the widened attempt the escalation's own restart still runs with its thinking profile")
