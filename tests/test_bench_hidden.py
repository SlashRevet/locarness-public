"""D-214 (R-802, commit 1): the benchmark scores with its hidden tests when this repository has them and says so when it does not
(the public tree never has them). With the folder present every result and printed line is what it always was."""
import shutil
import subprocess

import pytest

from bench.bars import fully_right
from bench.kit import HIDDEN_ABSENT, Project, hidden_text
from locarness.sandbox import CmdResult

OUTPUT = ("test_a (tests_hidden.test_e01_tokens_hidden.TestTokens.test_a) ... ok\n"
          "test_b (tests_hidden.test_e01_tokens_hidden.TestTokens.test_b) ... FAIL\n")


def without_hidden(tmp_path):
    root = tmp_path / "spreadsheet"
    shutil.copytree(Project().root, root, ignore=shutil.ignore_patterns("tests_hidden"))
    project = Project()
    project.root = root
    return project


def no_sandbox(*a, **k):
    raise AssertionError("the sandbox was run: there is nothing to run without hidden tests")


def test_without_a_hidden_tests_folder_the_score_has_no_counts_and_says_why_and_runs_nothing(tmp_path, monkeypatch):
    project = without_hidden(tmp_path)
    monkeypatch.setattr("bench.kit.run_in_sandbox", no_sandbox)
    score = project.score(project.by_id["E01"], tmp_path / "ws", tmp_path / "scratch")
    assert score == {"hidden_total": None, "hidden_passed": None, "regressions": [], "timed_out": False, "crashed": False, "output_tail": "",
                     "hidden_note": HIDDEN_ABSENT}, "HIDDEN-absent: no folder: None counts, no regressions, a plain sentence, no sandbox run"
    assert "not part of this repository" in HIDDEN_ABSENT and "fully right" in HIDDEN_ABSENT, "HIDDEN-absent: the sentence says the hidden tests are not here and nothing is fully right"
    assert not project.has_hidden_tests, "HIDDEN-absent: the copy has no tests_hidden/ folder"


def test_a_printed_line_says_the_hidden_tests_are_absent_and_no_entry_without_them_is_fully_right():
    assert hidden_text({"hidden_passed": 9, "hidden_total": 9}) == "hidden 9/9", "HIDDEN-print-present: with counts the line is the one it always was"
    assert hidden_text({"hidden_passed": 3, "hidden_total": 9}) == "hidden 3/9"
    assert hidden_text({"hidden_passed": None, "hidden_total": None}) == "hidden tests: not part of this repository", "HIDDEN-print-absent: without counts the line says so"
    entry = {"end_reason": "accepted", "hidden_passed": None, "hidden_total": None, "regressions": []}
    assert fully_right(entry) is False, "HIDDEN-fully-right: None == None must not make a run fully right"
    assert fully_right({**entry, "hidden_passed": 9, "hidden_total": 9}) is True and fully_right({**entry, "hidden_passed": 8, "hidden_total": 9}) is False, (
        "HIDDEN-fully-right: with counts the bar is what it always was")


@pytest.mark.needs_hidden_tests
def test_with_the_folder_present_the_score_is_exactly_what_it_always_was(monkeypatch, tmp_path):
    project = Project()
    assert project.has_hidden_tests
    seen = []
    monkeypatch.setattr("bench.kit.run_in_sandbox", lambda cmd, ws, **kw: seen.append((cmd, sorted(p.name for p in (ws / "tests_hidden").iterdir()))) or CmdResult(1, OUTPUT, 0.1, False))
    ws = tmp_path / "ws"
    ws.mkdir()
    score = project.score(project.by_id["E01"], ws, tmp_path / "scratch")
    assert list(score) == ["hidden_total", "hidden_passed", "regressions", "timed_out", "crashed", "output_tail"], (
        "HIDDEN-present: the score has the keys it always had, in that order, and no note")
    assert (score["hidden_passed"], score["regressions"], score["timed_out"], score["crashed"], score["output_tail"]) == (1, [], False, False, OUTPUT), (
        "HIDDEN-present: the counts are read from the run as before")
    assert score["hidden_total"] > 0 and seen[0][0] == "python3 -m unittest discover -s tests_hidden -t . -v" and "test_e01_tokens_hidden.py" in seen[0][1], (
        "HIDDEN-present: the hidden tests of the item are copied in and run with the same command")


def test_the_self_check_of_a_tree_without_hidden_tests_runs_the_visible_tests_only(tmp_path, monkeypatch):
    project = without_hidden(tmp_path)
    ran = []
    monkeypatch.setattr("bench.kit.run_in_sandbox", lambda cmd, ws, **kw: ran.append(cmd) or CmdResult(0, "", 0.0, False))
    assert project.check_reference(tmp_path / "work") == [], "HIDDEN-check: the visible tests passing on every reference stage is a sound kit without hidden tests"
    assert set(ran) == {"python3 -m unittest discover -s tests -t ."} and len(ran) == len(project.items), "HIDDEN-check: one visible run per item, no hidden run"
    monkeypatch.setattr("bench.kit.run_in_sandbox", lambda cmd, ws, **kw: CmdResult(1, "boom", 0.0, False))
    assert project.check_reference(tmp_path / "work2")[0].startswith("E01: visible tests fail on the reference"), "HIDDEN-check: a failing visible test is still a problem"
