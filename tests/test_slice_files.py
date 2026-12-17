"""D-208 (R-746, R-749…R-751): the planner names each slice's files; code judges the names, asks again once, and the facts follow."""
import json
import textwrap
from pathlib import Path

from bench.kit import Project
from bench.proofs import proof_file
from bench.reach import all_reaches, totals
from locarness.brief_writer import python_files
from locarness.llm import Completion
from locarness.slice_files import (FIRST_TOKENS, SECOND_TOKENS, SYSTEM, arity_files, decide, files_messages, final_roots, judge_names,
                                   name_files, read_files, roots_note)
from locarness.slicer import SliceSpec, Split, plan_split, split_with_roots
from locarness.store import Store

PROJECT = Project()
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "name_files_replies.json").read_text())


def spec(id_, roots, signal=False, goals=("g",)):
    return SliceSpec(id_, f"T: {', '.join(roots)}", goals, ("a goal sentence",), tuple(roots), (), (), signal)


SPLIT = Split("T", (spec("Ta", ("pkg/a.py",)), spec("Tb", ("pkg/b.py",), signal=True)), (), ())
CODE = {"pkg/__init__.py": "", "pkg/a.py": "def fa():\n    return 1\n", "pkg/b.py": "def fb():\n    return 2\n", "pkg/c.py": "def fc():\n    return 3\n",
        "pkg/refs.py": "def parse(s):\n    return 1, 2\n"}


def block(slice_id, *names):
    return f"FILES {slice_id}:\n<<<\n" + "\n".join(names) + "\n>>>"


class FakeModel:
    label = "fake"

    def __init__(self, *replies: str):
        self.replies, self.calls = list(replies), []

    def complete(self, messages, schema=None, *, schema_name="action", max_tokens=4096, temperature=0.2, sampling=None):
        assert self.replies, "FILES-second-once: the model was called more often than the test scripted"
        self.calls.append({"messages": json.loads(json.dumps(messages)), "schema": schema, "max_tokens": max_tokens, "temperature": temperature})
        return Completion(self.replies.pop(0), None, "reasoning-" + str(len(self.calls)), 10, 5, 0.1, "stop")


def run(tmp_path, *replies):
    tmp_path.mkdir(parents=True, exist_ok=True)
    model, store = FakeModel(*replies), Store(tmp_path / "s.db")
    return model, store, name_files(model, store, "T", "do it", SPLIT, CODE, ["pkg"])


def test_the_files_call_carries_the_measured_system_text_and_layout(tmp_path):
    ws = tmp_path / "ws"
    PROJECT.make_workspace(PROJECT.by_id["E15"], ws)
    split = plan_split(ws, proof_file(PROJECT, PROJECT.by_id["E15"]), "E15", "Absolute references", ["sheet"])
    system, user = files_messages("T", "the request\n", split, python_files(ws, ["sheet"]))
    assert system["role"] == "system" and system["content"] == SYSTEM and SYSTEM.startswith("You plan work for a smaller coding model.") and SYSTEM.endswith(
        "one file path per line, like sheet/name.py\n>>>"), "FILES-system: the system text is the measured one"
    assert "Name a listed file only if it really must change. Name no file that needs no change." in SYSTEM, "FILES-system: the two sentences that narrow the answer"
    assert user["role"] == "user" and user["content"].startswith(
        "# The task: T\nthe request\n\n# The slices, in order\n## E15a\nFiles the program listed: sheet/tokens.py\nGoals:\n- "), "FILES-layout-slices: the slices with the files code listed"
    assert "\n\n## E15b\nFiles the program listed: sheet/ast.py, sheet/parser.py, sheet/sheet.py\nGoals:\n- " in user["content"]
    assert "\n\n# The code as it is now\n## sheet/__init__.py\n```python\n" in user["content"], "FILES-layout-code: every code file whole in a fenced block"
    assert user["content"].endswith("\n\n# Name the files for: E15a, E15b"), "FILES-layout-last: the last line names the slices to answer for"


def test_the_messages_are_the_measured_ones_on_the_two_items_whose_lengths_are_on_record(tmp_path):
    for item, length in (("E01", 1225), ("E17", 26905)):
        ws = tmp_path / item
        it = PROJECT.by_id[item]
        PROJECT.make_workspace(it, ws)
        split = plan_split(ws, proof_file(PROJECT, it), item, it.title, ["sheet"])
        assert len(files_messages(it.title, it.request, split, python_files(ws, ["sheet"]))[1]["content"]) == length, (
            f"FILES-layout-measured: {item}'s user message is {length} characters, as in EXPERIMENTS pl-name-files")


def test_the_reader_reads_a_slices_block_once_per_path_and_reports_a_missing_one():
    reply = "FILES Ta:\n<<<\npkg/a.py\npkg/a.py\n`pkg/c.py` (new)\nnotes/readme.md\n>>>\nfiles tb:\n<<<\n>>>\n"
    assert read_files(reply, "Ta") == ["pkg/a.py", "pkg/c.py", "notes/readme.md"], "FILES-read-dedupe: each file once, in order, backticks and remarks ignored"
    assert read_files(reply, "Tb") == [], "FILES-read-case: the label is read in any case, an empty block is a block with no names"
    assert read_files(reply, "Tc") is None and read_files("", "Ta") is None, "FILES-read-missing: no block for the slice is None, not an empty list"
    assert read_files("FILES Ta:\n<<<\npkg/a.py", "Ta") is None, "an unclosed block is no block"


def test_a_name_outside_the_code_roots_or_not_python_or_holding_an_arity_contract_is_refused_with_its_reason():
    arity = arity_files(CODE)
    assert arity == {"pkg/refs.py"}, "a file holding a public function with a stated return arity is a contract file"
    valid, refused = judge_names(["pkg/a.py", "pkg/new.py", "other/x.py", "pkg/data.json", "pkg/refs.py"], ["pkg"], arity)
    assert valid == ["pkg/a.py", "pkg/new.py"], "FILES-judge-roots FILES-judge-suffix FILES-judge-arity: an existing file and a new one are valid, nothing else is"
    reasons = dict(refused)
    assert "outside the code roots" in reasons["other/x.py"], "FILES-judge-roots: a path outside the code roots is refused"
    assert reasons["pkg/data.json"] == "not a .py file", "FILES-judge-suffix: a file that is not Python is refused"
    assert "contract" in reasons["pkg/refs.py"], "FILES-judge-arity: a file holding a function with a stated return arity is refused"


def test_a_slice_with_a_change_signal_keeps_code_roots_and_adds_names_one_without_takes_the_names_else_keeps_code_roots():
    signal, plain = spec("Ta", ("pkg/a.py",), signal=True), spec("Tb", ("pkg/b.py",))
    assert final_roots(signal, ["pkg/c.py"]) == ("pkg/a.py", "pkg/c.py"), "FILES-roots-signal: a slice with a change signal keeps code's roots and adds the valid names"
    assert final_roots(plain, ["pkg/c.py"]) == ("pkg/c.py",), "FILES-roots-plain: a slice without one takes the valid names instead of code's roots"
    assert final_roots(plain, []) == ("pkg/b.py",) and final_roots(signal, []) == ("pkg/a.py",), "FILES-roots-fallback: no valid name keeps code's roots"
    out = decide(SPLIT, {"Ta": ["pkg/refs.py"], "Tb": None}, ["pkg"], {"pkg/refs.py"}, False)
    assert [(o.id, o.final, o.named, o.refused[0][0] if o.refused else None) for o in out] == [
        ("Ta", ("pkg/a.py",), ("pkg/refs.py",), "pkg/refs.py"), ("Tb", ("pkg/b.py",), None, None)], (
        "FILES-roots-fallback: a refused name and a missing block both leave code's roots, and the result keeps what was named and refused")


def test_the_second_call_is_made_exactly_when_a_block_is_missing_once_fresh_at_the_wider_cap_and_fills_only_open_slices(tmp_path):
    model, _, results = run(tmp_path, block("Ta", "pkg/a.py") + "\n" + block("Tb", "pkg/c.py"))
    assert len(model.calls) == 1 and not results[0].second_call and model.calls[0]["max_tokens"] == FIRST_TOKENS == 8192, (
        "FILES-second-when FILES-first-cap: every slice has a block, so there is one call, at 8,192 tokens")
    assert [c["schema"] for c in model.calls] == [None] and model.calls[0]["temperature"] == 0, "FILES-first-cap: no schema, temperature 0"
    model, _, results = run(tmp_path / "2", block("Ta", "pkg/c.py"), block("Ta", "pkg/b.py") + "\n" + block("Tb", "pkg/c.py"))
    assert len(model.calls) == 2 and all(r.second_call for r in results), "FILES-second-when: a slice without a block makes one more call"
    assert model.calls[1]["messages"] == model.calls[0]["messages"], "FILES-second-fresh: the same messages, nothing of the first reply"
    assert model.calls[1]["max_tokens"] == SECOND_TOKENS == 16384, "FILES-second-cap: the second call has the wider cap"
    assert [r.named for r in results] == [("pkg/c.py",), ("pkg/c.py",)], "FILES-second-open-only: the second reply serves only the slice the first left open"


def test_a_slice_still_without_a_block_after_the_second_call_keeps_code_roots_and_no_third_call_is_made(tmp_path):
    model, _, results = run(tmp_path, "no blocks at all", block("Ta", "pkg/c.py"))
    assert len(model.calls) == 2, "FILES-second-once: one more call, never two"
    assert [(r.id, r.named, r.final) for r in results] == [("Ta", ("pkg/c.py",), ("pkg/c.py",)), ("Tb", None, ("pkg/b.py",))], (
        "FILES-roots-fallback: the slice with no block keeps code's roots, the other takes the names it was given")


def test_every_call_is_a_plan_mode_files_step_with_its_reasoning_and_the_slices_it_left_open(tmp_path):
    model, store, _ = run(tmp_path, block("Ta", "pkg/a.py"), block("Tb", "pkg/c.py"))
    rows = store.db.execute("SELECT * FROM steps ORDER BY rowid").fetchall()
    assert [(r["mode"], r["action"]) for r in rows] == [("plan", "files")] * 2, "FILES-record-mode: each call is a plan-mode files step"
    assert [r["reasoning"] for r in rows] == ["reasoning-1", "reasoning-2"], "FILES-record-reasoning: the completion's reasoning is kept on the step"
    assert [r["valid"] for r in rows] == [0, 0] and rows[0]["result"] == "no block for: Tb", "FILES-record-result: the step names the slices it left open"
    assert [json.loads(r["prompt"]) for r in rows] == [c["messages"] for c in model.calls] and rows[0]["output"] == block("Ta", "pkg/a.py")
    assert [r["valid"] for r in store.db.execute("SELECT valid FROM steps")] == [0, 0]
    _, whole, _ = run(tmp_path / "w", block("Ta", "pkg/a.py") + "\n" + block("Tb", "pkg/b.py"))
    assert [r["valid"] for r in whole.db.execute("SELECT valid FROM steps")] == [1], "FILES-record-valid: a reply with every block is a valid step"


def test_the_roots_note_names_the_model_and_the_slices_whose_roots_changed(tmp_path):
    _, _, results = run(tmp_path, block("Ta", "pkg/a.py") + "\n" + block("Tb", "pkg/c.py"))
    note = roots_note("m-1", results)
    assert "named by m-1 (D-208" in note and "Roots changed: Tb: pkg/b.py -> pkg/b.py, pkg/c.py" in note and "Ta:" not in note, (
        "FILES-note: the plan file's header names the model and only the slices whose roots changed")


TINY = {
    "pkg/__init__.py": "",
    "pkg/a.py": "from .b import fb\n\n\ndef fa():\n    return fb()\n",
    "pkg/b.py": "class T:\n    def __init__(self, k):\n        self.k = k\n\n\ndef fb():\n    return T(\"K\")\n",
}
TINY_PROOF = '''
    import unittest
    from pkg.a import fa
    from pkg.b import T


    class P(unittest.TestCase):
        def test_g1(self):
            """one"""
            fa()
            T("K")
'''


def test_the_split_with_final_roots_computes_kept_contracts_and_path_lines_from_them_not_from_the_first_list(tmp_path):
    for name, text in TINY.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    (tmp_path / "proof.py").write_text(textwrap.dedent(TINY_PROOF))
    first = plan_split(tmp_path, tmp_path / "proof.py", "T", "Tiny", ["pkg"])
    (a,) = first.slices
    assert a.write_roots == ("pkg/a.py",) and any("fb: defined in pkg/b.py" in k.line for k in a.kept) and a.paths == (), (
        "the first list is a.py alone: fb in b.py is a kept contract and no value of a goal is made inside a.py")
    final = split_with_roots(tmp_path, tmp_path / "proof.py", first, {"Ta": ("pkg/a.py", "pkg/b.py")}, "Tiny", ["pkg"])
    (b,) = final.slices
    assert b.write_roots == ("pkg/a.py", "pkg/b.py") and b.title == "Tiny: pkg/a.py, pkg/b.py" and (b.id, b.goals, b.sentences, b.signal) == (a.id, a.goals, a.sentences, a.signal), (
        "FILES-facts-title: the title and the roots are the final ones, the goals are the split's own")
    assert not any("fb:" in k.line for k in b.kept), "FILES-facts-kept: a file brought into the roots stops being a kept contract's file there"
    assert any(x.startswith("T values are made at pkg/b.py:") for x in b.paths), "FILES-facts-paths: the path lines are read from the final roots"
    two = Split("T", (a, spec("Tz", ("pkg/z.py",), goals=("test_g1",))), (), ())
    both = split_with_roots(tmp_path, tmp_path / "proof.py", two, {"Ta": ("pkg/a.py",), "Tz": ("pkg/b.py",)}, "Tiny", ["pkg"])
    assert not any("fb:" in k.line for k in both.slices[0].kept), "FILES-facts-kept FILES-facts-all: a function is a kept contract only outside EVERY slice's final roots"


def test_the_recorded_replies_reproduce_the_measured_score_with_no_second_try():
    """D-208's fixed criterion: the built reader and rule on the merged slicer's cut give 6 of the eleven items covered, 5 changed files
    outside the roots, 5 roots the reference leaves alone (EXPERIMENTS pl-name-files)."""
    def final(item, split, ws):
        if item.id not in FIXTURE:
            return {s.id: s.write_roots for s in split.slices}
        reply, arity = FIXTURE[item.id]["text"], arity_files(python_files(ws, ["sheet"]))
        return {r.id: r.final for r in decide(split, {s.id: read_files(reply, s.id) for s in split.slices}, ["sheet"], arity, False)}

    reaches = [r for r in all_reaches(PROJECT, final_roots=final) if r.item in FIXTURE]
    covered, missing, extra = totals(reaches)
    assert covered == ["E01", "E04", "E11", "E12", "E13", "E16"] and (missing, extra) == (5, 5), (
        f"FILES-reproduce: the eleven recorded replies cover E01, E04, E11, E12, E13, E16 with 5 missing and 5 unneeded; got {covered}, {missing}, {extra}")
    by = {r.item: r for r in reaches}
    assert by["E04"].slices == (("sheet/errors.py",), ("sheet/evaluate.py",)) and by["E07"].slices == (("sheet/sheet.py",),), (
        "FILES-reproduce: E04's second slice takes evaluate.py instead of code's calc.py; E07's reply was cut at the cap, so a slice without a block keeps code's roots")
    assert [FIXTURE[i]["finish_reason"] for i in ("E07", "E17")] == ["length", "length"] and FIXTURE["E07"]["text"] == "", "the two empty replies were cut at the cap"
