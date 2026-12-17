"""D-209 (R-762, R-764): a slice's acceptance on an item without a hand cut is its own goals, written by code; the item's own test
is added for the last slice only; a hand-written test wins; the split file says which kind each test is."""
import shutil
import subprocess
import sys

import pytest

from bench.goals_check import goals_check_all, goals_check_item
from bench.kit import Project
from bench.proofs import _without, goals, goals_text, install, proof_file
from locarness.proofs import REGRESS_DIR
from bench.runner import BenchOptions
from bench.slices import install_slice, load_slices, run_split, slice_config, start_workspace
from locarness.brief_writer import Brief, BriefResult, plan_file
from locarness.fake import ScriptedModel
from locarness.sandbox import CmdResult
from locarness.slicer_check import generate, visible_names
from locarness.slicer_split import Record, goals_test_name, limit_text, read_records, render

PROJECT = Project()
docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="needs docker")


def step(action, **args):
    return {"note": "", "call": {"action": action, "args": args}}


# D-209 (R-769): the pinned check runs slice by slice: the first slice's goals test is red on the start state, then each slice in order
# gets the reference's version of its write roots and its goals test is run. The red slices are D-207's eleven uncovered items: a file
# behind an entry point or a file the item creates, which no root names; the nine covered items are green slice by slice.
RED_SLICES = {"E01": ("E01a", "E01b", "E01c"), "E04": ("E04b",), "E07": ("E07a",), "E08": ("E08a",), "E09": ("E09c",), "E11": ("E11b",),
              "E12": ("E12a",), "E13": ("E13b",), "E14": ("E14a",), "E16": ("E16b", "E16c"), "E17": ("E17a",)}


@docker
def test_slice_by_slice_the_first_goals_test_is_red_on_the_start_state_and_the_red_slices_are_exactly_the_uncovered_items(tmp_path):
    """Real test execution (run_in_sandbox, docker), as bench.proofs.check runs the proofs."""
    checks = goals_check_all(PROJECT)
    assert len(checks) == 20 and all(c.first_red for c in checks), (
        f"GOALSTEST-sound: every item has a proof file, and the first slice's goals test is red on the start state; not so for {[c.item for c in checks if not c.first_red]}")
    assert {c.item: c.red_slices for c in checks if c.red_slices} == RED_SLICES, (
        "GOALSTEST-table: the slices red once their roots are at the reference are exactly D-207's eleven uncovered items' (a change in either "
        f"direction fails); got {[(c.item, c.red_slices, c.tail[-300:]) for c in checks if c.red_slices and c.item not in RED_SLICES or c.item in RED_SLICES and c.red_slices != RED_SLICES[c.item]]}")


@docker
def test_e16_with_the_planners_file_in_its_second_slice_is_green_in_all_three_slices(tmp_path):
    check = goals_check_item(PROJECT, PROJECT.by_id["E16"], tmp_path, extra={"E16b": ["sheet/evaluate.py"]})
    assert check.slices == ("E16a", "E16b", "E16c") and check.first_red and check.green == (True, True, True), (
        f"GOALSTEST-table-planner: with sheet/evaluate.py added to E16b (pl-name-files) every slice is green; got {check.green}: {check.tail[-400:]}")


PRUNE_PROOF = '''"""A proof file."""
from __future__ import annotations

# the imports stand at the top
import unittest
from pkg.a import fa, fb as renamed
from pkg.m import Used, Gone
from pkg.n import Mod
import pkg.deep.x
from pkg.q import (
    A,
    B,
)
from pkg.star import *

REF = Used("#REF!")   # a module-level statement uses a name


class P(unittest.TestCase):
    def test_g1(self):
        """one"""
        fa(A, B)
        REF

    def test_g2(self):
        """two"""
        Gone()
        renamed()
        pkg.deep.x.f()
        Mod()
'''
PRUNED_G1 = '''"""A proof file."""
from __future__ import annotations

# the imports stand at the top
import unittest
from pkg.a import fa
from pkg.m import Used
from pkg.q import (
    A,
    B,
)
from pkg.star import *

REF = Used("#REF!")   # a module-level statement uses a name


class P(unittest.TestCase):
    def test_g1(self):
        """one"""
        fa(A, B)
        REF

'''


def proof(tmp_path, text=PRUNE_PROOF):
    path = tmp_path / "E99.py"
    path.write_text(text)
    return path


def test_a_share_keeps_the_names_its_goals_use_module_level_use_included_and_rewrites_the_rest_verbatim(tmp_path):
    share = goals_text(proof(tmp_path), ["test_g1"])
    assert share == PRUNED_G1, (
        "GOALSTEST-prune-used GOALSTEST-prune-rewrite GOALSTEST-prune-verbatim GOALSTEST-prune-future GOALSTEST-prune-star: a name a kept method or a module-level statement uses stays, "
        "a statement with some names unused is rewritten with the used ones, a statement with none goes, every other line is verbatim")
    assert "from __future__ import annotations" in share, "GOALSTEST-prune-future: `from __future__` stays"
    assert "from pkg.star import *" in share, "GOALSTEST-prune-star: a star import stays"
    other = goals_text(proof(tmp_path), ["test_g2"])
    assert all(line in other for line in ("from pkg.a import fb as renamed", "from pkg.m import Used, Gone", "from pkg.n import Mod", "import pkg.deep.x")) and "pkg.q" not in other, (
        "GOALSTEST-prune-rewrite: the other share keeps what it uses (Gone, renamed, Mod, pkg, and Used, which the module-level REF uses) and drops "
        "what it does not (fa, A, B)")


def test_a_share_with_an_unused_import_of_a_name_a_later_slice_creates_imports_cleanly(tmp_path):
    text = "import unittest\nfrom pkg.a import fa\nfrom pkg.new import Fresh\n\n\nclass P(unittest.TestCase):\n    def test_g1(self):\n        \"\"\"one\"\"\"\n        fa()\n\n    def test_g2(self):\n        \"\"\"two\"\"\"\n        Fresh()\n"
    path = proof(tmp_path, text)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("")
    (tmp_path / "pkg" / "a.py").write_text("def fa():\n    return 1\n")  # pkg/new.py is what a later slice creates

    def imports_cleanly(share: str) -> bool:
        (tmp_path / "share_test.py").write_text(share)
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, '.'); import share_test"], cwd=tmp_path, capture_output=True, text=True)
        return r.returncode == 0

    assert not imports_cleanly(_without(text, frozenset({"test_g2"}))), "the unpruned share cannot be imported: the failure is reachable"
    assert imports_cleanly(goals_text(path, ["test_g1"])), "GOALSTEST-prune: the share imports cleanly, the name a later slice creates is not imported"


def test_a_whole_item_install_and_the_regression_proofs_are_byte_identical_to_before(tmp_path):
    text = PRUNE_PROOF.replace("        fa(A, B)\n        REF\n", "        fa(A, B)\n        REF\n        Mod()\n")  # every name is used by some goal
    path = proof(tmp_path, text.replace("from pkg.n import Mod\n", "from pkg.n import Mod\nimport json\n"))  # json is used by none
    assert goals_text(path, goals(path)) == path.read_text(), "GOALSTEST-border-whole: a share that cuts no goal is the file itself, unused imports and all"
    ws = tmp_path / "ws"
    ws.mkdir()
    install(path, ws)
    assert (ws / "tests_proof" / "test_E99.py").read_text() == path.read_text(), "GOALSTEST-border-whole: a whole-item install is the file, byte for byte"
    install(path, ws, REGRESS_DIR, drop=frozenset({"test_g2"}))
    kept = (ws / REGRESS_DIR / "test_E99.py").read_text()
    assert kept == _without(path.read_text(), frozenset({"test_g2"})) and "from pkg.m import Used, Gone" in kept and "import json" in kept, (
        "GOALSTEST-border-install: a regression proof (D-082's drop) keeps every import, as before")
    for item in PROJECT.items:
        real = proof_file(PROJECT, item)
        if real is not None:
            assert goals_text(real, goals(real)) == real.read_text(), f"GOALSTEST-border-whole: {item.id}'s whole share is its proof file"


def test_an_item_without_a_hand_cut_names_a_goals_test_per_slice_and_one_with_a_hand_cut_keeps_its_names(tmp_path):
    parent = PROJECT.by_id["E04"]
    ws = tmp_path / "ws"
    PROJECT.make_workspace(parent, ws)
    split, text = generate(ws, proof_file(PROJECT, parent), "E04", parent.title, parent.visible, [], ["sheet"])
    assert [r.visible for r in read_records(text)[1]] == ["test_e04a_goals.py", "test_e04b_goals.py"] == [goals_test_name(s.id) for s in split.slices], (
        "GOALSTEST-visible: with no hand cut every slice's visible names its goals test")
    hand = read_records((PROJECT.root / "splits" / "E15.toml").read_text())[1]
    e15 = PROJECT.by_id["E15"]
    ws15 = tmp_path / "ws15"
    PROJECT.make_workspace(e15, ws15)
    split15, _ = generate(ws15, proof_file(PROJECT, e15), "E15", e15.title, e15.visible, hand, ["sheet"])
    assert visible_names(split15, hand, e15.visible) == {"E15a": "test_e15a_tokens.py", "E15b": "test_e15_absolute_refs.py"}, (
        "GOALSTEST-hand-names: with a hand cut the names are the hand cut's, as before")


def test_the_header_says_which_kind_each_test_is_and_does_not_claim_the_hand_cuts_names_for_a_goals_test(tmp_path):
    parent = PROJECT.by_id["E04"]
    ws = tmp_path / "ws"
    PROJECT.make_workspace(parent, ws)
    _, text = generate(ws, proof_file(PROJECT, parent), "E04", parent.title, parent.visible, [], ["sheet"])
    header = text.split("parent =")[0]
    assert "THE ACCEPTANCE TESTS (D-209" in header and "hand cut's name" not in header and "hand cut it is compared with" not in header, (
        "GOALSTEST-header: a split of goals tests does not say R-706's sentence about the hand cut's names")
    assert "# E04a: its test is the slice's goals, tests/test_e04a_goals.py, written by the runner\n[[sub]]" in text, "GOALSTEST-note: each slice's kind is on the line above it"
    assert "# E04b: its test is the slice's goals, tests/test_e04b_goals.py, written by the runner, and the item's own test beside it (the last slice)\n[[sub]]" in text, (
        "GOALSTEST-note-last: the last slice says it also gets the item's own test")
    e15, ws15 = PROJECT.by_id["E15"], tmp_path / "ws15"
    PROJECT.make_workspace(e15, ws15)
    gen15 = generate(ws15, proof_file(PROJECT, e15), "E15", e15.title, e15.visible, read_records((PROJECT.root / "splits" / "E15.toml").read_text())[1], ["sheet"])[1]
    assert gen15 == (PROJECT.root / "splits" / "E15-gen.toml").read_text() and "its test is" not in gen15 and "THE FIRST FORM'S LIMIT (R-706)" in gen15, (
        "GOALSTEST-header-hand: a split with a hand cut's names is rendered as it was, header and all")
    recs = [Record("Xa", "t", goals_test_name("Xa"), "Change `a.py`.\n- g", ("a.py",), ("g",), ""), Record("Xb", "t", goals_test_name("Xb"), "Change `b.py`.\n- g", ("b.py",), ("g",), "")]
    results = [BriefResult(r.id, Brief("do it", "keep it"), (), 1, 1, 1, 0.1) for r in recs]
    plan = plan_file("X", "m", recs, results)
    assert limit_text({r.id: r.visible for r in recs}) in plan and "hand cut's name" not in plan.split("parent =")[0] and "# Xb: its test is the slice's goals" in plan, (
        "GOALSTEST-header-plan GOALSTEST-note-plan: a plan file of goals tests says so in its header and above each slice")


def test_a_goals_slice_installs_its_share_of_the_proof_file_and_the_last_slice_also_the_items_own_test(tmp_path):
    root = tmp_path / "spreadsheet"
    shutil.copytree(PROJECT.root, root)
    parent = PROJECT.by_id["E04"]
    ws0 = tmp_path / "ws0"
    PROJECT.make_workspace(parent, ws0)
    _, text = generate(ws0, proof_file(PROJECT, parent), "E04", parent.title, parent.visible, [], ["sheet"])
    (root / "splits" / "E04.toml").write_text(text)
    project = Project()
    project.root = root
    _, slices = load_slices(project, "E04")
    assert [s.test_files for s in slices] == [("test_e04a_goals.py",), ("test_e04b_goals.py", "test_e04_errors.py")], (
        "GOALSTEST-last: only the last slice also gets the item's own test")
    ws = tmp_path / "ws"
    opts = BenchOptions(hooks=["prove"])
    start_workspace(project, parent, ws, opts)
    before = {p.name for p in (ws / "tests").iterdir()}
    assert parent.visible not in before, "the item's own test is not in tests/ at the start"
    n = install_slice(project, parent, slices[0], ws, opts)
    assert {p.name for p in (ws / "tests").iterdir()} - before == {"test_e04a_goals.py"} and n == len(slices[0].goals), "GOALSTEST-install: slice one installs its goals test alone"
    assert (ws / "tests" / "test_e04a_goals.py").read_text() == goals_text(proof_file(project, parent), slices[0].goals), (
        "GOALSTEST-install: the goals test is the slice's share of the proof file, by bench.proofs' own function")
    own, other = set(goals(proof_file(project, parent))), set(slices[0].goals)
    text_a = (ws / "tests" / "test_e04a_goals.py").read_text()
    assert all(f"def {g}(" in text_a for g in other) and not any(f"def {g}(" in text_a for g in own - other), (
        "GOALSTEST-share: the goals test holds the slice's goals and none of the item's others")
    assert (ws / "tests" / "test_e04a_goals.py").read_text() == (ws / "tests_proof" / "test_E04.py").read_text(), "it is the text the prove hook gets under tests_proof/"
    install_slice(project, parent, slices[1], ws, opts)
    assert {p.name for p in (ws / "tests").iterdir()} - before == {"test_e04a_goals.py", "test_e04b_goals.py", parent.visible}, (
        "GOALSTEST-install-last: the last slice adds its goals test and the item's own test")
    shown = slice_config(project, parent, slices[1], [], opts).show_roots
    assert shown == ["sheet", "tests/test_e04b_goals.py", "tests/test_e04_errors.py"], "GOALSTEST-show: the coder sees the tests its slice is accepted on"
    assert slice_config(project, parent, slices[0], [], opts).show_roots == ["sheet", "tests/test_e04a_goals.py"]
    (root / "splits" / "tests").mkdir(exist_ok=True)
    (root / "splits" / "tests" / "test_e04b_goals.py").write_text("# hand-written\n")
    _, hand = load_slices(project, "E04")
    ws2 = tmp_path / "ws2"
    start_workspace(project, parent, ws2, opts)
    install_slice(project, parent, hand[1], ws2, opts)
    assert hand[1].test_files == ("test_e04b_goals.py",) and (ws2 / "tests" / "test_e04b_goals.py").read_text() == "# hand-written\n", (
        "GOALSTEST-hand-wins: a hand-written file of that name wins, and the item's own test is then not added")


def test_a_hand_cut_item_installs_exactly_the_files_it_installed_before_and_no_goals_test(tmp_path):
    for parent_id, expected in (("E15", {"E15a": ["test_e15a_tokens.py"], "E15b": ["test_e15_absolute_refs.py"]}),
                                ("E15-plan", {"E15a": ["test_e15a_tokens.py"], "E15b": ["test_e15_absolute_refs.py"]}),
                                ("E15-plan-think", {"E15a": ["test_e15a_tokens.py"], "E15b": ["test_e15_absolute_refs.py"]})):
        parent, slices = load_slices(PROJECT, parent_id)
        ws = tmp_path / parent_id
        opts = BenchOptions(hooks=[])
        start_workspace(PROJECT, parent, ws, opts)
        before = {p.name for p in (ws / "tests").iterdir()}
        for s in slices:
            install_slice(PROJECT, parent, s, ws, opts)
            assert s.tests == () and s.test_files == (s.visible,) == tuple(expected[s.id]), "GOALSTEST-hand-kept: a hand-written slice keeps its one test"
        assert {p.name for p in (ws / "tests").iterdir()} - before == {"test_e15a_tokens.py", "test_e15_absolute_refs.py"}, (
            "GOALSTEST-hand-kept: E15 installs the two files it always installed and no goals test")
        assert (ws / "tests" / "test_e15a_tokens.py").read_bytes() == (PROJECT.root / "splits" / "tests" / "test_e15a_tokens.py").read_bytes() and (
            ws / "tests" / "test_e15_absolute_refs.py").read_bytes() == (PROJECT.root / "tests_visible" / "test_e15_absolute_refs.py").read_bytes(), (
            "GOALSTEST-hand-kept: the hand-written file and the item's own file are copied byte for byte")


# -- the runs: a scripted model, the sandbox a rule on the workspace --------------------------------------------------------
MARK = {"test_e04a_goals.py": "sheet/errors.py", "test_e04b_goals.py": "sheet/calc.py", "test_e04_errors.py": None}  # the item's own test needs both


@pytest.fixture
def goals_item(tmp_path, monkeypatch):
    """E04 as a two-slice split with goals tests (errors.py, then calc.py); a sandbox that passes a test file once its marker is there."""
    root = tmp_path / "spreadsheet"
    shutil.copytree(PROJECT.root, root)
    parent = PROJECT.by_id["E04"]
    ws0 = tmp_path / "ws0"
    PROJECT.make_workspace(parent, ws0)
    _, text = generate(ws0, proof_file(PROJECT, parent), "E04", parent.title, parent.visible, [], ["sheet"])
    (root / "splits" / "E04.toml").write_text(text)
    project = Project()
    project.root = root
    monkeypatch.setattr(Project, "score", lambda self, item, ws, scratch: {"hidden_passed": 0, "hidden_total": 0, "regressions": []})
    ref = tmp_path / "ref3"
    PROJECT.build_stage(3, ref)
    state = {"always": set(), "seen": []}

    def sandbox(cmd, workdir, **kw):
        present = sorted(p.name for p in (workdir / "tests").iterdir() if p.name in MARK)
        state["seen"].append(present)
        def ok(name):  # the item's own test (marker None) needs every slice's marker; a test that always passes counts as its slice done
            names = [n for n in MARK if MARK[n]] if MARK[name] is None else [name]
            return name in state["always"] or all(n in state["always"] or "# GREEN" in (workdir / MARK[n]).read_text() for n in names)
        return CmdResult(0 if all(ok(n) for n in present) else 1, "", 0.0, False)

    for module in ("locarness.run_actions", "locarness.handoff"):
        monkeypatch.setattr(f"{module}.run_in_sandbox", sandbox)
    green = lambda path: step("write_file", path=path, content=(ref / path).read_text() + "\n# GREEN\n")  # noqa: E731
    return project, state, green


def run(project, tmp_path, script, **opts):
    model = ScriptedModel(script)
    out = tmp_path / "pl-goals"
    out.mkdir()
    return run_split(project, "E04", model, BenchOptions(budget=4, hooks=[], restarts=0, **opts), out), model


def test_a_two_slice_item_without_a_hand_cut_is_accepted_slice_by_slice_the_item_test_arriving_with_the_last(tmp_path, goals_item):
    project, state, green = goals_item
    entries, model = run(project, tmp_path, [green("sheet/errors.py"), step("done", summary="errors"), green("sheet/calc.py"), step("done", summary="calc")])
    assert [(entries[i]["end_reason"], entries[i]["handed_on"]) for i in ("E04a", "E04b")] == [("accepted", True)] * 2 and entries["E04"]["end_reason"] == "accepted", (
        "GOALSTEST-run: slice one is accepted on its goals test alone, slice two when both its goals and the item's own test pass")
    assert ["test_e04_errors.py" in seen for seen in state["seen"]] == [False, False, True, True] and state["seen"][0] == ["test_e04a_goals.py"], (
        "GOALSTEST-run-order: the item's own test is not in tests/ while slice one runs, and is there for slice two")
    prompt_b = model.seen[2][0]["content"] + model.seen[2][1]["content"]
    assert "tests/test_e04b_goals.py" in prompt_b and "tests/test_e04_errors.py" in prompt_b, "GOALSTEST-show: the last slice's prompt shows both tests"


def test_when_the_first_slice_ends_red_the_split_stops_and_the_files_come_back(tmp_path, goals_item):
    project, state, green = goals_item
    reads = [step("read_file", path=f"sheet/none_{i}.py") for i in range(4)]
    entries, model = run(project, tmp_path, [*reads, *reads])
    assert "E04b" not in entries and entries["E04a"]["handed_on"] is False and entries["E04"]["stopped_at"] == "E04a", (
        "GOALSTEST-stop: a slice that ends red on its goals test stops the split, by D-206")


def test_a_slice_whose_goals_test_already_passes_at_its_start_is_refused_by_accept_0_and_handed_on(tmp_path, goals_item):
    project, state, green = goals_item
    state["always"].add("test_e04a_goals.py")
    entries, model = run(project, tmp_path, [green("sheet/calc.py"), step("done", summary="calc")])
    a = entries["E04a"]
    assert (a["end_reason"], a["handed_on"], a["steps"]) == ("refused", True, 0) and "ACCEPT-0" in a["refused"], (
        "GOALSTEST-accept0: ACCEPT-0 refuses a slice whose goals already pass and D-206's check hands it on, the entry saying so")
    assert entries["E04b"]["end_reason"] == "accepted" and len(model.seen) == 2, "the model was not called for the refused slice; the next slice ran"
