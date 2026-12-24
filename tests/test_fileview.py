"""VIEW-1 (D-072): the file view. Step 1 moves today's behaviour into `ClippedView`; the snapshot test
(`tests/test_prompt_snapshot.py`) proves the prompt stayed byte-identical."""
import pytest

from locarness.fake import ScriptedModel
from locarness.fileview import ClippedView, make_view
from locarness.run import Run, RunConfig
from bench.kit import TEST_CMD, Project
from locarness.store import Store

CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)


def workspace(tmp_path):
    (tmp_path / "sheet").mkdir()
    (tmp_path / "sheet" / "a.py").write_text("A = 1\n")
    (tmp_path / "sheet" / "b.py").write_text("B = 2\n" * 300)
    (tmp_path / "sheet" / "blob.bin").write_bytes(b"\xff\xfe\x00")
    return tmp_path


def test_clipped_view_shows_files_clipped_and_lists_the_rest(tmp_path):
    ws = workspace(tmp_path)
    view = ClippedView(ws, ["sheet"], CFG)
    text = view.shown(file_clip=12000)
    assert text.startswith("## sheet/a.py\n```\nA = 1\n\n```") and "blob.bin" not in text
    short = view.shown(file_clip=20, max_files=1)
    assert "## sheet/a.py" in short and "## sheet/b.py" not in short
    assert short.endswith("Not shown (use read_file): sheet/b.py")
    assert "…" in view.shown(file_clip=20) or "\n```" in view.shown(file_clip=20)  # b.py is clipped, not whole
    assert ClippedView(ws, ["nowhere"], CFG).shown(12000) == "(no files yet)"


def test_clipped_view_answers_a_read_whole_and_names_a_miss(tmp_path):
    ws = workspace(tmp_path)
    view = ClippedView(ws, ["sheet"], CFG)
    assert view.read("sheet/b.py", ws / "sheet" / "b.py") == "B = 2\n" * 300  # whole: the history clips it later
    assert view.read("sheet/nope.py", ws / "sheet" / "nope.py") == "no such text file: sheet/nope.py"
    (ws / "sheet" / "rom.bin").write_bytes(b"\x00\x01\xff\xfe")
    assert "binary file" in view.read("sheet/rom.bin", ws / "sheet" / "rom.bin")
    listing = ClippedView(ws, ["sheet"], RunConfig(list_dir_on_miss=True))
    assert listing.read("sheet/nope.py", ws / "sheet" / "nope.py") == "no such text file: sheet/nope.py. Files in sheet: a.py, b.py"


def test_the_run_builds_the_configured_view(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=5)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    run = Run(store, ScriptedModel([]), item, ws, CFG, None)
    assert run.view.name == "whole" and run.prompt.view is run.view and run.view.roots == ["sheet"]  # D-076: the whole view is the default
    assert Run(store, ScriptedModel([]), item, ws, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, file_view="clipped"), None).view.name == "clipped"
    with pytest.raises(ValueError, match="unknown file view 'nope'"):
        make_view("nope", ws, ["sheet"], CFG)


# -- step 2: the whole-file view ----------------------------------------------------------------------
from locarness.fileview import READ_PART, WholeView, read_part, top_level_names
from locarness.run import run_item
from locarness.run_types import StepView

WHOLE = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, file_view="whole")
BIG = "def f():\n    return 1\n\n\nclass K:\n    pass\n" + "# filler\n" * 3000  # > file_clip (12000 chars)


def test_whole_view_pins_a_read_file_and_shows_it_whole(tmp_path):
    ws = workspace(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("import unittest\n" * 2)
    view = WholeView(ws, ["sheet"], WHOLE)
    assert "test_x.py" not in view.shown(12000)
    assert view.read("tests/test_x.py", ws / "tests" / "test_x.py") == "import unittest\n" * 2
    assert view.pinned == ["tests/test_x.py"]
    shown = view.shown(file_clip=20, max_files=1)  # OUT-1's tightest attempt: the pinned file is still whole
    assert "## tests/test_x.py\n```\nimport unittest\nimport unittest\n\n```" in shown and shown.endswith("Not shown (use read_file): sheet/b.py")
    step = StepView(3, "", "read_file", {"path": "tests/test_x.py"}, "import unittest\n" * 2)
    assert view.collapse(step, latest=False) == "[3] read_file tests/test_x.py -> shown whole under Current files"
    assert view.collapse(step, latest=True) is None, "VIEW-1: the latest read's answer is the content, never a pointer"
    assert view.collapse(StepView(4, "", "read_file", {"path": "sheet/nope.py"}, "no such text file: sheet/nope.py"), False) is None
    assert view.keep("read_file", "x" * 5000) == "x" * 5000 and view.keep("run_tests", "x" * 5000) == "x" * 5000, "D-083: test digests are bounded by code, the history keeps them whole"
    assert "chars cut" in view.keep("write_file", "x" * 5000)


def test_the_inventory_names_the_test_files_and_reaches_the_prompt(tmp_path):
    """INV-1 (D-084): pl-regress3-r1 E08 and E19 asked "check what other tests exist" and looped on run_tests; the
    prompt showed one test file and nothing named the others."""
    from locarness.run import run_item
    ws = workspace(tmp_path)
    (ws / "tests").mkdir()
    for name in ("__init__.py", "test_a.py", "test_b.py", "test_c.py"):
        (ws / "tests" / name).write_text("import unittest\n")
    cfg = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, show_roots=["sheet", "tests/test_b.py"], list_roots=["tests"])
    view = make_view("whole", ws, cfg.show_roots, cfg)
    assert view.inventory() == "Files in tests/ (read_file shows one): tests/test_a.py, tests/test_b.py (shown above), tests/test_c.py", (
        "D-084: the model must see which test files exist"
    )
    assert make_view("whole", ws, ["sheet"], CFG).inventory() == "", "nothing listed by default: the no-hook prompt stays as pinned"
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Inventory", "x", primary="expr", accept=TEST_CMD, budget=5)
    store.set_status(item, "approved")
    model = ScriptedModel([{"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    run_item(store, model, item, ws, cfg)
    prompt = model.seen[0][1]["content"]
    assert "## tests/test_b.py\n```\nimport unittest\n\n```\n\nFiles in tests/ (read_file shows one): tests/test_a.py, tests/test_b.py (shown above), tests/test_c.py" in prompt, (
        "D-084: the inventory follows the shown files under Current files"
    )
    assert "## tests/test_a.py" not in prompt, "listed, not shown"


def test_whole_view_answers_a_big_file_with_its_size_and_names_never_a_cut(tmp_path):
    ws = workspace(tmp_path)
    (ws / "sheet" / "big.py").write_text(BIG)
    view = WholeView(ws, ["sheet"], WHOLE)
    answer = view.read("sheet/big.py", ws / "sheet" / "big.py")
    assert answer.startswith("sheet/big.py has 3006 lines (") and "too big to show whole" in answer
    assert answer.endswith("Definitions: f 1-2, K 5-6") and view.pinned == [], "VIEW-1: a too-big file is never cut and never pinned"
    shown = view.shown(file_clip=12000)
    assert "chars cut" not in shown and "## sheet/big.py\nsheet/big.py has 3006 lines" in shown, "VIEW-1: an over-cap root file is listed, never clipped"
    assert "## sheet/a.py\n```\nA = 1\n\n```" in shown
    assert view.actions() == [READ_PART]
    assert view.handle("read_part", {"path": "sheet/big.py", "part": "K"}, ws / "sheet" / "big.py") == "lines 5-6 of sheet/big.py:\nclass K:\n    pass"
    assert view.handle("read_part", {"path": "sheet/big.py", "part": "1-2"}, ws / "sheet" / "big.py") == "lines 1-2 of sheet/big.py:\ndef f():\n    return 1"
    assert view.handle("read_part", {"path": "sheet/big.py", "part": "zz"}, ws / "sheet" / "big.py").startswith("sheet/big.py has no function, class, or method named 'zz'; it has: f, K")
    src = "class Sheet:\n    def get(self):\n        return 1\n\n    def recalc_order(self):\n        return []\n\n\ndef top():\n    pass\n"
    assert read_part("s.py", src, "recalc_order", 1000) == "lines 5-6 of s.py:\n    def recalc_order(self):\n        return []", "VIEW-1: read_part finds a method by its bare name"
    assert read_part("s.py", src, "Sheet.get", 1000).startswith("lines 2-3 of s.py:")
    assert top_level_names(src) == ["Sheet(get, recalc_order)", "top"]
    past = view.handle("read_part", {"path": "sheet/big.py", "part": "5-9999"}, ws / "sheet" / "big.py")
    assert past.startswith("sheet/big.py has 3006 lines, so `5-9999` ends there; lines 5-3006 of sheet/big.py are ") and "ask for a smaller range" in past, \
        "a range past the end is clamped (VIEW-1-range) and the cap still holds"
    assert "ask for a smaller range" in view.handle("read_part", {"path": "sheet/big.py", "part": "1-3000"}, ws / "sheet" / "big.py")
    assert view.handle("read_part", {"path": "x", "part": "1-2"}, "path 'x' is outside the workspace") == "path 'x' is outside the workspace"
    assert view.handle("read_file", {}, ws) is None
    assert top_level_names("def a(): pass\nclass B: pass\n") == ["a", "B"] and top_level_names("def (") == []
    assert read_part("m.py", "@dec\ndef g():\n    pass\n", "g", 100) == "lines 1-3 of m.py:\n@dec\ndef g():\n    pass"


def test_a_whole_view_run_shows_the_read_file_and_offers_read_part(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=5)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    test_file = "tests/test_e01_tokens.py"
    script = [
        {"note": "", "call": {"action": "read_file", "args": {"path": test_file}}},
        {"note": "", "call": {"action": "read_part", "args": {"path": test_file, "part": "1-2"}}},
        {"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}},
    ]
    model = ScriptedModel(script)
    out = run_item(store, model, item, ws, WHOLE)
    first, second, third = (m[1]["content"] for m in model.seen[:3])
    assert "read_part(path: string, part: string)" in model.seen[0][0]["content"], "the whole view offers read_part"
    assert f"## {test_file}" not in first and f"## {test_file}\n```\n" in second, "VIEW-1: a read pins the file under Current files"
    assert "result: import unittest" in second and "shown whole under Current files" not in second, "the latest read's answer is whole"
    assert f"[1] read_file {test_file} -> shown whole under Current files" in third, "an older read collapses to one line"
    assert "result: lines 1-2 of tests/test_e01_tokens.py:\nimport unittest" in third
    assert out.end_reason == "to_plan"
    plain = ScriptedModel([{"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    run_item(store, plain, item, ws, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, file_view="clipped"))
    assert "read_part" not in plain.seen[0][0]["content"], "the clipped view's prompt has no read_part"


def test_the_inventory_marks_a_read_file_as_shown_only_with_the_flag(tmp_path):
    """D-101: a test file the model read is pinned and shown whole; the inventory line said "(read_file shows one)" and left it
    unmarked (R-191: every E08 prompt after the first read). With `inventory_marks_read` it is marked; without, unchanged."""
    ws = workspace(tmp_path)
    (ws / "tests").mkdir()
    for name in ("test_a.py", "test_b.py"):
        (ws / "tests" / name).write_text("import unittest\n")
    line = "Files in tests/ (read_file shows one): tests/test_a.py{a}, tests/test_b.py (shown above)"
    for flag, mark in ((True, " (shown above)"), (False, "")):
        cfg = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, show_roots=["sheet", "tests/test_b.py"],
                        list_roots=["tests"], inventory_marks_read=flag)
        view = make_view("whole", ws, cfg.show_roots, cfg)
        assert view.inventory() == line.format(a=""), "D-101: an unread test file is never marked"
        view.read("tests/test_a.py", ws / "tests" / "test_a.py")
        assert view.inventory() == line.format(a=mark), (
            "D-101: with the flag a read test file is marked shown above; without it the line stays as INV-1 built it")
    assert RunConfig().inventory_marks_read is True, "D-101: on by default since R-214 (E10 x 10, no harm)"


def test_read_part_past_the_end_answers_the_lines_that_exist():
    """L3 on RustProject, 2026-10-12: `1-80` of a 66-line file was refused and cost a step; the lines exist, so they are the answer."""
    from locarness.fileview import read_part
    text = "\n".join(f"line {i}" for i in range(1, 11))
    out = read_part("a.rs", text, "8-20", 10_000)
    assert out.startswith("a.rs has 10 lines, so `8-20` ends there; lines 8-10 of a.rs:\n") and out.endswith("line 8\nline 9\nline 10"), \
        "VIEW-1-range: a range past the end answers the lines that exist"
    assert read_part("a.rs", text, "12-20", 10_000) == "a.rs has 10 lines; `12-20` is not a range inside it", "a range that starts past the end is still a miss"
    assert read_part("a.rs", text, "3-5", 10_000) == "lines 3-5 of a.rs:\nline 3\nline 4\nline 5"


def test_read_part_numbers_its_lines_only_when_numbered_parts_is_on(tmp_path):
    """D-121: L7's attempt 1 was told `export.rs:168` and read lines 155-175 without numbers, taking line 161 for 168."""
    text = "".join(f"line {i}\n" for i in range(1, 200))
    plain = read_part("x.rs", text, "155-175", 12000)
    numbered = read_part("x.rs", text, "155-175", 12000, numbered=True)
    assert plain.splitlines()[1] == "line 155" and "│" not in plain, "D-121: a plain read_part answer has no gutter"
    assert numbered.splitlines()[14] == "168│ line 168", "D-121: a numbered read_part answer carries each line's number"
    assert [x.split("│ ", 1)[1] for x in numbered.splitlines()[1:]] == plain.splitlines()[1:], "D-121: the text after the gutter is the file's"
    assert RunConfig().numbered_parts is False, "D-121: numbered read_part answers are dark until screened (R-511)"
    ws = workspace(tmp_path)
    (ws / "sheet" / "big.py").write_text(BIG)
    on = WholeView(ws, ["sheet"], RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, numbered_parts=True))
    assert on.handle("read_part", {"path": "sheet/big.py", "part": "1-2"}, ws / "sheet" / "big.py") == (
        "lines 1-2 of sheet/big.py:\n1│ def f():\n2│     return 1"), "D-121: the view numbers its read_part answers with the flag"


RUST_SRC = """use std::fmt;

/// The words a session stores.
fn severity_to_str(s: Severity) -> String {
    match s {
        Severity::Info => "info",  // a } in a comment
        _ => "{}",
    }
    .to_string()
}

pub struct Table { rows: usize }

impl Table {
    pub fn cell_value<'a>(&self, id: &'a str) -> &'a str {
        id
    }
}
"""


def test_read_part_by_name_reads_rust_and_never_answers_none_with_confidence():
    """LOOKUP-1 (D-123): L9's attempt 1 was told `app_context.rs` has no `severity_to_str`, "it has: none", the function at
    line 1121; the name lookup parsed every file as Python."""
    assert read_part("a.rs", RUST_SRC, "severity_to_str", 12000).splitlines()[:2] == [
        "lines 4-10 of a.rs:", "fn severity_to_str(s: Severity) -> String {"], "LOOKUP-1: a Rust fn is found with its whole body"
    assert read_part("a.rs", RUST_SRC, "Table.cell_value", 12000).startswith("lines 15-17 of a.rs:"), "LOOKUP-1: a method inside an impl"
    miss = read_part("a.rs", RUST_SRC, "Severity", 12000)
    assert "searched its 18 lines" in miss and "occurs at lines 4, 6 (" in miss and "none" not in miss, (
        "LOOKUP-1: a Rust miss says what it searched and where the name occurs")
    other = read_part("c.json", '{"severity": 1}\n', "severity", 12000)
    assert other.startswith("names are read in Python and Rust files only") and "line 1" in other, "LOOKUP-1: an unread language is searched as text"
    assert read_part("b.py", "def f():\n    return 1\n", "zz", 12000) == "b.py has no function, class, or method named 'zz'; it has: f", (
        "LOOKUP-1: Python's answer is unchanged")
