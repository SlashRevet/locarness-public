"""D-203: the code slicer's first form: goals to files, slices, order, kept contracts, the path; no model call."""
import textwrap

from bench.kit import Project
from bench.proofs import proof_file
from locarness.contracts import construction_sites
from locarness.slicer import goal_reaches, plan_split, path_line


def e15(tmp_path):
    project = Project()
    ws = tmp_path / "ws"
    project.make_workspace(project.by_id["E15"], ws)
    return ws, proof_file(project, project.by_id["E15"])


def tiny(tmp_path, files, proof):
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(textwrap.dedent(text))
    (tmp_path / "proof.py").write_text(textwrap.dedent(proof))
    return tmp_path, tmp_path / "proof.py"


TWO_FILES = {
    "pkg/__init__.py": "",
    "pkg/a.py": "from .b import fb\n\n\ndef fa():\n    return fb()\n",
    "pkg/b.py": "def fb():\n    return 1\n",
}
TWO_GOALS = '''
    import unittest
    from pkg.a import fa
    from pkg.b import fb


    class P(unittest.TestCase):
        def test_g1(self):
            """first"""
            fa()

        def test_g2(self):
            """second"""
            fb()
'''


def test_construction_sites_name_the_enclosing_if_tests_and_the_else_branch():
    src = "def f(x, y):\n    if x:\n        if y:\n            T(1)\n        else:\n            T(2)\n    T(3)\n    for i in y:\n        T(4)\n"
    got = {s.line: s.guards for s in construction_sites(src, "T")}
    assert got == {4: ("x", "y"), 6: ("x", "not (y)"), 7: (), 9: ()}, (
        "CONSTRUCT-guards: a construction site carries the `if` tests it sits under, an else branch as `not (test)`, a loop adds none")


def test_a_literal_selects_only_the_calls_that_pass_it():
    src = 'a = Token("REF", 1)\nb = Token("NUM", 2)\nc = Token(kind="REF")\nd = other("REF")\n'
    assert [s.line for s in construction_sites(src, "Token", "REF")] == [1, 3], (
        "CONSTRUCT-literal: only calls of the name passing that string, positional or keyword")
    assert [s.line for s in construction_sites(src, "Token")] == [1, 2, 3] and construction_sites("def (:", "Token") == []


def test_goals_reach_the_files_that_define_the_names_they_call(tmp_path):
    ws, proof = e15(tmp_path)
    reach = {r.name: sorted(r.files) for r in goal_reaches(ws, proof, ["sheet"])}
    assert reach == {
        "test_g1_three_absolute_shapes": ["sheet/ast.py", "sheet/parser.py"],
        "test_g2_evaluates_like_plain": ["sheet/sheet.py"],
        "test_g3_ref_defaults": ["sheet/ast.py", "sheet/parser.py"],
        "test_g4_token_keeps_dollars_other_shapes_still_raise": ["sheet/tokens.py"],
    }, "SLICE-reach: a goal reaches the files defining the names it calls, directly"


OVERLAPPING_GOALS = '''
    import unittest
    from pkg.a import fa
    from pkg.b import Newcomer, fb


    class P(unittest.TestCase):
        def test_g1(self):
            """first"""
            fa()

        def test_g2(self):
            """second"""
            fb()
            fa()
            Newcomer()
'''


def test_goals_whose_files_overlap_are_one_slice_and_a_new_name_is_reported_unresolved(tmp_path):
    unrelated = {"pkg/__init__.py": "", "pkg/a.py": "def fa():\n    return 1\n", "pkg/b.py": "def fb():\n    return 1\n"}  # no import joins them
    ws, proof = tiny(tmp_path, unrelated, OVERLAPPING_GOALS)
    split = plan_split(ws, proof, "T", "Tiny", ["pkg"])
    assert [s.goals for s in split.slices] == [("test_g1", "test_g2")], "SLICE-group: goals sharing a file are one slice"
    assert split.slices[0].write_roots == ("pkg/a.py", "pkg/b.py")
    assert split.unresolved == (("test_g2", "Newcomer", "pkg.b"),), "a name the goals import from the project and nothing defines is reported, not guessed"


def pair_goals(*calls):
    """A proof file with one goal per tuple of called names (test_g1, test_g2, ...), each goal's docstring its number."""
    body = "".join(f"    def test_g{i}(self):\n        \"\"\"goal {i}\"\"\"\n" + "".join(f"        {c}()\n" for c in cs) + "\n" for i, cs in enumerate(calls, 1))
    return "import unittest\n\n\nclass P(unittest.TestCase):\n" + body


ORDER_FILES = {
    "pkg/__init__.py": "",
    "pkg/a.py": "from .b import fb\n\n\ndef fa():\n    return fb()\n",
    "pkg/b.py": "def fb():\n    return 1\n",
    "pkg/c.py": "def fc():\n    return 1\n",
}


def test_a_slice_whose_files_import_another_slices_files_comes_after_it(tmp_path):
    ws, proof = tiny(tmp_path, ORDER_FILES, pair_goals(("fa", "fc"), ("fc",), ("fb",)))
    split = plan_split(ws, proof, "T", "Tiny", ["pkg"])
    assert [s.write_roots for s in split.slices] == [("pkg/b.py",), ("pkg/a.py", "pkg/c.py")] and split.notes == (), (
        "SLICE-order: a.py imports b.py, so the slice of g3 comes before the slice of g1 and g2 although g1 is first in the proof file; "
        "SLICE-lone: a slice of two goals is not a lone goal, so it does not join the slice it imports from")


def test_slices_that_import_each_other_follow_in_goal_order_and_say_so(tmp_path):
    files = {"pkg/__init__.py": "", "pkg/a.py": "from .b import fb\n\n\ndef fa():\n    return fb()\n\n\ndef fa2():\n    return 1\n",
             "pkg/b.py": "from .a import fa\n\n\ndef fb():\n    return 1\n\n\ndef fb2():\n    return 1\n"}
    ws, proof = tiny(tmp_path, files, pair_goals(("fa", "fa2"), ("fa2",), ("fb", "fb2"), ("fb2",)))
    split = plan_split(ws, proof, "T", "Tiny", ["pkg"])
    assert [s.goals for s in split.slices] == [("test_g1", "test_g2"), ("test_g3", "test_g4")] and split.notes, (
        "SLICE-cycle: an import cycle between slices is not ordered silently")


JOIN_FILES = {
    "pkg/__init__.py": "",
    "pkg/p.py": "def fp():\n    return 1\n\n\ndef fp2():\n    return 1\n",
    "pkg/q.py": "def fq():\n    return 1\n",
    "pkg/q2.py": "def fq2():\n    return 1\n",
    "pkg/p2.py": "def fpp():\n    return 1\n",
    "pkg/l1.py": "from .p import fp\n\n\ndef fl1():\n    return fp()\n",
    "pkg/l2.py": "from .p import fp\nfrom .q import fq\nfrom .q2 import fq2\n\n\ndef fl2():\n    return 1\n",
    "pkg/l3.py": "from .p import fp\nfrom .q import fq\n\n\ndef fl3():\n    return 1\n",
    "pkg/x.py": "def fx():\n    return 1\n",
}
JOIN_GOALS = (("fp", "fpp"), ("fpp",), ("fq", "fq2"), ("fq2",))  # slice S1 = p.py and p2.py, slice S2 = q.py and q2.py


def test_a_goal_overlapping_no_other_joins_the_slice_it_imports_from(tmp_path):
    ws, proof = tiny(tmp_path, JOIN_FILES, pair_goals(*JOIN_GOALS, ("fl1",)))
    split = plan_split(ws, proof, "T", "Tiny", ["pkg"])
    assert [s.goals for s in split.slices] == [("test_g1", "test_g2", "test_g5"), ("test_g3", "test_g4")], (
        "SLICE-join: g5 reaches l1.py only, which imports p.py of the first slice, so it joins that slice")
    assert split.slices[0].write_roots == ("pkg/l1.py", "pkg/p.py", "pkg/p2.py") and split.notes == ()
    chain = plan_split(*tiny(tmp_path / "chain", ORDER_FILES, pair_goals(("fa",), ("fb",))), "T", "Tiny", ["pkg"])
    assert [s.goals for s in chain.slices] == [("test_g1", "test_g2")], "SLICE-join: a lone goal importing another lone goal's file joins it"


def test_a_goal_overlapping_no_other_that_imports_from_no_slice_stays_a_slice_of_its_own(tmp_path):
    ws, proof = tiny(tmp_path, JOIN_FILES, pair_goals(*JOIN_GOALS, ("fx",)))
    split = plan_split(ws, proof, "T", "Tiny", ["pkg"])
    assert [s.goals for s in split.slices] == [("test_g1", "test_g2"), ("test_g3", "test_g4"), ("test_g5",)], (
        "SLICE-join-none: x.py imports no file of any slice, so its goal stays alone")


def test_a_goal_importing_from_several_slices_joins_the_one_with_most_files_a_tie_to_the_earlier_and_says_so(tmp_path):
    ws, proof = tiny(tmp_path, JOIN_FILES, pair_goals(*JOIN_GOALS, ("fl2",)))
    most = plan_split(ws, proof, "T", "Tiny", ["pkg"])
    assert [s.goals for s in most.slices] == [("test_g1", "test_g2"), ("test_g3", "test_g4", "test_g5")], (
        "SLICE-join-most: l2.py imports one file of the first slice and two of the second, so g5 joins the second")
    assert most.notes and "test_g5 imports from 2 slices" in most.notes[0], "SLICE-join-note: the choice is named, not made silently"
    tie = plan_split(*tiny(tmp_path / "tie", JOIN_FILES, pair_goals(*JOIN_GOALS, ("fl3",))), "T", "Tiny", ["pkg"])
    assert [s.goals for s in tie.slices] == [("test_g3", "test_g4"), ("test_g1", "test_g2", "test_g5")], (
        "SLICE-join-tie: l3.py imports one file of each slice, a tie goes to the earlier slice (g5 joins g1 and g2's, which then imports the "
        "second slice's q.py and so follows it)")


def test_a_public_function_outside_every_write_root_is_a_kept_contract_with_its_arity(tmp_path):
    ws, proof = e15(tmp_path)
    split = plan_split(ws, proof, "E15", "Absolute references", ["sheet"])
    parser = next(s for s in split.slices if "sheet/parser.py" in s.write_roots)
    lines = [k.line for k in parser.kept if k.name == "parse_ref"]
    assert len(lines) == 1 and lines[0].startswith("- parse_ref: defined in sheet/refs.py · used by: sheet/sheet.py (") and lines[0].endswith(
        "returns 2 values; keep it"), "SLICE-kept: map_line plus the return arity from the body"
    assert all(k.name != "tokenize" for s in split.slices for k in s.kept), (
        "SLICE-kept-outside: tokenize is defined in a slice's write root, so no slice keeps it as a contract")


def test_the_path_names_where_a_checked_value_is_made_and_the_if_tests_above_it(tmp_path):
    ws, proof = e15(tmp_path)
    split = plan_split(ws, proof, "E15", "Absolute references", ["sheet"])
    tokens = next(s for s in split.slices if s.write_roots == ("sheet/tokens.py",))
    assert tokens.paths == ('Token("REF") values are made at sheet/tokens.py:70, only under `m`, `_REF.fullmatch(word)`.',), (
        "SLICE-path: a Token made with a string the goal states, where, and under which `if` tests, as facts")
    assert path_line("Ref", None, "a.py", 3, ()) == "Ref values are made at a.py:3, under no enclosing `if`."


def test_e15_is_cut_into_the_tokenizer_and_the_parser_slice_that_takes_the_sheet_goal(tmp_path):
    ws, proof = e15(tmp_path)
    split = plan_split(ws, proof, "E15", "Absolute references", ["sheet"])
    assert [(s.id, s.write_roots) for s in split.slices] == [
        ("E15a", ("sheet/tokens.py",)), ("E15b", ("sheet/ast.py", "sheet/parser.py", "sheet/sheet.py"))], (
        "SLICE-plan: the tokenizer, then the AST, parser and sheet (g2 joins the slice its file imports from, R-709)")
    assert split.unresolved == () and split.notes == ()


# -- D-207 (R-745): what a goal reaches, and who may join another slice -----------------------------------------------------
CLASS_FILES = {
    "pkg/__init__.py": "",
    "pkg/a.py": "def fa():\n    return 1\n",
    "pkg/m.py": ("from dataclasses import dataclass\n\n\nclass Pt:\n    def __init__(self, x, y=0):\n        self.x, self.y = x, y\n\n\n"
                 "@dataclass\nclass Box:\n    a: int\n    b: int = 0\n"),
}


def reach_of(tmp_path, body, files=CLASS_FILES, imports="from pkg.a import fa\nfrom pkg.m import Box, Pt\n"):
    """The one goal of a proof file whose body is `body`: (its files, its change signal)."""
    proof = f"import unittest\n{imports}\n\nclass P(unittest.TestCase):\n    def test_g1(self):\n        \"\"\"one\"\"\"\n" + "".join(f"        {l}\n" for l in body) + "\n"
    ws, path = tiny(tmp_path, files, proof)
    (r,) = goal_reaches(ws, path, ["pkg"])
    return sorted(r.files), r.signal


def test_a_class_built_only_with_arguments_its_constructor_takes_does_not_make_its_file_reached(tmp_path):
    assert reach_of(tmp_path / "1", ["fa()", "Pt(1)", "Pt(1, 2)", "Pt(1, y=2)"]) == (["pkg/a.py"], False), (
        "SLICE-fit: Pt(x, y=0) takes one or two arguments, positional or keyword, so building it that way reaches nothing and is no signal")
    assert reach_of(tmp_path / "2", ["fa()", "Box(1)", "Box(a=1, b=2)"]) == (["pkg/a.py"], False), (
        "SLICE-fit: a dataclass takes its fields: one required, one with a default")
    assert reach_of(tmp_path / "3", ["fa()", "Pt(1, 2, 3)"]) == (["pkg/a.py", "pkg/m.py"], True), (
        "SLICE-fit-high: three arguments against two parameters reach the class's file and are a change signal")
    assert reach_of(tmp_path / "4", ["fa()", "Box()"]) == (["pkg/a.py", "pkg/m.py"], True), (
        "SLICE-fit-low: no argument against one required field reaches the file and is a signal")
    assert reach_of(tmp_path / "5", ["fa()", "Pt(1)", "Pt(1, 2, 3)"]) == (["pkg/a.py", "pkg/m.py"], True), (
        "SLICE-fit: one construction that does not fit is enough")


def test_a_class_built_with_star_arguments_is_not_judged_its_file_is_reached_and_it_is_no_signal(tmp_path):
    assert reach_of(tmp_path / "1", ["fa()", "Pt(*[1, 2, 3])"]) == (["pkg/a.py", "pkg/m.py"], False), (
        "SLICE-fit-starred: *args is not judged: the file is reached as before and it is no signal")
    assert reach_of(tmp_path / "2", ["fa()", "Pt(1)", "Pt(**{'x': 1})"]) == (["pkg/a.py", "pkg/m.py"], False), (
        "SLICE-fit-starred: one starred construction anywhere in the goal keeps the class reached")


def test_a_name_the_proof_imports_from_a_project_module_and_nothing_defines_reaches_that_modules_file_even_if_it_does_not_exist(tmp_path):
    files = {**CLASS_FILES}
    assert reach_of(tmp_path / "1", ["fa()", "Fresh()"], files, "from pkg.a import fa\nfrom pkg.new import Fresh\n") == (["pkg/a.py", "pkg/new.py"], True), (
        "SLICE-module: Fresh is imported from pkg.new, which does not exist yet: its file is reached and the goal carries a signal")
    assert reach_of(tmp_path / "2", ["Gone()"], files, "from pkg.a import Gone\n") == (["pkg/a.py"], True), (
        "SLICE-module: a name missing from an existing module reaches that module's file")
    assert reach_of(tmp_path / "3", ["Zed()"], files, "from pkg import Zed\n") == (["pkg/__init__.py"], True), (
        "SLICE-module-package: a name imported from a package folder reaches its __init__.py")
    ws, path = tiny(tmp_path / "4", files, "import unittest\nfrom pkg.new import Fresh\n\n\nclass P(unittest.TestCase):\n    def test_g1(self):\n        \"\"\"one\"\"\"\n        Fresh()\n")
    assert plan_split(ws, path, "T", "Tiny", ["pkg"]).unresolved == (("test_g1", "Fresh", "pkg.new"),), "the name is still listed as unresolved"


def lone_goal_cut(tmp_path, extra_class_use="", imports="", names=("fl1",)):
    """JOIN_GOALS's two slices plus a fifth goal calling `fl1` (l1.py imports p.py of the first slice): which goals form which slice."""
    files = {**JOIN_FILES, "pkg/l1.py": JOIN_FILES["pkg/l1.py"] + "\n\nclass K:\n    def __init__(self, a):\n        self.a = a\n"}
    proof = pair_goals(*JOIN_GOALS, (*names,)).replace("import unittest\n", "import unittest\n" + imports, 1)
    if extra_class_use:
        proof = proof.replace("        fl1()\n", f"        fl1()\n        {extra_class_use}\n")
    ws, path = tiny(tmp_path, files, proof)
    return [s.goals for s in plan_split(ws, path, "T", "Tiny", ["pkg"]).slices]


def test_only_a_goal_without_a_change_signal_may_join_another_slice_by_imports(tmp_path):
    joined = [("test_g1", "test_g2", "test_g5"), ("test_g3", "test_g4")]
    assert lone_goal_cut(tmp_path / "1", "K(1)") == joined, "a goal that only builds K the way K allows has no signal and joins, as R-709 says"
    assert lone_goal_cut(tmp_path / "2", "K(1, 2)") == [("test_g1", "test_g2"), ("test_g3", "test_g4"), ("test_g5",)], (
        "SLICE-signal-join: a goal that builds K with arguments K does not take names its own change and stays a slice of its own")
    assert lone_goal_cut(tmp_path / "3", "", "from pkg.new import Fresh\n", ("fl1", "Fresh")) == [
        ("test_g1", "test_g2"), ("test_g3", "test_g4"), ("test_g5",)], (
        "SLICE-signal-join: a goal that calls a name its proof imports and nothing defines stays a slice of its own")


def test_the_change_signal_is_set_by_an_unresolved_name_and_by_a_misfit_constructor_and_by_nothing_else(tmp_path):
    assert reach_of(tmp_path / "1", ["fa()", "Pt(1, 2, 3)"])[1] is True, "SLICE-signal-misfit: a constructor that does not fit is a change signal"
    assert reach_of(tmp_path / "2", ["Fresh()"], CLASS_FILES, "from pkg.new import Fresh\n")[1] is True, "SLICE-signal-unresolved: an unresolved name is a change signal"
    assert reach_of(tmp_path / "3", ["fa()", "Pt(1)"])[1] is False, "no signal for a plain call and a fitting construction"


def test_e09_is_cut_into_the_tokenizer_the_ast_and_parser_and_the_six_remaining_goals(tmp_path):
    project = Project()
    ws = tmp_path / "ws"
    project.make_workspace(project.by_id["E09"], ws)
    split = plan_split(ws, proof_file(project, project.by_id["E09"]), "E09", "Functions and ranges", ["sheet"])
    assert [(s.write_roots, len(s.goals)) for s in split.slices] == [
        (("sheet/tokens.py",), 1), (("sheet/ast.py", "sheet/parser.py"), 1), (("sheet/calc.py", "sheet/sheet.py"), 6)], (
        "SLICE-e09: tokens.py; then ast.py and parser.py (the goal that names Range and Call stays alone); then the six goals on calc.py and sheet.py")
    assert [u[1] for u in split.unresolved] == ["Call", "Range"]
