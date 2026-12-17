"""CONTRACT-1: the contract check after acceptance (contracts.py, the opt-in hook `contract`); return arity from the body since D-089."""
from locarness.contracts import Param, callers, public_signatures, signature_changes
from locarness.fake import ScriptedModel
from locarness.run import run_item
from test_hooks import CFG, docker, make, reference_writes, results, step

SOURCE = '''
from dataclasses import dataclass, field


def f(x, y=1, *args, z, **kw) -> int:
    return x


def _private(a):
    return a


@dataclass
class Ref:
    col: int
    row: int = 0
    tags: list = field(default_factory=list)

    def name(self, upper: bool = True) -> str:
        return "A1"

    def _hidden(self):
        pass
'''


def kinds(before: str, after: str) -> list[tuple[str, str]]:
    return [(c.name, c.kind) for c in signature_changes(public_signatures(before), public_signatures(after))]


def test_public_signatures_cover_functions_classes_methods_and_fields():
    sigs = public_signatures(SOURCE)
    assert set(sigs) == {"f", "Ref", "Ref.col", "Ref.row", "Ref.tags", "Ref.name"}, "contract check: private names must be excluded"
    assert sigs["f"].kind == "function" and sigs["f"].returns == "int"
    assert sigs["f"].params == (Param("x", False, "positional"), Param("y", True, "positional"), Param("args", True, "vararg"),
                                Param("z", False, "keyword_only"), Param("kw", True, "kwarg"))
    assert sigs["Ref"].kind == "class" and sigs["Ref"].params == ()
    assert sigs["Ref.name"].kind == "method" and sigs["Ref.name"].params == (Param("upper", True, "positional"),)
    assert [sigs[n].params[0].has_default for n in ("Ref.col", "Ref.row", "Ref.tags")] == [False, True, True]
    assert sigs["Ref.col"].kind == "field"
    assert public_signatures("def broken(:\n") == {}


def test_compatible_edits_are_not_changes():
    assert kinds("def f(x):\n    return x\n", "def f(x, y=2):\n    '''doc'''\n    return x * 2\n") == [], (
        "contract check: a new parameter with a default must not count as a change"
    )
    assert kinds("def f(x):\n    pass\n", "def f(x=1):\n    pass\n\ndef g(a):\n    pass\n") == []
    dc = "from dataclasses import dataclass\n\n@dataclass\nclass Ref:\n    col: int\n    row: int\n"
    assert kinds(dc, dc + "    col_abs: bool = False\n    row_abs: bool = False\n") == [], (
        "contract check: E15's dataclass gaining defaulted fields must not count as a change"
    )
    assert kinds("def f(x):\n    pass\n", "def f(x, *a, **k):\n    pass\n") == []


def test_breaking_edits_are_named():
    assert kinds("def f(x):\n    pass\n", "def f(x, y):\n    pass\n") == [("f", "param_added_required")]
    assert kinds("def f(x, y):\n    pass\n", "def f(x):\n    pass\n") == [("f", "param_removed")]
    assert kinds("def f(x, y):\n    pass\n", "def f(y, x):\n    pass\n") == [("f", "param_reordered")]
    assert kinds("def f(x):\n    pass\n\ndef g():\n    pass\n", "def g():\n    pass\n") == [("f", "removed")]
    assert kinds("def f() -> int:\n    pass\n", "def f() -> str:\n    pass\n") == [("f", "return_changed")]
    dc = "from dataclasses import dataclass\n\n@dataclass\nclass Ref:\n    col: int\n"
    assert kinds(dc, dc + "    row: int\n") == [("Ref.row", "param_added_required")]
    assert kinds(dc + "    row: int\n", dc.replace("col", "row") + "    col: int\n") == [("Ref", "param_reordered")]
    assert kinds("class A:\n    def m(self):\n        pass\n", "x = 1\n") == [("A", "removed")], "a removed class is one change"


def test_callers_finds_imports_calls_and_attribute_calls_and_skips_broken_files(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("def f(x):\n    return f(x - 1)\n")
    (tmp_path / "pkg" / "b.py").write_text("from pkg.a import f\n\nVALUE = f(1)\n")
    (tmp_path / "pkg" / "c.py").write_text("def g(obj):\n    return obj.f() + len(obj.fx())\n")
    (tmp_path / "pkg" / "broken.py").write_text("f(1\n")
    (tmp_path / "tests_proof").mkdir()
    (tmp_path / "tests_proof" / "test_p.py").write_text("f(1)\n")
    sites = callers(tmp_path, "f", exclude={"pkg/a.py"})
    assert [(s.path, s.line) for s in sites] == [("pkg/b.py", 1), ("pkg/b.py", 3), ("pkg/c.py", 2)], (
        "contract check: callers must be found by import, call and attribute call, outside the defining file"
    )
    assert sites[1].text == "VALUE = f(1)"
    assert [s.path for s in callers(tmp_path, "Ref.f", exclude=set())] == ["pkg/a.py", "pkg/b.py", "pkg/b.py", "pkg/c.py"]


@docker
def test_contract_check_refuses_done_once_and_names_the_callers(tmp_path):
    store, item, ws = make(tmp_path, hooks=["contract"])
    (ws / "sheet" / "util.py").write_text("def f(x):\n    return x\n")
    (ws / "sheet" / "user.py").write_text("from sheet.util import f\nVALUE = f(1)\n")
    script = ([step("write_file", path="sheet/util.py", content="def f(x, y):\n    return x + y\n")]
              + reference_writes(tmp_path) + [step("done", summary="first"), step("done", summary="second")])
    out = run_item(store, ScriptedModel(script), item, ws, CFG)

    res = results(store, out.run_id)
    assert res[-2].startswith("acceptance tests pass, but: public signatures changed, re-check every caller:"), (
        f"contract check: a changed public signature must refuse done: {res[-2]!r}"
    )
    assert "sheet/util.py: f param_added_required" in res[-2] and "sheet/user.py:2 VALUE = f(1)" in res[-2], (
        "contract check: the veto must name the change and its caller sites"
    )
    assert res[-1] == "acceptance tests pass" and out.end_reason == "accepted", "contract check: the same change must not refuse twice"
    report = out.report["hooks"]["contract"]
    assert report["vetoes"] == 1
    assert {"path": "sheet/util.py", "name": "f", "kind": "param_added_required", "callers": 2} in report["signature_changes"]


TWO = "def parse_ref(name: str) -> tuple[int, int]:\n    if not name:\n        return 0, 0\n    return len(name), 1\n"
FOUR_SAME_ANNOTATION = "def parse_ref(name: str) -> tuple[int, int]:\n    if not name:\n        return 0, 0, False, False\n    return len(name), 1, True, False\n"
FOUR_NO_ANNOTATION = "def parse_ref(name):\n    return len(name), 1, True, False\n"


def test_return_arity_comes_from_the_body_whatever_the_annotation_says():
    assert public_signatures(TWO)["parse_ref"].arity == 2
    assert public_signatures("def f(x):\n    def g():\n        return 1, 2, 3\n    return x, g()\n")["f"].arity == 2, "nested functions' returns are not the function's"
    assert public_signatures("def f(x):\n    if x:\n        return x, 1\n    return x\n")["f"].arity is None, "a name and a tuple: the arity is unknown, not a change"
    assert kinds(TWO, FOUR_SAME_ANNOTATION) == [("parse_ref", "return_changed")], "D-068's limit: a widened return with the annotation unchanged must be a change"
    assert kinds(TWO, FOUR_NO_ANNOTATION) == [("parse_ref", "return_changed")], "a widened return with the annotation dropped must be a change"
    detail = signature_changes(public_signatures(TWO), public_signatures(FOUR_NO_ANNOTATION))[0].detail
    assert detail == "now returns 4 values (was 2)", detail
    assert kinds(TWO, TWO.replace("len(name), 1", "len(name) - 1, 1")) == [], "a changed body with the same arity is not a change"
