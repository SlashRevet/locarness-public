"""D-217: a goal as a question record, the test and the sentence rendered from it (`locarness/goalq/`)."""
import ast
import subprocess
import sys
from dataclasses import replace

import pytest

from locarness.goalq import check, parse, render, render_for
from locarness.goalq.kinds import KINDS
from locarness.goalq.styles import PYTHON_STYLE, RUST_STYLE
from locarness.lang import PYTHON, RUST
from locarness.proofs import goals_of, parse_statuses

ALL_KINDS = """
uses = ["calc"]
[[value]]
name = "BASE"
type = "i32"
expr = "10"

[[goal]]
id = "g1"
name = "adds"
kind = "answer"
subject = "calc::add"
given = "two and three"
call = "calc::add(2, 3)"
[[goal.expect]]
actual = "result"
equals = "5"
say = "five"

[[goal]]
id = "g2"
name = "state"
kind = "does"
subject = "calc::bump"
given = "a counter at 1"
steps = ["let mut c = 1", "calc::bump(&mut c)"]
[[goal.expect]]
actual = "c"
equals = "2"
say = "the counter is 2"

[[goal]]
id = "g3"
name = "arrives"
kind = "reach"
subject = "calc::parse"
consumer = "calc::show"
given = "the text 7"
steps = ["let v = calc::parse(\\"7\\")"]
call = "calc::show(v)"
[[goal.expect]]
actual = "result.contains(\\"7\\")"
equals = "true"
say = "shows 7"
msg = "shown: {result} and \\"quoted\\""

[[goal]]
id = "g4"
name = "still"
kind = "keeps"
subject = "calc::sub"
given = "five minus two"
call = "calc::sub(5, 2)"
[[goal.expect]]
actual = "result"
equals = "3"
"""


PY_KINDS = (ALL_KINDS.replace('uses = ["calc"]', 'uses = ["import calc"]').replace("calc::", "calc.").replace('"i32"', '"int"')
            .replace('steps = ["let mut c = 1", "calc.bump(&mut c)"]', 'steps = ["c = [1]", "calc.bump(c)"]').replace('actual = "c"', 'actual = "c[0]"')
            .replace('steps = ["let v = calc.parse(\\"7\\")"]', 'steps = ["v = calc.parse(\\"7\\")"]').replace('actual = "result.contains(\\"7\\")"\nequals = "true"', 'actual = "\\"7\\" in result"\nequals = "True"'))


def qf(text=ALL_KINDS):
    return parse(text, "t")


def test_a_valid_file_has_nothing_to_report_and_each_kind_is_a_unit_behind_one_interface():
    assert check(qf()) == [] and list(KINDS) == ["answer", "does", "reach", "keeps"], "GOALQ-kinds: four kinds, one unit each"
    assert [k.red_on_start for k in KINDS.values()] == [True, True, True, False], "GOALQ-keeps: only keeps is exempt from red on the start state (R-529)"


def test_the_check_refuses_an_unknown_kind_a_missing_subject_and_an_expectation_without_a_value():
    base = qf()
    bad_kind = replace(base, questions=(replace(base.questions[0], kind="wish"),))
    assert any("goal g1, `kind`: unknown kind 'wish'" in p for p in check(bad_kind)), "GOALQ-check-kind: an unknown kind is refused"
    no_subject = replace(base, questions=(replace(base.questions[0], subject="  "),))
    assert any("goal g1, `subject`: empty" in p for p in check(no_subject)), "GOALQ-check-subject: a goal without a subject is refused"
    q = base.questions[0]
    from locarness.goalq import Expect
    for e, field in ((Expect(actual="result"), "`equals` is empty"), (Expect(equals="5"), "`actual` is empty"), (Expect(), "`actual` and `equals` are empty")):
        problems = check(replace(base, questions=(replace(q, expect=(e,)),)))
        assert any(f"goal g1, expectation 1: {field}" in p for p in problems), f"GOALQ-check-value: an expectation without both its parts is refused, naming the goal, the field and the state: {e}"
    assert any("goal g1, `expect`: nothing is expected" in p for p in check(replace(base, questions=(replace(q, expect=()),)))), "GOALQ-check-value: and a goal that expects nothing"
    reach = base.questions[2]
    assert any("goal g3, `consumer` is empty" in p for p in check(replace(base, questions=(replace(reach, consumer=""),)))), "GOALQ-check-kind-needs: a reach names its consumer"
    assert any("goal g1, `id`: used twice" in p for p in check(replace(base, questions=(q, q)))), "a repeated id is refused"
    with pytest.raises(ValueError, match="unknown field"):
        parse('[[goal]]\nid = "g1"\nkindd = "answer"\n')
    with pytest.raises(ValueError, match="cannot be rendered"):
        render(bad_kind, RUST_STYLE)


@pytest.mark.parametrize("style, lang, text", [(RUST_STYLE, RUST, ALL_KINDS), (PYTHON_STYLE, PYTHON, PY_KINDS)], ids=["rust", "python"])
def test_each_kind_renders_for_each_language_and_the_language_carries_its_style(style, lang, text):
    assert lang.test_style is style, "GOALQ-lang: the style is a unit of lang.Language"
    out = render_for(qf(text), lang)
    assert list(out.sentences) == ["g1_adds", "g2_state", "g3_arrives", "g4_still"] and out.exempt == ("g4_still",), (
        "GOALQ-render: one test and one sentence per record, in the file's order; keeps is exempt")
    assert out.sentences["g1_adds"] == "`add` (answer) — situation: two and three — expected: five", "GOALQ-frame: a lead naming subject and kind, the situation, the expectation"
    assert out.sentences["g2_state"] == "`bump` (does) — situation: a counter at 1 — expected: the counter is 2"
    assert out.sentences["g3_arrives"] == "`parse` (reach: `show`) — situation: the text 7 — expected: shows 7"
    assert out.sentences["g4_still"] == "`sub` (keeps) — situation: five minus two — expected: result == 3", "GOALQ-frame: a goal without a phrase says its expression whole"
    if style is PYTHON_STYLE:
        ast.parse(out.text)
        assert "self.assertEqual(result, 5)" in out.text and 'self.assertEqual("7" in result, True, msg="shown: {result} and \\"quoted\\"")' in out.text and "BASE = 10" in out.text
    else:
        assert "const BASE: i32 = 10;" in out.text and "assert_eq!(result, 5);" in out.text and 'assert_eq!(result.contains("7"), true, "{}", "shown: {result} and \\"quoted\\"");' in out.text
        assert "let mut c = 1;" in out.text and "    calc::bump(&mut c);" in out.text and "use calc;" in out.text, "GOALQ-statements: a statement gets its `;`"
    assert (":= " not in out.text) and "BASE" in out.text
    from locarness.goalq.styles import statement
    assert statement("let i = Issue { id: 1 }") == "let i = Issue { id: 1 };" and statement("for _ in 0..3 { f(); }") == "for _ in 0..3 { f(); }", (
        "GOALQ-statements: a `let` ends with `;` even when its value is a struct literal, a block statement takes none")


@pytest.mark.parametrize("lang, suffix, text", [(RUST, ".rs", ALL_KINDS), (PYTHON, ".py", PY_KINDS)], ids=["rust", "python"])
def test_the_rendered_file_is_a_proof_file_goals_of_reads_back_as_the_same_goals(tmp_path, lang, suffix, text):
    out = render_for(qf(text), lang)
    path = tmp_path / f"goals{suffix}"
    path.write_text(out.text)
    read = goals_of(path)
    expected = [("g1_adds" if lang is RUST else "test_g1_adds"), "g2_state", "g3_arrives", "g4_still"]
    names = [g.name for g in read]
    assert [n.removeprefix("test_") for n in names] == [n.removeprefix("test_") for n in expected] and len(read) == 4, f"GOALQ-roundtrip: one goal per record: {names}"
    assert {g.name.removeprefix("test_"): g.sentence for g in read} == out.sentences, "GOALQ-roundtrip: the sentences come back as rendered"


def test_a_sentence_is_one_line_and_a_docstring_survives_quotes(tmp_path):
    text = PY_KINDS.replace('given = "two and three"', 'given = """two\nand "three" and \\"\\"\\" more"""')
    out = render(parse(text.replace('say = "five"', 'say = """five\nand more"""')), PYTHON_STYLE)
    ast.parse(out.text)
    assert "\n" not in out.sentences["g1_adds"] and "five and more" in out.sentences["g1_adds"], "GOALQ-sentence: a sentence is one line"
    two = PY_KINDS.replace('say = "five"', 'say = "five"\n[[goal.expect]]\nactual = "result - 1"\nequals = "4"\nsay = "four less one"', 1)
    assert render(parse(two), PYTHON_STYLE).sentences["g1_adds"].endswith("expected: (1) five (2) four less one"), "GOALQ-frame-parts: each expectation is its own numbered part"


PYTHON_GOAL = """
uses = ["import calc"]
[[goal]]
id = "g1"
name = "adds"
kind = "answer"
subject = "calc.add"
given = "two and three"
call = "calc.add(2, 3)"
[[goal.expect]]
actual = "result"
equals = "{expected}"
say = "five"
"""


def run_goals(tmp_path, goals_text, source):
    (tmp_path / "calc.py").write_text(source)
    (tmp_path / "tests_proof").mkdir(exist_ok=True)
    (tmp_path / "tests_proof" / "__init__.py").write_text("")  # as the benchmark installs a proof folder
    (tmp_path / "tests_proof" / "test_calc.py").write_text(render(parse(goals_text), PYTHON_STYLE).text)
    p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests_proof", "-t", ".", "-v"], cwd=tmp_path, capture_output=True, text=True)
    return p.returncode, parse_statuses(p.stdout + p.stderr)


def test_a_rendered_python_test_is_red_on_a_start_state_green_on_the_change_and_a_changed_value_changes_it(tmp_path):
    good = PYTHON_GOAL.format(expected="5")
    assert run_goals(tmp_path, good, "def add(a, b):\n    return a - b\n") == (1, {"test_g1_adds": "FAIL"}), "GOALQ-red: red on the start state"
    assert run_goals(tmp_path, good, "def add(a, b):\n    return a + b\n") == (0, {"test_g1_adds": "ok"}), "GOALQ-green: green on the change"
    assert run_goals(tmp_path, PYTHON_GOAL.format(expected="6"), "def add(a, b):\n    return a + b\n")[0] == 1, (
        "GOALQ-value: a changed value changes the test: the right change is now red")


def test_the_31_rust_project_records_check_clean_and_render_to_31_goals_that_goals_of_reads_back(tmp_path):
    from pathlib import Path
    folder = Path(__file__).parent / "fixtures" / "goal_questions" / "rust_project"
    counts = {"L1": 3, "L2": 3, "L3": 4, "L4": 3, "L5": 3, "L7": 5, "L8": 5, "L9a": 4, "L9b": 1}
    total = 0
    for item, n in counts.items():
        from locarness.goalq import load
        qf = load(folder / f"{item}.toml")
        assert check(qf) == [] and len(qf.questions) == n, f"GOALQ-fixtures: {item} holds {n} records and each can be rendered"
        out = render_for(qf, RUST)
        path = tmp_path / f"goals_{item}.rs"
        path.write_text(out.text)
        read = goals_of(path)
        assert [g.name for g in read] == [q.test_name for q in qf.questions] and {g.name: g.sentence for g in read} == out.sentences, f"GOALQ-fixtures: {item} reads back"
        total += len(read)
    assert total == 31, "GOALQ-fixtures: the proof's input is the 31 hand-written goals"


GOLDEN_TESTS = {  # sha256 of each RustProject item's rendered file without its `///` sentence lines (D-217, R-873). RENEWED ON PURPOSE for L4, L5, L7 and L9a (R-876 fix 1):
    # their `holds` goals became `actual` with `equals` true, so `assert!(c)` is now `assert_eq!(c, true)`; L1, L2, L3 and L9b are the hashes they had before.
    # RENEWED AGAIN ON PURPOSE for L5, L7 and L8 (R-880 fix 3): `msg` is words, so the style writes `"{}", "the words"` where the hand records had code (`"status: {}", s.status`)
    "L1": "be34cae72844e5b30905ae43a2e8ecbd31f52be29a4eb2aa2a158c0fd4a5080f", "L2": "b5a44fc78d22a113f9e796cd309fe15acf9400bed9d2f4fcf39e66f1431c3bd4",
    "L3": "a80fdb7f82f7f2b80872727190face1ed784faa3a774a0b21f0f11b412d7e0f2", "L4": "c979714de88e9d80730c87946dd238e3b01274aa8cca32460316905758421721",
    "L5": "36f9f371a13570e5d1a208d5b5ddb9c52b87841789f03e20cd0dd77900269905", "L7": "aa6edce381e6693e7f52a963570362eea49c90e3164054c7267136159913142a",
    "L8": "b41b468c5dc5d1b49d2bcc9f9d4ad6e2c9f6747187fa70d41ed376fa24b5313e", "L9a": "5b954955aeff82515e0224785a9f38d41110a1ee46d258c08ffeb3e1ee16c74f",
    "L9b": "076ceb95df654986f45fb556e9e7a3a77771ddafbb8f18eb661365e217406e7d",
}


def test_a_frame_change_leaves_the_test_text_of_the_31_records_byte_identical():
    import hashlib
    from pathlib import Path
    from locarness.goalq import load
    folder = Path(__file__).parent / "fixtures" / "goal_questions" / "rust_project"
    for item, golden in GOLDEN_TESTS.items():
        text = render_for(load(folder / f"{item}.toml"), RUST).text
        body = "\n".join(l for l in text.split("\n") if not l.lstrip().startswith("///"))
        assert hashlib.sha256(body.encode()).hexdigest() == golden, f"GOALQ-frame-tests: the test text of {item} is what it was before the frames changed (only `///` lines differ)"
