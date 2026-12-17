"""D-217, the fill step's second round: what a type can do (derive line, public functions) in the prompt, and a name the model invented."""
import json

import pytest

from locarness.fake import ScriptedModel
from locarness.goalq import FillConfig, Stub, fill
from locarness.goalq.checks import CheckResult, Missing, python_missing, python_result, rust_missing, rust_result
from locarness.goalq.definitions import Definitions
from locarness.goalq.names import change_adds, known, name_problems
from locarness.goalq.prompt import FillContext
from locarness.goalq.styles import PYTHON_STYLE

RUST = """#[derive(Debug, Clone,
    PartialEq)]
#[serde(default)]
pub struct Total {
    pub n: u8,
}

impl Total {
    pub fn double(&self) -> u8 {
        self.n * 2
    }

    /// Makes one.
    pub fn new(n: u8) -> Self {
        Total { n }
    }

    fn secret(&self) -> u8 {
        1
    }

    pub(crate) fn crate_only(&self) -> u8 {
        2
    }

    pub fn with_flag(
        mut self,
        flag: bool,
    ) -> Self {
        self
    }

    pub fn zero() -> Self {
        Total { n: 0 }
    }
}

impl std::fmt::Display for Total {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        Ok(())
    }
}
"""
PY = '''class Box:
    size: int

    def area(self) -> int:
        return 1

    def _hidden(self):
        return 0

    @classmethod
    def square(cls, n: int):
        return cls()
'''


def rust_defs(tmp_path, max_methods=40):
    (tmp_path / "t.rs").write_text(RUST)
    return Definitions(tmp_path, {"t.rs"}, "rust", max_methods)


def test_a_rust_type_shows_its_derive_line_and_its_public_functions_constructors_first_and_no_private_one(tmp_path):
    text = rust_defs(tmp_path).type_definition("Total")
    assert text.startswith("// Total\n#[derive(Debug, Clone, PartialEq)]\npub struct Total {"), f"TYPES-derive: the derive line, on one line, above the definition: {text[:80]!r}"
    assert "#[serde(default)]" not in text.split("pub struct")[0], "TYPES-derive: only the derive attribute"
    sigs = text.split("// public functions of Total:\n")[1].split("\n")
    assert sigs[:2] == ["pub fn new(n: u8) -> Self", "pub fn zero() -> Self"], f"TYPES-order: the constructors, in source order, first: {sigs}"
    assert sigs[2] == "pub fn double(&self) -> u8", f"TYPES-order: then the rest in source order: {sigs}"
    assert "pub fn with_flag(\n    mut self,\n    flag: bool,\n) -> Self" in text, "TYPES-methods: a signature over several lines is whole, without its body"
    assert "secret" not in text and "crate_only" not in text and "fmt" not in text, "TYPES-private: a private function, a pub(crate) one and a trait impl's method are not shown"
    assert "self.n * 2" not in text and "Makes one" not in text, "TYPES-methods: signature lines only: no body, no doc comment"


def test_a_cut_list_of_functions_says_how_many_are_not_shown(tmp_path):
    text = rust_defs(tmp_path, max_methods=2).type_definition("Total")
    assert text.endswith("// … (2 more public functions of Total are not shown)"), f"TYPES-cut: the cut names its count: {text[-80:]!r}"
    assert "pub fn zero() -> Self" in text and "pub fn double" not in text, "TYPES-cut: what is cut is the tail of the order"


def test_the_functions_of_a_type_do_not_widen_the_types_the_prompt_defines(tmp_path):
    (tmp_path / "t.rs").write_text(RUST + "\npub struct Other;\nimpl Total {\n    pub fn other(&self) -> Other {\n        Other\n    }\n}\n")
    defs = Definitions(tmp_path, {"t.rs"}, "rust")
    assert defs.related(("Total",))[0] == ("Total",), "TYPES-related: a type named only in a function's signature is not defined one step further"


def test_a_python_class_shows_its_public_methods_constructors_first(tmp_path):
    (tmp_path / "m.py").write_text(PY)
    text = Definitions(tmp_path, {"m.py"}, "python").type_definition("Box")
    assert text.split("# public functions of Box:\n")[1] == "@classmethod\ndef square(cls, n: int):\ndef area(self) -> int:", f"TYPES-python: {text!r}"
    assert "_hidden" not in text.split("# public functions")[1], "TYPES-python: a private method is not listed"


def test_the_names_a_compiler_reports_missing_are_read_by_code_and_a_private_item_is_not_one():
    out = ("error[E0599]: no method named `facet_counts` found for struct `IssueTable` in the current scope\nerror[E0432]: unresolved import `rust_project::a::issue_table::cell_text`\n"
           "error[E0560]: struct `Issue` has no field named `risk`\nerror[E0425]: cannot find function `helper_x` in this scope\nerror[E0603]: function `old` is private\n"
           "error[E0599]: the method `clone` exists for struct `X`, but its trait bounds were not satisfied\nerror: could not compile `rust_project`\n")
    names = (Missing("facet_counts", "", True), Missing("cell_text", "rust_project::a::issue_table::cell_text"), Missing("risk", "", True), Missing("helper_x"))
    assert rust_missing(out) == (*names, Missing("old", "", False, True)), f"NAMES-read: a private item is read as private, not as missing: {rust_missing(out)}"
    assert python_missing("ModuleNotFoundError: No module named 'pkg.calc'\nAttributeError: module 'calc' has no attribute 'scale'\nNameError: name 'zz' is not defined") == (
        Missing("calc", "pkg.calc"), Missing("scale", "", True), Missing("zz")), "NAMES-read: Python's"
    assert rust_result(101, out.replace("error[E0603]: function `old` is private\n", "").replace("error[E0599]: the method `clone` exists for struct `X`, but its trait bounds were not satisfied\n", ""),
                       ("g1_a",)).missing == names, "NAMES-read: the reader hands them to the result"
    assert python_result(1, "ModuleNotFoundError: No module named 'calc'", ("g1_a",)).missing == (Missing("calc"),), "NAMES-read: Python's import error hands its name"


def test_a_name_the_request_or_a_stub_names_is_known_and_any_other_is_invented_by_name():
    stubs = [Stub("g1", "a", "answer", "rust_project::features::issues::issue_table::facet_counts"), Stub("g2", "b", "reach", "x.y.produce", "x.y.Consumer.consume")]
    request = "Add `cell_text(issue)` to the table; `render` is unchanged."
    assert known("cell_text", request, stubs) and not known("cell", request, stubs), "NAMES-known: a whole identifier of the request, not a part of one"
    assert known("facet_counts", request, stubs), "NAMES-known: a path's last segment against a bare name, though the request does not spell it"
    assert known("consume", request, stubs) and known("Consumer", request, stubs), "NAMES-known: a consumer's segments too"
    none = Definitions(".", set(), "python")
    assert name_problems((Missing("cell_text"), Missing("foo_bar")), request, stubs, none) == ["`foo_bar` is not in the project and not in the request"], "NAMES-invented: the name goes back, by name"


STUBS = [Stub("g1", "adds", "answer", "calc.add"), Stub("g2", "scales", "answer", "calc.scale")]
REQUEST = "Make `add` return the sum and add `scale`."
GOOD = {"uses": ["import calc"], "goals": {
    "g1": {"given": "two and three", "steps": [], "call": "calc.add(2, 3)", "expect": [{"actual": "result", "equals": "5", "say": "five", "msg": ""}]},
    "g2": {"given": "two", "steps": [], "call": "calc.scale(2)", "expect": [{"actual": "result", "equals": "6", "say": "six", "msg": ""}]}}}


def run(model, missing_by_turn, request=REQUEST, stubs=STUBS, cfg=FillConfig()):
    turns = iter([tuple(Missing(n) for n in names) for names in missing_by_turn])

    def command(rendered, qf):
        if len(qf.questions) == 1:  # a goal alone (R-876 fix 5): red by its own missing name
            return CheckResult(red=(qf.questions[0].test_name,))
        return CheckResult(red=tuple(q.test_name for q in qf.questions), missing=next(turns))
    return fill(model, stubs, request, FillContext("c", Definitions(".", set(), "python")), PYTHON_STYLE, command, cfg)


def test_a_missing_name_the_request_states_stays_red_as_it_must_be():
    out = run(ScriptedModel([GOOD, GOOD]), [("scale",), ()])
    assert out.ok and len(out.turns) == 1, f"INVENT-ok: a name the request states is what the change adds: {out.reason}"


def test_a_missing_name_the_request_does_not_state_goes_back_by_name_and_a_stubs_subject_is_accepted_though_the_request_does_not_spell_it():
    model = ScriptedModel([GOOD, GOOD])
    out = run(model, [("foo_bar",), ()])
    assert out.ok and [t.kind for t in out.turns] == ["fill", "repair"], "INVENT-back: one repair turn"
    msg = model.seen[1][-1]["content"]
    assert "`foo_bar` is not in the project and not in the request" in msg and "(run)" in msg, "INVENT-back: the repair message names the invented name"
    out = run(ScriptedModel([GOOD, GOOD]), [("add",), ()], request="Return the sum.")
    assert out.ok and len(out.turns) == 1, "INVENT-subject: the stub's subject names `add`, the request does not: accepted"
    assert change_adds(Missing("add"), STUBS, Definitions(".", set(), "python")), "INVENT-subject: a stub's subject the project does not have is what the change adds"


def test_a_second_invented_name_after_the_repair_ends_the_fill_as_failed_with_that_reason():
    other = json.loads(json.dumps(GOOD))
    other["goals"]["g1"]["given"] = "two and three, said another way"
    model = ScriptedModel([GOOD, other, GOOD])
    out = run(model, [("foo_bar",), ("baz_qux",)], cfg=FillConfig(repairs=1))
    assert not out.ok and len(model.seen) == 2, "INVENT-fail: one repair turn, then failed"
    assert out.reason == "run: `baz_qux` is not in the project and not in the request", f"INVENT-fail: the reason is the second invented name: {out.reason!r}"
