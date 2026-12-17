"""D-216 amendment (R-865): a test group also touches the source files its tests use, and the door says where the tests are."""
import sqlite3

from test_onboard import _repo

from locarness import door
from locarness.config import Config
from locarness.onboard import run as run_unit
from locarness.onboard.reconcile import parse_head
from locarness.onboard.run import initial_run
from locarness.onboard.uses import MAX_USED, expand_use, python_used, rust_crates, rust_name_index, rust_used
from locarness.store import Store

CARGO = '[package]\nname = "rust_project"\n\n[lib]\nname = "rust_project"\npath = "app/src/lib.rs"\n'
SRC = {
    "Cargo.toml": CARGO,
    "app/src/lib.rs": "pub mod features;\n",
    "app/src/features/mod.rs": "pub mod viewer;\npub mod issues;\n",
    "app/src/features/viewer/mod.rs": "pub mod navigation;\npub mod viewer_state;\npub use viewer_state::ViewerState;\n",
    "app/src/features/viewer/viewer_state.rs": "pub struct ViewerState { pub n: usize }\nimpl ViewerState {\n    pub fn new() -> Self { Self { n: 0 } }\n}\n",
    "app/src/features/viewer/navigation.rs": "use super::ViewerState;\nimpl ViewerState {\n    pub fn next_line(&self) -> usize { self.n + 1 }\n}\n",
    "app/src/features/issues/mod.rs": "pub mod extractor;\npub mod unused.rs;\n",
    "app/src/features/issues/extractor.rs": "pub fn extract() {}\n",
    "app/src/features/issues/unrelated.rs": "pub fn nothing() {}\n",
    "tests/viewer.rs": ("use rust_project::features::viewer::{OpenMode, ViewerState};\nuse rust_project::features::issues::extractor::extract;\n\n"
                        "#[test]\nfn next_line_moves() {}\n#[test]\nfn extract_runs() {}\n"),
}


def test_a_use_tree_is_expanded_to_its_paths():
    assert expand_use("a::b::{c, d::{e, f as g}, self}") == [["a", "b", "c"], ["a", "b", "d", "e"], ["a", "b", "d", "f"], ["a", "b", "self"]], "USES-expand: braces nest, `as` is dropped"
    assert expand_use("rust_project::features::issues::extractor::extract") == [["rust_project", "features", "issues", "extractor", "extract"]]


def test_a_rust_test_file_uses_the_module_files_of_its_paths_and_the_files_that_impl_what_it_imports(tmp_path):
    root = _repo(tmp_path, SRC)
    files = set(SRC)
    crates = rust_crates(root, files)
    assert crates == {"rust_project": "app/src"}, f"USES-crate: the library's source folder from Cargo.toml's [lib] path: {crates}"
    used = rust_used("tests/viewer.rs", SRC["tests/viewer.rs"], files, crates, rust_name_index(root, files))
    assert "app/src/features/issues/extractor.rs" in used and "app/src/features/viewer/mod.rs" in used, f"USES-path: a path names its module file, `mod.rs` for a folder: {used}"
    assert "app/src/features/viewer/navigation.rs" in used and "app/src/features/viewer/viewer_state.rs" in used, (
        f"USES-impl: navigation.rs is named by no path; it `impl`s ViewerState, which the test imports: {used}")
    assert "app/src/features/issues/unrelated.rs" not in used and "app/src/features/mod.rs" not in used and "tests/viewer.rs" not in used, (
        f"USES-only: a file nothing of the test names is not used, and neither is a module that only declares what it imports: {used}")
    inner = rust_used("app/src/features/issues/extractor.rs", "use crate::features::viewer::ViewerState;\n#[test]\nfn t() {}\n", files, crates, rust_name_index(root, files))
    assert "app/src/features/viewer/viewer_state.rs" in inner, "USES-crate-path: a unit test inside the crate reaches its own crate by `crate::`"
    called = rust_used("tests/viewer.rs", "use rust_project::features::issues::extractor::extract;\nfn t() { rust_project::features::viewer::ViewerState::new(); }\n", files, crates, rust_name_index(root, files))
    assert "app/src/features/viewer/mod.rs" in called and "app/src/features/viewer/viewer_state.rs" not in called, (
        f"USES-inline: an inline path names its module file; a method name at its end ('new') is no item to look up: {called}")
    unit = "use crate::features::viewer::ViewerState;\nfn code() {}\n#[cfg(test)]\nmod tests {\n    use crate::features::issues::extractor::extract;\n    #[test]\n    fn t() {}\n}\n"
    assert rust_used("app/src/other.rs", unit, files, crates, rust_name_index(root, files)) == ["app/src/features/issues/extractor.rs"], (
        "USES-unit: a source file with its own unit tests counts what its test module imports, not what its code imports")
    many = {f"src/m{n}.rs": f"pub fn f{n}() {{}}\n" for n in range(40)}
    big = rust_used("t.rs", "".join(f"use rust_project::m{n}::f{n};\n" for n in range(40)), set(many) | {"t.rs"}, {"rust_project": "src"}, {})
    assert len(big) == MAX_USED, "USES-bound: a test file that uses forty modules names at most this many"


def test_a_python_test_file_uses_the_project_modules_it_imports(tmp_path):
    files = {"pkg/__init__.py", "pkg/ast.py", "pkg/sub/__init__.py", "pkg/sub/leaf.py", "tests/test_a.py", "other.py"}
    src = "import pkg.ast\nfrom pkg.sub import leaf\nfrom pkg import sub\nimport os\nfrom . import helper\nimport other as o\n"
    used = python_used("tests/test_a.py", src, files)
    assert used == ["other.py", "pkg/__init__.py", "pkg/ast.py", "pkg/sub/__init__.py", "pkg/sub/leaf.py"], f"USES-python: the project's own files, packages by __init__, `from a import b` also a/b.py: {used}"
    assert python_used("tests/test_a.py", "def broken(:\n", files) == [], "an unreadable file uses nothing"
    assert python_used("pkg/sub/leaf.py", "from .. import ast\nfrom . import leaf\n", files) == ["pkg/__init__.py", "pkg/ast.py", "pkg/sub/__init__.py"], (
        "USES-python-relative: relative imports by their level (a package's __init__ is imported with it), never the file itself")


def _db(root):
    return sqlite3.connect(root / ".locarness" / "project.db")


def test_the_door_says_where_the_tests_are_at_a_source_file_and_a_rerun_adds_links_to_an_answered_group(tmp_path, monkeypatch):
    root = _repo(tmp_path, SRC)
    monkeypatch.setattr(run_unit, "project_graph", lambda r: None)
    (root / ".locarness").mkdir(exist_ok=True)
    store = Store(root / ".locarness" / "project.db")
    initial_run(root, store, Config(root))
    gid = next(r.id for r in store.records(kind="D") if parse_head(r.body) == ("test", "tests/viewer.rs"))
    links = lambda: sorted(r[0] for r in _db(root).execute("SELECT to_id FROM links WHERE from_id = ? AND type = 'touches'", (gid,)))
    assert "file:app/src/features/viewer/navigation.rs" in links() and "file:tests/viewer.rs" in links(), f"USES-links: the group touches its tests and the source files they use: {links()}"
    assert door.decisions_for(root, "app/src/features/viewer/navigation.rs") == [], "an open group is named nowhere (R-061)"
    store.set_status(gid, "active", note="confirmed")
    nav = door.decisions_for(root, "app/src/features/viewer/navigation.rs")
    assert nav == [(gid, "[test] pinned from tests/viewer.rs by 2 tests: next_line_moves, extract_runs")], f"DOOR-from: the source file's line says where its tests are: {nav}"
    assert door.decisions_for(root, "tests/viewer.rs") == [(gid, "[test] pinned by 2 tests: next_line_moves, extract_runs")], "DOOR-from: the test file's own line is as before"
    # an older store: the confirmed group has only its own file; the next run adds the links and says so, and changes nothing else
    _db(root).execute("DELETE FROM links WHERE from_id = ? AND to_id != 'file:tests/viewer.rs' AND type = 'touches'", (gid,)).connection.commit()
    before = store.record(gid)
    events = lambda: [tuple(r) for r in _db(root).execute("SELECT status, note FROM record_events WHERE record_id = ? ORDER BY rowid", (gid,))]
    n = len(events())
    initial_run(root, Store(root / ".locarness" / "project.db"), Config(root))
    after = Store(root / ".locarness" / "project.db").record(gid)
    assert (after.status, after.title, after.body) == (before.status, before.title, before.body), "USES-rerun-keeps: links only, never status or text"
    assert "file:app/src/features/viewer/navigation.rs" in links() and len(events()) == n + 1 and events()[-1][0] == "active" and events()[-1][1].startswith("links added by the initial run"), (
        f"USES-rerun-event: the answered group gained its links with one record event that says so: {events()[-2:]}")
    initial_run(root, Store(root / ".locarness" / "project.db"), Config(root))
    assert len(events()) == n + 1, "USES-rerun-once: a run that adds nothing writes no event"
