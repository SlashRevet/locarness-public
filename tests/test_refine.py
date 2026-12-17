"""REFINE-1 (R-175): the extender's fact sheet and the checks code makes on the model's answer."""
from pathlib import Path

from locarness import refine


def _ws(tmp_path: Path) -> Path:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "tokens.py").write_text('"""Tokenizer."""\ndef tokenize(src: str) -> list:\n    """Split a formula."""\n')
    (tmp_path / "pkg" / "other.py").write_text('def unrelated(x):\n    """Something else."""\n')
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_tokens.py").write_text("def test_numbers():\n    pass\n")
    return tmp_path


def test_the_fact_sheet_puts_the_spec_first_then_what_the_request_names_and_keeps_the_budget(tmp_path):
    ws = _ws(tmp_path)
    facts = refine.fact_sheet(ws, "pkg", "Conventions.", "fix the tokenizer")
    assert facts[0] == refine.Fact("SPEC.md", "Conventions."), "REFINE-1a: the spec comes first"
    assert facts[1].source == "pkg/tokens.py" and "def tokenize(src: str) -> list: Split a formula" in facts[1].text, (
        "REFINE-1a: the module sharing a word with the request comes next, with its header line and docstring")
    assert [f.source for f in refine.fact_sheet(ws, "pkg", "Conventions.", "fix the tokenizer", budget=75)] == [
        "SPEC.md", "pkg/tokens.py"], "at the budget the rest is left out whole, never cut"
    assert [f.source for f in refine.fact_sheet(ws, "pkg", "Conventions.", "fix the tokenizer", budget=60)] == [
        "SPEC.md", "pkg/other.py"], "a fact too long for what is left is skipped whole; a shorter one after it may still fit"


def test_a_fact_whose_source_or_names_do_not_hold_becomes_an_assumption(tmp_path):
    ws = _ws(tmp_path)
    answer = {"request": "fix the tokenizer", "facts": [
        {"text": "`tokenize` splits a formula", "source": "pkg/tokens.py"},
        {"text": "`parse_ref` validates references", "source": "pkg/tokens.py"},
        {"text": "numbers are Decimal", "source": "SPEC.md"}], "readings": [], "assumptions": [], "questions": []}
    checked, problems = refine.check(answer, "fix the tokenizer", ws, {"SPEC.md": "numbers are Decimal"})
    assert [f["text"] for f in checked["facts"]] == ["`tokenize` splits a formula", "numbers are Decimal"], (
        "REFINE-1b: a fact naming something its source does not contain is not kept as a fact")
    assert "parse_ref" in checked["assumptions"][0]["text"] and problems == ["1 facts did not hold and became assumptions"]
    assert refine.check({**answer, "request": "fix it"}, "fix the tokenizer", ws)[1][0] == "the request was not kept verbatim"
