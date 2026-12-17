"""PROVE-1 (D-064): the proof library (`locarness/proofs.py`), the opt-in `prove` hook, and its benchmark wiring."""
import shutil
import subprocess

import pytest

from bench.kit import TEST_CMD, Item, Project
from bench.proofs import install
from bench.runner import BenchOptions, run_bench_item
from locarness.fake import ScriptedModel
from locarness.proofs import PROOF_CMD, Goal, goals, goals_in, parse_statuses
from locarness.prove import FROZEN
from locarness.run import Run, RunConfig, run_item
from locarness.store import Store

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)
# tests_proof/ is writable here, so the edit reaches the hook's refusal instead of the write-roots check
PROVE_CFG = RunConfig(write_roots=["sheet", "tests_proof"], protected=["tests"], accept_must_fail=False)
# an acceptance weaker than the goal: it passes once sheet/errors.py exists, while the goal still fails
WEAK_ACCEPT = 'python3 -c "import sheet.errors"'
GOAL_SENTENCE = "NUMBER: digits with an optional decimal part"
E01_PROOF = f'''import unittest


class ProveE01(unittest.TestCase):
    def test_g1_number_token(self):
        """{GOAL_SENTENCE}"""
        from sheet.tokens import tokenize  # imported here, so the goal reports by name before sheet/tokens.py exists

        self.assertEqual(tokenize("12")[0].kind, "NUMBER")
'''
VERBOSE = """test_g1_examples (tests_proof.test_E06.ProveE06.test_g1_examples)
parse_ref and ref_name are 0-based. ... ok
test_g3_invalid (tests_proof.test_E06.ProveE06.test_g3_invalid)
Anything else raises. ...
  test_g3_invalid (tests_proof.test_E06.ProveE06.test_g3_invalid) (bad='A0') ... FAIL
test_plain (tests_proof.test_E06.ProveE06.test_plain) ... ERROR
"""


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def make(tmp_path, hooks=None, accept=TEST_CMD):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=accept, budget=20, hooks=hooks)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    return store, item, ws


def reference_writes(tmp_path):
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    return [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]


def install_e01_proof(tmp_path, ws):
    src = tmp_path / "E01.py"
    src.write_text(E01_PROOF)
    install(src, ws)  # -> ws/tests_proof/test_E01.py


def results(store, run_id):
    return [row["result"] for row in store.run_steps(run_id)]


# -- the library ------------------------------------------------------------------------------------
def test_goals_are_test_methods_with_their_first_docstring_line(tmp_path):
    f = tmp_path / "test_x.py"
    f.write_text('import unittest\n\n\nclass P(unittest.TestCase):\n'
                 '    def test_g1(self):\n        """First sentence.\n\n        More detail."""\n\n'
                 '    def helper(self):\n        pass\n\n'
                 '    def test_g2(self):\n        self.assertTrue(True)\n')
    assert goals(f) == [Goal("test_g1", "First sentence."), Goal("test_g2", "")]
    (tmp_path / "tests_proof").mkdir()
    shutil.copy(f, tmp_path / "tests_proof" / "test_b.py")
    shutil.copy(f, tmp_path / "tests_proof" / "test_a.py")
    (tmp_path / "tests_proof" / "helper.py").write_text("def test_no(): pass\n")
    assert [g.name for g in goals_in(tmp_path)] == ["test_g1", "test_g2"] * 2
    assert goals_in(tmp_path / "nowhere") == []


def test_status_parser_handles_docstring_lines_subtests_and_errors():
    assert parse_statuses(VERBOSE) == {"test_g1_examples": "ok", "test_plain": "ERROR"}, (
        "a method with a docstring reports on the next line; a subtest failure leaves the method without an 'ok'"
    )


# -- the hook ---------------------------------------------------------------------------------------
def test_without_proof_files_the_hook_is_inert_and_the_prompt_unchanged(tmp_path):
    (tmp_path / "plain").mkdir()
    (tmp_path / "prove").mkdir()
    store, item, ws = make(tmp_path / "plain")
    plain = ScriptedModel([step("to_plan", reason="x")])
    run_item(store, plain, item, ws, CFG)

    store2, item2, ws2 = make(tmp_path / "prove", hooks=["prove"])
    run = Run(store2, ScriptedModel([]), item2, ws2, CFG, None)
    assert run.hooks.before_steps() == "" and run.hooks.tail() == ""
    proved = ScriptedModel([step("to_plan", reason="x")])
    out = run_item(store2, proved, item2, ws2, CFG)
    assert proved.seen[0] == plain.seen[0], "PROVE-1: with no proofs installed the prompt must equal a run without the hook"
    assert out.report["hooks"]["prove"] == {"goals": 0, "note": "no proofs installed"}


@docker
def test_done_is_refused_while_a_goal_is_unproven(tmp_path):
    store, item, ws = make(tmp_path, hooks=["prove"], accept=WEAK_ACCEPT)
    install_e01_proof(tmp_path, ws)
    script = [
        step("write_file", path="sheet/errors.py", content="class SheetSyntaxError(Exception):\n    pass\n"),
        step("replace", path="tests_proof/test_E01.py", old='"12"', new='"1"'),  # refused: frozen
        step("run_tests"),  # acceptance passes, the proof fails
        step("done", summary="too early"),  # refused: the goal is unproven
    ] + reference_writes(tmp_path) + [step("done", summary="tokenizer")]
    model = ScriptedModel(script)
    out = run_item(store, model, item, ws, PROVE_CFG)

    res = results(store, out.run_id)
    assert res[1] == FROZEN, "PROVE-1: an edit under tests_proof/ must be refused"
    assert f"proofs `{PROOF_CMD}`: exit 1" in res[2] and GOAL_SENTENCE in res[2], "run_tests must show the proofs' output"
    assert res[3].startswith(f"acceptance tests pass, but: unproven goals: test_g1_number_token ({GOAL_SENTENCE})"), (
        "PROVE-1: done must be refused while a goal is unproven"
    )
    assert out.end_reason == "accepted" and res[-1] == "acceptance tests pass"
    first, second = model.seen[0][1]["content"], model.seen[1][1]["content"]
    assert f"- test_g1_number_token: {GOAL_SENTENCE}" in first and "Goals for this task" in first
    assert "## tests_proof/test_E01.py\n```\n" in first, "PRIN-10: the proofs are shown under Current files from step 1"
    assert "Goals for this task" not in second, "the goal list is a notice before step 1 only"
    assert "Goals: 1 stated, not checked by done yet." in first
    assert "Goals proven: 0/1, unproven: test_g1_number_token" in model.seen[4][1]["content"]
    assert out.report["hooks"]["prove"] == {"goals": 1, "proven": 1, "unproven": [], "done_vetoes": 1}


# -- the benchmark wiring ---------------------------------------------------------------------------
def test_a_prove_run_of_an_item_without_a_proof_file_fails_loud(tmp_path):
    # every real item has a proof file; E99 borrows E06's tests so that, without the guard, the run goes on as a plain run
    # and the missing raise is what fails (R-381; before, it died on the missing hidden test file instead)
    nameless = Item("E99", "expr", "No proofs", "x", "test_e06_refs.py", "test_e06_refs_hidden.py")
    with pytest.raises(ValueError, match="E99: no proof file under bench/spreadsheet/proofs/"):
        run_bench_item(Project(), nameless, ScriptedModel([]), BenchOptions(hooks=["prove"]), tmp_path)


@docker
def test_the_bench_installs_the_items_proofs_for_the_hook(tmp_path):
    project = Project()
    item = project.by_id["E06"]
    ref = tmp_path / "ref"
    project.build_stage(item.n, ref)
    writes = [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]
    model = ScriptedModel(writes + [step("done", summary="refs")])
    e = run_bench_item(project, item, model, BenchOptions(hooks=["prove"]), tmp_path)
    assert "- test_g1_examples_both_ways: parse_ref and ref_name are 0-based" in model.seen[0][1]["content"]
    assert e["end_reason"] == "accepted" and e["hooks"]["prove"] == {"goals": 7, "proven": 7, "unproven": [], "done_vetoes": 0, "regression_goals": 25, "regression_red": []}, "regression proofs are the bench default since D-080 was adopted"


# -- PROVE-1b (D-080): earlier items' proofs as regression proofs ----------------------------------------
REGRESS_PROOF = '''import unittest


class EarlierRule(unittest.TestCase):
    def test_r1_errors_module_keeps_its_name(self):
        """An earlier item's rule: sheet/errors.py defines SheetSyntaxError."""
        from sheet.errors import SheetSyntaxError
        self.assertTrue(issubclass(SheetSyntaxError, Exception))
'''


@docker
def test_regression_proofs_veto_done_naming_the_earlier_rule(tmp_path):
    from locarness.proofs import REGRESS_DIR
    store, item, ws = make(tmp_path, hooks=["prove"], accept=WEAK_ACCEPT)
    install_e01_proof(tmp_path, ws)
    src = tmp_path / "R.py"
    src.write_text(REGRESS_PROOF)
    install(src, ws, REGRESS_DIR)
    good_errors = "class SheetSyntaxError(Exception):\n    pass\n"
    script = (
        [step("write_file", path="sheet/errors.py", content="class Other(Exception):\n    pass\n")]  # breaks the earlier rule
        + reference_writes(tmp_path)  # includes the right errors.py and tokens.py
        + [step("write_file", path="sheet/errors.py", content="class Other(Exception):\n    pass\n"), step("done", summary="x"),
           step("write_file", path="sheet/errors.py", content=good_errors), step("done", summary="y")]
    )
    model = ScriptedModel(script)
    out = run_item(store, model, item, ws, PROVE_CFG)
    res = results(store, out.run_id)
    assert "Regression proofs of earlier work run with the tests" in model.seen[0][1]["content"], "PROVE-1b: the model is told once"
    vetoed = [r for r in res if r.startswith("acceptance tests pass, but:")]
    assert vetoed and "earlier rules broken: test_r1_errors_module_keeps_its_name (An earlier item's rule: sheet/errors.py defines SheetSyntaxError.)" in vetoed[0], (
        "PROVE-1b: done must be refused while an earlier item's proof is red"
    )
    assert out.end_reason == "accepted" and out.report["hooks"]["prove"]["regression_goals"] == 1 and out.report["hooks"]["prove"]["regression_red"] == []


NOTES_PROOF = '''import unittest


class EarlierRule(unittest.TestCase):
    def test_r1_notes_module_exists(self):
        """An earlier item's rule: sheet/notes.py defines NOTE."""
        from sheet.notes import NOTE
        self.assertEqual(NOTE, 1)
'''


@docker
def test_a_red_regression_proof_alone_vetoes_done(tmp_path):
    """R-381 (R-378's finding): every goal of the item proven, the acceptance green, one earlier rule red; done is refused
    for that rule alone (the test above also leaves a goal unproven at its vetoed done)."""
    from locarness.proofs import REGRESS_DIR
    store, item, ws = make(tmp_path, hooks=["prove"], accept=WEAK_ACCEPT)
    install_e01_proof(tmp_path, ws)
    src = tmp_path / "R.py"
    src.write_text(NOTES_PROOF)
    install(src, ws, REGRESS_DIR)
    script = reference_writes(tmp_path) + [step("done", summary="x"), step("write_file", path="sheet/notes.py", content="NOTE = 1\n"),
                                           step("done", summary="y")]
    out = run_item(store, ScriptedModel(script), item, ws, PROVE_CFG)
    vetoed = [r for r in results(store, out.run_id) if r.startswith("acceptance tests pass, but:")]
    assert vetoed and "unproven goals" not in vetoed[0] and "earlier rules broken: test_r1_notes_module_exists" in vetoed[0], (
        "PROVE-1b: a red earlier proof alone must refuse done"
    )
    assert out.end_reason == "accepted"


def test_the_bench_installs_earlier_items_proofs_as_regression_proofs(tmp_path):
    from bench.proofs import install_regression_proofs
    from locarness.proofs import REGRESS_DIR
    project = Project()
    ws = tmp_path / "ws"
    project.make_workspace(project.by_id["E13"], ws)
    names = install_regression_proofs(project, project.by_id["E13"], ws)
    assert names == [f"E{n:02d}.py" for n in range(1, 13)] and (ws / REGRESS_DIR / "test_E12.py").exists()
    assert not (ws / REGRESS_DIR / "test_E13.py").exists(), "the item's own proofs are goals, not regression proofs"


def many_green_proofs(n: int) -> str:
    """A regression proof file whose verbose unittest output is far longer than any display clip."""
    sentence = "An earlier item's rule, stated at length so that the status line of every goal lands beyond a clip boundary."
    methods = "".join(f'    def test_r{i:03d}_rule(self):\n        """{sentence}"""\n        self.assertTrue(True)\n\n' for i in range(n))
    return f"import unittest\n\n\nclass EarlierRules(unittest.TestCase):\n{methods}"


@docker
def test_the_hook_reads_the_full_check_output_not_a_clipped_one(tmp_path):
    """D-082: `pl-regress-r1` refused `done` on 4 right items because the regression proofs' printout was clipped
    in the middle before the hook parsed it, so every goal whose status line fell in the cut read as red."""
    from locarness.proofs import REGRESS_CMD, REGRESS_DIR
    store, item, ws = make(tmp_path, hooks=["prove"], accept=WEAK_ACCEPT)
    install_e01_proof(tmp_path, ws)
    src = tmp_path / "R.py"
    src.write_text(many_green_proofs(80))
    install(src, ws, REGRESS_DIR)
    raw = subprocess.run(REGRESS_CMD, shell=True, cwd=ws, capture_output=True, text=True)
    assert raw.returncode == 0 and len(raw.stdout + raw.stderr) > 12_000, "the premise: a green printout longer than the old 6000-char clip"

    model = ScriptedModel(reference_writes(tmp_path) + [step("done", summary="tokenizer")])
    out = run_item(store, model, item, ws, PROVE_CFG)
    report = out.report["hooks"]["prove"]
    assert out.end_reason == "accepted" and report["done_vetoes"] == 0 and report["regression_red"] == [], (
        "D-082: the prove hook must read the full check output; a clipped printout turns green goals red"
    )
    assert report["regression_goals"] == 80


def many_red_proofs(n: int) -> str:
    sentence = "An earlier item's rule that the current code breaks."
    methods = "".join(f'    def test_r{i:03d}_rule(self):\n        """{sentence} ({i})"""\n        self.assertTrue(False)\n\n' for i in range(n))
    return f"import unittest\n\n\nclass EarlierRules(unittest.TestCase):\n{methods}"


@docker
def test_the_model_sees_which_proofs_failed_even_after_a_huge_acceptance_dump(tmp_path):
    """D-083: pl-regress2-r1's E08 saw 750+750 chars of a 717k test result and no proof verdict. The result the model
    sees is a digest: the failing tests by name and cause, the proofs with their sentences, never a clipped dump."""
    from locarness.proofs import REGRESS_DIR
    from locarness.testreport import MAX_LISTED
    dump = 'python3 -c "import sys; sys.stdout.write((\'  File x, line 1, in f\\n\' * 60000)); sys.exit(1)"'  # ~1.3 MB, no unittest
    store, item, ws = make(tmp_path, hooks=["prove"], accept=dump)
    install_e01_proof(tmp_path, ws)
    src = tmp_path / "R.py"
    src.write_text(many_red_proofs(60))
    install(src, ws, REGRESS_DIR)
    model = ScriptedModel(reference_writes(tmp_path) + [step("run_tests"), step("to_plan", reason="x")])
    out = run_item(store, model, item, ws, PROVE_CFG)
    shown = results(store, out.run_id)[-2]  # the run_tests result as the step history keeps it
    assert shown.startswith("exit 1\n") and "chars cut" in shown.split("\n\nproofs `")[0], "the non-unittest dump is clipped"
    assert f"proofs `{PROOF_CMD}`: exit 0\n1 tests ran, all passed" in shown
    assert "60 tests ran, 60 failed:" in shown and f"- … and {60 - MAX_LISTED} more failing tests" in shown, (
        "D-083: the model must see which proofs failed and why; a clipped dump hid every proof verdict"
    )
    assert '- FAIL test_r000_rule (tests_regress.test_R.EarlierRules) "An earlier item\'s rule that the current code breaks. (0)": AssertionError: False is not true' in shown
    assert "Traceback" not in shown and len(shown) < 6000, "bounded by construction, so the history never clips it"
    assert model.seen[-1][1]["content"].count("60 tests ran, 60 failed:") == 1, "the digest reaches the next prompt whole"
