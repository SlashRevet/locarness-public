"""D-098: an edit that would break parsing is refused; a method taken out of its class while still called is named."""
from bench.kit import Project
from locarness.editcheck import MISSING_METHOD, SYNTAX, apply_edit, missing_methods, refusal, replay_edits
from locarness.fake import ScriptedModel
from locarness.run import RunConfig, run_item
from locarness.store import Store

SHEET = "class Sheet:\n    def get(self, r):\n        return self._value(r)\n\n    def _value(self, r):\n        return r\n"


def test_an_edit_that_breaks_parsing_is_refused_with_its_line():
    f = refusal("x = 1\n", "x = 1\nif s[j + 1] == '\"\":\n    pass\n", "sheet/tokens.py")
    assert f and f.code == SYNTAX and "line 2" in f.text and "if s[j + 1] == '\"\":" in f.text, (
        "D-098: an edit that would leave the file unparseable is refused with the line and its text")
    assert refusal("x = (\n", "x = (\n", "sheet/a.py") is None, "a file that already failed to parse takes any edit"
    assert refusal("x = 1\n", "not python ((", "notes.txt") is None, "only Python files are parsed"


def test_a_method_taken_out_of_its_class_while_still_called_is_named():
    moved = "class Sheet:\n    def get(self, r):\n        return self._value(r)\n\ndef _shift(t):\n    return t\n\n    def _value(self, r):\n        return r\n"
    found = missing_methods(SHEET, moved, "sheet/sheet.py")
    assert [(f.code, f.text) for f in found] == [(MISSING_METHOD,
        "Sheet seems to no longer have _value; get (line 3) still calls self._value; it is now inside _shift (line 8)")], (
        "D-098: the E16 shape names the method, its caller and where it went")


def _dropped(head: str = "", base: str = "", pre: str = "", post: str = "") -> tuple[str, str]:
    """SHEET before and after an edit that deletes `_value` while `get` still calls it, in a given surrounding."""
    before = f"{head}class Sheet{base}:\n{pre}    def get(self, r):\n        return self._value(r)\n\n    def _value(self, r):\n        return r\n{post}"
    return before, f"{head}class Sheet{base}:\n{pre}    def get(self, r):\n        return self._value(r)\n{post}"


def test_a_method_defined_nowhere_says_so():
    assert [f.text for f in missing_methods(*_dropped(), "sheet/sheet.py")] == [
        "Sheet seems to no longer have _value; get (line 3) still calls self._value; no definition found in this file"], (
        "R-096: a method found nowhere is a hint, no definition found in this file")


def test_a_method_from_an_in_file_base_is_not_named():
    base = "class Base:\n    def _value(self, r):\n        return r\n\n"
    assert missing_methods(*_dropped(head=base, base="(Base)"), "sheet/sheet.py") == [], (
        "R-095: a method moved up into an in-file base is not missing")
    assert missing_methods(*_dropped(head="class Base:\n    pass\n\n", base="(Base)"), "sheet/sheet.py") != [], (
        "R-095: an in-file base without the method does not hide it")


def test_a_class_whose_methods_can_come_from_elsewhere_is_skipped():
    getattr_ = "    def __getattr__(self, n):\n        return lambda r: r\n\n"
    cases = [("an outside base", dict(base="(Base)")), ("a class decorator", dict(head="@adds_value\n")),
             ("a metaclass", dict(base="(metaclass=Meta)")), ("__getattr__", dict(pre=getattr_)),
             ("a module-level setattr", dict(post="\nsetattr(Sheet, '_value', lambda self, r: r)\n")),
             ("a module-level assignment", dict(post="\nSheet._value = lambda self, r: r\n"))]
    for case, parts in cases:
        assert missing_methods(*_dropped(**parts), "sheet/sheet.py") == [], f"R-096: skipped with {case}"


def test_work_in_progress_and_rewrites_are_silent():
    unused = "class Sheet:\n    def get(self, r):\n        return r\n"
    assert missing_methods(SHEET, unused, "sheet/sheet.py") == [], "a removed method no longer called is a rewrite"
    helper_later = SHEET.replace("return self._value(r)", "return _helper(r)")
    assert missing_methods(SHEET, helper_later, "sheet/sheet.py") == [] and refusal(SHEET, helper_later, "sheet/sheet.py") is None, (
        "a name used before it is defined is work in progress, not reported")
    assert missing_methods(SHEET, SHEET, "sheet/sheet.py") == [], "D-098: an unchanged file is silent"


def test_a_refused_edit_leaves_the_file_unchanged_and_is_counted(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("T", "t", primary="expr", accept="exit 1", budget=5)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    bad = {"note": "", "call": {"action": "write_file", "args": {"path": "sheet/x.py", "content": "if a == '\"\":\n    pass\n"}}}
    good = {"note": "", "call": {"action": "write_file", "args": {"path": "sheet/x.py", "content": "a = 1\n"}}}
    out = run_item(store, ScriptedModel([good, bad, {"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}]), item, ws,
                   RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False))
    rows = store.run_steps(out.run_id)
    assert rows[1]["result"].startswith("not applied: sheet/x.py would not parse") and (ws / "sheet/x.py").read_text() == "a = 1\n", (
        "D-098: a refused edit leaves the file as it was")
    assert store.db.execute("select count(*) from metrics where name = ?", (SYNTAX,)).fetchone()[0] == 1, "the refusal is counted on its step"


def test_the_replay_applies_only_edits_that_landed():
    drop = {"old": "\n    def _value(self, r):\n        return r\n", "new": ""}
    steps = [{"n": 1, "action": "write_file", "args": {"path": "sheet/sheet.py", "content": "if a == '\"\":\n"},
              "result": "not applied: sheet/sheet.py would not parse: …"},
             {"n": 2, "action": "replace", "args": {"path": "sheet/./sheet.py", **drop}, "result": "replaced in sheet/sheet.py"},
             {"n": 3, "action": "replace", "args": {"path": "sheet/sheet.py", **drop}, "result": "replaced in sheet/sheet.py"}]
    out = replay_edits({"sheet/sheet.py": SHEET}.get, steps)
    assert [(n, p, f.code) for n, p, f in out.findings] == [(2, "sheet/sheet.py", MISSING_METHOD)] and out.edits == 1, (
        "R-106: the replay applies only edits that landed, in order, on the run's own states")
    assert out.unreproduced == [3], "a recorded edit that no longer applies is reported, not skipped silently"


def test_replace_auto_aligns_unique_uniform_indent():
    src = "void f(void) {\n    if (ok) {\n        int x = 1;\n        int y = 2;\n    }\n}\n"
    after, msg = apply_edit("replace", {
        "path": "a.c",
        "old": "    int x = 1;\n    int y = 2;",
        "new": "    int x = 10;\n    int y = 20;",
    }, src)
    assert after is not None and "auto-aligned indentation" in msg
    assert "        int x = 10;\n        int y = 20;\n" in after

    # Ambiguous (2 matches) or non-uniform indent shift must still be refused
    dup = "void f() {\n    int x = 1;\n    int y = 2;\n}\nvoid g() {\n    int x = 1;\n    int y = 2;\n}\n"
    after_dup, msg_dup = apply_edit("replace", {"path": "a.c", "old": "int x = 1;\nint y = 2;", "new": "int x = 3;\nint y = 4;"}, dup)
    assert after_dup is None and "occurs 0 times" in msg_dup

    non_uniform = "void f() {\n    int x = 1;\n        int y = 2;\n}\n"
    after_nu, _ = apply_edit("replace", {"path": "a.c", "old": "int x = 1;\n  int y = 2;", "new": "int x = 3;\n  int y = 4;"}, non_uniform)
    assert after_nu is None
