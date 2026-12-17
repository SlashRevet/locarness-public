"""D-207 (R-742, R-745): the slicer scored against what the reference changes, on all 20 items, pinned."""
from bench.kit import Project
from bench.reach import all_reaches, reference_changes, totals

PROJECT = Project()
COVERED = ["E02", "E03", "E05", "E06", "E10", "E15", "E18", "E19", "E20"]


def test_the_reference_changes_are_the_files_under_the_code_roots_that_differ_or_are_new_between_two_stages():
    assert reference_changes(PROJECT, PROJECT.by_id["E15"], ["sheet"]) == {"sheet/ast.py", "sheet/parser.py", "sheet/tokens.py"}, (
        "SLICE-score-ref: E15's reference changes the AST, the parser and the tokenizer")
    assert reference_changes(PROJECT, PROJECT.by_id["E02"], ["sheet"]) == {"sheet/ast.py", "sheet/parser.py"}, (
        "SLICE-score-ref: files the item creates count, `__init__.py` does not")


def test_the_slicer_covers_nine_of_twenty_items_with_twelve_files_missing_and_sixteen_extra():
    reaches = all_reaches(PROJECT)
    covered, missing, extra = totals(reaches)
    assert len(reaches) == 20 and covered == COVERED, (
        f"SLICE-score: the items whose changed files are all inside the write roots are {COVERED} (before D-207: E10, E15, E18, E19, E20); got {covered}")
    assert (missing, extra) == (12, 16), "SLICE-score-files: 12 changed files outside the roots and 16 roots the reference leaves alone (before D-207: 22 and 25)"
    by_item = {r.item: r for r in reaches}
    assert by_item["E09"].missing == ("sheet/evaluate.py", "sheet/functions.py") and len(by_item["E09"].slices) == 3, (
        "the entry-point class stays open: E09's third slice has calc.py and sheet.py and misses evaluate.py and the new functions.py")
