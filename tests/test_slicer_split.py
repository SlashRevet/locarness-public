"""D-203 step 3: the slicer's output is the split schema both readers know, with R-706's limit written in the file."""
import tomllib

from bench.kit import Project
from bench.slices import load_slices
from locarness.slicer import Kept, SliceSpec, Split
from locarness.slicer_split import read_records, render, request_files, request_text

SPLITS = Project().root / "splits"


def spec(**kw):
    base = dict(id="Xa", title="X: a.py", goals=("test_g1",), sentences=("It keeps `$` and a \\ backslash.",), write_roots=("a.py",), kept=(), paths=())
    return SliceSpec(**(base | kw))


def test_a_rendered_split_reads_back_with_quotes_backslashes_and_blocks_intact():
    kept = (Kept("f", "b.py", '- f: defined in b.py · says """ and \\n'),)
    split = Split("X", (spec(kept=kept, paths=('T("A") values are made at a.py:1, under no enclosing `if`.',)),), (), ())
    try:
        parent, (r,) = read_records(render(split, {"Xa": "test_x.py"}))
    except tomllib.TOMLDecodeError as e:
        raise AssertionError(f"SPLITFILE-roundtrip: a block string must survive quotes and backslashes ({e})") from e
    assert parent == "X" and r.visible == "test_x.py" and r.write_roots == ("a.py",) and r.goals == ("test_g1",)
    assert r.request == "Change only `a.py`.\n- It keeps `$` and a \\ backslash.", "SPLITFILE-roundtrip: a block string survives quotes and backslashes"
    assert '- f: defined in b.py · says """ and \\n' in r.background and "- T(\"A\") values are made at a.py:1" in r.background


def test_the_request_names_the_write_roots_then_the_goals_own_sentences():
    assert request_text(spec(write_roots=("a.py",))).startswith("Change only `a.py`.\n"), "SPLITFILE-request: one root"
    assert request_text(spec(write_roots=("a.py", "b.py", "c.py"))).startswith("Change `a.py`, `b.py` and `c.py`.\n")
    assert request_text(spec(write_roots=(), sentences=())) == "The goals of this slice reach no file of the start state."


def test_a_hand_cut_without_write_roots_states_its_files_after_the_opening_verb():
    _, hand = read_records((SPLITS / "E09.toml").read_text())
    assert [request_files(r.request) for r in hand] == [
        ("sheet/tokens.py",), ("sheet/ast.py", "sheet/parser.py"), ("sheet/functions.py",), ("sheet/evaluate.py",)], (
        "SPLITFILE-files: E09's roots are the paths its requests say they change or create, not the ones they only use")
    assert request_files("Use `sheet/ast.py`.") == ()


def test_the_generated_files_load_as_splits_and_carry_the_first_forms_limit():
    assert "THE FIRST FORM'S LIMIT (R-706)" in render(Split("X", (), (), ()), {}), "SPLITFILE-limit: the renderer writes the limit into every file"
    for item, n in (("E15", 2), ("E09", 3)):
        text = (SPLITS / f"{item}-gen.toml").read_text()
        assert "THE FIRST FORM'S LIMIT (R-706)" in text.splitlines()[2], "SPLITFILE-limit: the file says code wrote no acceptance test"
        parent, slices = load_slices(Project(), f"{item}-gen")
        assert parent.id == item and len(slices) == n and all(s.goals and s.write_roots for s in slices), "goals must be in the parent's proof file"
        assert all((SPLITS / "tests" / s.visible).exists() or (Project().root / "tests_visible" / s.visible).exists() for s in slices)
        assert tomllib.loads(text)["parent"] == item
