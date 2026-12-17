"""D-096 (dark, `file_view="edited"`): a file the run itself edited stays whole up to twice the cap while the prompt is not
cut; under a cut its pointer names the run's edits by line. L9a's first run (P-009) re-read its own edits of `theme.rs`
(16,335 chars, cap 12,000) at its last two steps; E19's `pl-input-r3` read `sheet/sheet.py` four times (R-067)."""
from bench.kit import TEST_CMD, Project
from locarness.fake import ScriptedModel
from locarness.fileview import EditedView, WholeView, changed_ranges, edited_places
from locarness.run import RunConfig, run_item
from locarness.store import Store

CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, file_clip=400)
BEFORE = "".join(f"def f{i}():\n    return {i}\n\n" for i in range(20))  # 20 functions, about 470 chars: above the cap
AFTER = BEFORE.replace("def f12():\n    return 12\n", "def f12():\n    return 1200  # changed\n")


def _ws(tmp_path):
    (tmp_path / "sheet").mkdir()
    (tmp_path / "sheet" / "big.py").write_text(AFTER)
    (tmp_path / "sheet" / "other.py").write_text(BEFORE)
    return tmp_path


def test_an_own_edited_file_stays_whole_up_to_twice_the_cap_and_others_keep_the_cap(tmp_path):
    ws = _ws(tmp_path)
    view = EditedView(ws, ["sheet"], CFG)
    view.on_write("sheet/big.py", BEFORE)
    shown = view.shown(400)
    assert f"## sheet/big.py\n```\n{AFTER}\n```" in shown, "EDITED-whole: the run's own edit is shown whole up to twice the cap"
    assert "## sheet/other.py\nsheet/other.py has" in shown, "a file the run did not edit keeps the cap's pointer"
    assert view.read("sheet/big.py", ws / "sheet" / "big.py") == AFTER and "sheet/big.py" in view.pinned
    assert WholeView(ws, ["sheet"], CFG).shown(400).count("too big to show whole") == 2, "the whole view is unchanged"


def test_under_a_cut_the_pointer_names_the_runs_edits(tmp_path):
    ws = _ws(tmp_path)
    view = EditedView(ws, ["sheet"], CFG)
    view.on_write("sheet/big.py", BEFORE)
    assert f"## sheet/big.py\n```\n{AFTER}\n```" in view.shown(400 // 3, 8), (
        "R-558: an own edit stays whole while the prompt cuts files, every shape but the last resort (RustProject cuts on every step)")
    cut = view.shown(1500, 3)
    assert "sheet/big.py has" in cut and ". The run's own edits: lines 38-38 (in f12 37-38)" in cut, (
        f"EDITED-places: in the last resort the pointer names the run's edits by line: {cut!r}")
    assert changed_ranges("a\nb\nc\n", "a\nB\nc\nd\n") == [(2, 4)] and edited_places("x.rs", None, "y") == ""
    assert view.read("sheet/big.py", ws / "sheet" / "big.py") == AFTER
    assert f"## sheet/big.py\n```\n{AFTER}\n```" in view.shown(1500, 3), (
        "R-551: once read, an own edit stays whole in the last resort too, as every pin does (the history says so)")


def test_a_run_on_the_edited_view_shows_its_own_edit_whole_on_the_next_step(tmp_path):
    """End to end: the write reaches the view (`Run._edit` → `on_write`); the next prompt shows the file whole."""
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("T", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=5)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    step = lambda action, **args: {"note": "x", "call": {"action": action, "args": args}}  # noqa: E731
    model = ScriptedModel([step("write_file", path="sheet/big.py", content=AFTER), step("to_plan", reason="x")])
    run_item(store, model, item, ws, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, file_clip=400, file_view="edited"))
    assert f"## sheet/big.py\n```\n{AFTER}\n```" in model.seen[1][1]["content"], "EDITED-write: the run's write reaches the view"
