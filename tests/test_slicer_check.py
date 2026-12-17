"""D-203 step 4: the offline comparison of a generated split against the hand cut, the criterion's four points."""
from dataclasses import replace

from bench.kit import Project
from bench.proofs import proof_file
from locarness.slicer import SliceSpec, Split
from locarness.slicer_check import compare, generate, same_slice, visible_names
from locarness.slicer_split import Record, read_records

PROJECT = Project()
SPLITS = PROJECT.root / "splits"


def e15(tmp_path):
    ws = tmp_path / "ws"
    PROJECT.make_workspace(PROJECT.by_id["E15"], ws)
    return ws, proof_file(PROJECT, PROJECT.by_id["E15"])


def records(name):
    return read_records((SPLITS / f"{name}.toml").read_text())[1]


def verdicts(points):
    return [p.met for p in points]


def predicted_shape():
    """D-203's prediction: g2 inside E15b, so E15b's roots add sheet/sheet.py. The slicer cut it so once R-709's rule joined g2."""
    return records("E15-gen")


def first_form_shape():
    """The first form's cut (before R-709): g2 alone as a third slice, E15b with g1 and g3 only."""
    a, b = records("E15-gen")
    g1, g2, g3 = b.goals
    return [a, replace(b, goals=(g1, g3), write_roots=("sheet/ast.py", "sheet/parser.py")),
            replace(b, id="E15c", goals=(g2,), write_roots=("sheet/sheet.py",), background="")]


def test_the_committed_generated_files_are_what_the_slicer_writes(tmp_path):
    for item in ("E15", "E09"):
        parent = PROJECT.by_id[item]
        ws = tmp_path / item
        PROJECT.make_workspace(parent, ws)
        _, text = generate(ws, proof_file(PROJECT, parent), item, parent.title, parent.visible, records(item), ["sheet"])
        assert text == (SPLITS / f"{item}-gen.toml").read_text(), f"SLICECHECK-fresh: {item}-gen.toml is stale; run spikes.slicer_compare --item {item}"


def test_slices_are_the_same_by_goals_when_the_hand_cut_has_them_else_by_a_shared_file():
    hand_goals = Record("H", "", "t.py", "", ("a.py",), ("g1", "g2"), "")
    assert not same_slice(Record("G", "", "t.py", "", ("a.py",), ("g1",), ""), hand_goals), "SLICECHECK-same: goal sets must be equal"
    assert same_slice(Record("G", "", "t.py", "", ("z.py",), ("g2", "g1"), ""), hand_goals)
    no_goals = Record("H", "", "t.py", "Change only `a.py`.", (), (), "")
    assert same_slice(Record("G", "", "t.py", "", ("a.py", "b.py"), ("g1",), ""), no_goals) and not same_slice(Record("G", "", "t.py", "", ("b.py",), (), ""), no_goals)


def test_a_generated_slice_takes_the_visible_test_of_the_hand_cut_slice_sharing_its_goals_else_the_parents():
    mk = lambda i, goals, roots: SliceSpec(i, "", goals, (), roots, (), ())  # noqa: E731
    hand = records("E15")
    split = Split("E15", (mk("a", ("test_g4_token_keeps_dollars_other_shapes_still_raise",), ("x.py",)), mk("b", ("test_g2_evaluates_like_plain",), ("y.py",)),
                          mk("c", ("none",), ("zzz.py",))), (), ())
    assert visible_names(split, hand, "parent.py") == {"a": "test_e15a_tokens.py", "b": "test_e15_absolute_refs.py", "c": "parent.py"}, (
        "SLICECHECK-visible: the hand-cut slice sharing the most goals, else the parent's own test")


def test_e15_as_the_slicer_cuts_it_meets_all_four_points_and_the_first_forms_cut_met_only_the_path_point(tmp_path):
    ws, proof = e15(tmp_path)
    points = compare("E15", records("E15-gen"), records("E15"), ws, proof, ["sheet"])
    assert [p.n for p in points] == [1, 2, 3, 4] and verdicts(points) == [True, True, True, True], (
        "SLICECHECK-points: the cut with g2 in E15b meets the four points")
    first = compare("E15", first_form_shape(), records("E15"), ws, proof, ["sheet"])
    assert verdicts(first) == [False, False, False, True] and any("generated 3, hand cut 2" in d for d in first[0].details), (
        "SLICECHECK-points: three slices against two (g2 its own), so the matched-slice points fail; the path lines are there")


def test_e09_has_nothing_to_compare_for_contracts_and_the_cut_misses_the_slices(tmp_path):
    parent = PROJECT.by_id["E09"]
    ws = tmp_path / "ws"
    PROJECT.make_workspace(parent, ws)
    points = compare("E09", records("E09-gen"), records("E09"), ws, proof_file(PROJECT, parent), ["sheet"])
    assert verdicts(points) == [False, False, None, True], "SLICECHECK-points: E09's hand cut names no contract, so point 3 is not scored"
    assert any("sheet/functions.py" in d and "missing" in d for d in points[1].details), "the file the start state lacks is named as missing"


def test_the_shape_d203_predicted_meets_all_four_points_and_names_the_extra_file(tmp_path):
    ws, proof = e15(tmp_path)
    points = compare("E15", predicted_shape(), records("E15"), ws, proof, ["sheet"])
    assert verdicts(points) == [True, True, True, True], "SLICECHECK-positive: the instrument can say MET, for D-203's predicted shape"
    assert any("superset, extra ['sheet/sheet.py']" in d for d in points[1].details)


def test_a_missing_root_a_missing_contract_and_an_extra_slice_each_fail_their_point(tmp_path):
    ws, proof = e15(tmp_path)
    good = predicted_shape()
    missing_root = [good[0], replace(good[1], write_roots=("sheet/ast.py", "sheet/sheet.py"))]
    assert compare("E15", missing_root, records("E15"), ws, proof, ["sheet"])[1].met is False, "SLICECHECK-roots: a hand-cut root missing from the matched slice fails point 2"
    no_contract = [good[0], replace(good[1], background="\n".join(l for l in good[1].background.splitlines() if "parse_ref" not in l))]
    assert compare("E15", no_contract, records("E15"), ws, proof, ["sheet"])[2].met is False, "SLICECHECK-contract: a matched slice without the contract line fails point 3"
    extra = [*good, replace(good[0], id="E15x")]
    assert compare("E15", extra, records("E15"), ws, proof, ["sheet"])[0].met is False, "SLICECHECK-count: the same first slices plus one more are not the same slices"


def test_a_path_line_that_draws_a_conclusion_or_a_stale_hand_cut_note_fails_loudly(tmp_path):
    ws, proof = e15(tmp_path)
    good = predicted_shape()
    said = good[1].background.replace("only under `tok.kind == 'REF'`.", "only under `tok.kind == 'REF'`, so a `$` never gets here.", 1)
    assert compare("E15", [good[0], replace(good[1], background=said)], records("E15"), ws, proof, ["sheet"])[3].met is False, (
        "SLICECHECK-form: a path line is a code fact in one form; anything beyond it fails point 4")
    stale = [records("E15")[0], replace(records("E15")[1], background="nothing named")]
    try:
        compare("E15", good, stale, ws, proof, ["sheet"])
        raised = False
    except ValueError:
        raised = True
    assert raised, "SLICECHECK-stale: a hand cut that no longer names its contract must stop the comparison, not pass it"
