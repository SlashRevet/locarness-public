"""PROVE-1 proofs (D-064): the proof files' shape and the status parser `bench.check` relies on.
The soundness check itself (fail on the start state, pass on the reference) runs in `bench.check`, as does
the D-082 check that every regression set is green on its start state (both need the sandbox)."""
import ast
from dataclasses import replace
from pathlib import Path

from bench.kit import Project
from bench.proofs import check_supersessions, goals, install, install_regression_proofs, proof_file, superseded
from locarness.proofs import REGRESS_DIR, STATUS

VERBOSE = """test_g1_examples (tests_proof.test_E06.ProveE06.test_g1_examples)
parse_ref and ref_name are 0-based. ... ok
test_g3_invalid (tests_proof.test_E06.ProveE06.test_g3_invalid)
Anything else raises. ... 
  test_g3_invalid (tests_proof.test_E06.ProveE06.test_g3_invalid) (bad='A0') ... FAIL
test_plain (tests_proof.test_E06.ProveE06.test_plain) ... ERROR
"""


def test_status_parser_handles_docstring_lines_and_subtests():
    found = {m[0]: m[1] for m in STATUS.findall(VERBOSE)}
    assert found == {"test_g1_examples": "ok", "test_plain": "ERROR"}, (
        "a method with a docstring reports on the next line; a subtest failure leaves the method without an 'ok'"
    )


def test_every_probe_item_has_a_proof_file_with_goal_docstrings():
    project = Project()
    probes = list(project.items)  # since 2026-10-06 every item has a proof file (probe and regression sets)
    assert probes and all(proof_file(project, it) for it in probes)
    for it in probes:
        path = proof_file(project, it)
        names = goals(path)
        text = path.read_text()
        assert names and all(n.startswith("test_g") for n in names), it.id
        assert text.count('"""') >= 2 * (len(names) + 1), f"{it.id}: every goal carries its request sentence as a docstring"


# -- D-082: supersession, declared per item, applied to the regression proofs ------------------------------
DROPPED = "test_g4_other_characters_raise"  # E01's rule that E13's `&` operator overrides


def test_install_drops_a_named_goal_and_keeps_every_other_line_verbatim(tmp_path):
    project = Project()
    path = proof_file(project, project.by_id["E01"])
    install(path, tmp_path, REGRESS_DIR, drop=frozenset({DROPPED}))
    installed = tmp_path / REGRESS_DIR / "test_E01.py"
    assert goals(installed) == [g for g in goals(path) if g != DROPPED] and DROPPED not in installed.read_text()
    fn = next(f for c in ast.parse(path.read_text()).body if isinstance(c, ast.ClassDef) for f in c.body
              if isinstance(f, ast.FunctionDef) and f.name == DROPPED)
    src, out = path.read_text().splitlines(), installed.read_text().splitlines()
    assert out == src[: fn.lineno - 1] + src[fn.end_lineno:], "only the dropped method's lines go; the rest is verbatim"


def test_supersession_is_declared_in_items_toml_and_applied_from_the_superseding_item_on(tmp_path):
    project = Project()
    assert superseded(project, project.by_id["E12"]) == {}
    assert superseded(project, project.by_id["E13"]) == {"E01": frozenset({DROPPED})}, (
        "D-082: E13 makes `&` an operator, so E01's 'any other character raises' is superseded from E13 on"
    )
    for item, present in (("E12", True), ("E13", False), ("E19", False)):
        ws = tmp_path / item
        ws.mkdir()
        install_regression_proofs(project, project.by_id[item], ws)
        assert (DROPPED in goals(ws / REGRESS_DIR / "test_E01.py")) is present, (
            f"D-082: a superseded goal must be left out of the regression proofs from the superseding item on ({item})"
        )


def test_check_supersessions_names_bad_declarations():
    project = Project()
    assert check_supersessions(project) == []
    bad = replace(project.by_id["E13"], supersedes=("E14:test_g4_abs", "E01:test_nope", "E05:test_g3_zero_forms"))
    project.items = [bad if it.id == "E13" else it for it in project.items]
    problems = check_supersessions(project)
    assert len(problems) == 2, problems
    assert "E14:test_g4_abs" in problems[0] and "not an earlier item" in problems[0], "a later item cannot be superseded"
    assert "E01:test_nope" in problems[1] and "no goal test_nope" in problems[1], "the goal must exist in the earlier proof file"
