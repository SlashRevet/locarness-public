"""D-116 (FEED-1's first form): the file view ranked by relevance to the item when it must cut."""
from pathlib import Path

from locarness.filerank import Ranking, make_ranking, named_files
from locarness.fileview import WholeView
from locarness.lang import PYTHON, RUST
from locarness.run_types import RunConfig


def _rust_project_like(tmp_path: Path) -> Path:
    ws = tmp_path / "ws"
    files = {"app/src/assets/README.md": "# assets\n", "app/src/assets/sample.log": "INFO x\n" * 20,
             "app/src/core/events.rs": "pub struct Event;\n", "app/src/features/issues/issue_grouping.rs": "pub fn group() {}\n",
             "app/src/features/issues/issue_table.rs": "pub struct IssueTable;\n" + "// pad\n" * 30, "app/src/features/issues/mod.rs": "pub mod issue_grouping;\npub mod issue_table;\n",
             "app/src/ui/layout.rs": "pub fn layout() {}\n" + "// pad\n" * 2000, "tests/goals_L1.rs": "/// g\n#[test]\nfn g1() {}\n", "tests/issues.rs": "#[test]\nfn t() {}\n"}
    for rel, text in files.items():
        (ws / rel).parent.mkdir(parents=True, exist_ok=True); (ws / rel).write_text(text)
    return ws


def test_the_request_names_files_by_path_tail_and_by_declaration(tmp_path):
    ws = _rust_project_like(tmp_path)
    named = named_files(ws, "In `features/issues/issue_grouping.rs`, make `group` idempotent; `IssueTable` keeps its order.", ["app"], RUST.source_suffixes, False)
    assert named == ["app/src/features/issues/issue_grouping.rs", "app/src/features/issues/issue_table.rs"], "FEED-1-named: a name declared in exactly one file names that file"
    (ws / "sheet").mkdir(); (ws / "sheet" / "refs.py").write_text("def parse_ref(name):\n    return name\n")
    assert named_files(ws, "`parse_ref(name)` returns a tuple.", ["sheet"], PYTHON.source_suffixes, True) == ["sheet/refs.py"], "Python names resolve through the mini-map's definitions"


def test_the_order_is_pinned_named_goals_near_source_then_other():
    r = Ranking(named=("app/a.rs",), goals=("tests/goals_L1.rs",), suffixes=(".rs",))
    paths = ["app/assets/x.log", "app/q/large.rs", "app/b.rs", "app/z/big.rs", "tests/goals_L1.rs", "app/a.rs", "app/q/tiny.rs", "app/z/small.rs", "app/README.md"]
    sizes = {"app/z/big.rs": 900, "app/z/small.rs": 10, "app/b.rs": 50, "app/q/large.rs": 500, "app/q/tiny.rs": 5}
    ordered = r.order(paths, pinned=["app/z/big.rs"], sizes=sizes)
    assert ordered == ["app/z/big.rs", "app/a.rs", "tests/goals_L1.rs", "app/z/small.rs", "app/b.rs", "app/q/tiny.rs", "app/q/large.rs", "app/assets/x.log", "app/README.md"], \
        "FEED-1-rank: the rest by size, smaller first (near files, in the folder of a named or pinned one, before the rest)"


def test_a_cut_view_shows_the_named_and_goals_files_whole_and_never_an_asset(tmp_path):
    ws = _rust_project_like(tmp_path)
    cfg = RunConfig(write_roots=["app"], file_clip=12_000)
    view = WholeView(ws, ["app", "tests/goals_L1.rs"], cfg)
    plain = view.shown(4_000, 2)
    assert "## app/src/assets/README.md\n```" in plain and "issue_grouping.rs\n```" not in plain, "the premise: path order shows the assets first"
    view.ranking = make_ranking(ws, "In `features/issues/issue_grouping.rs`, make `group` idempotent.", ["app"], ["tests/goals_L1.rs"], RUST.source_suffixes, False)
    ranked = view.shown(4_000, 2)
    assert "## app/src/features/issues/issue_grouping.rs\n```" in ranked and "## tests/goals_L1.rs\n```" in ranked, "FEED-1-cut: under a cut the ranking says which files are whole"
    assert "## app/src/assets/README.md\n```" not in ranked and "## app/src/assets/sample.log\n```" not in ranked, "FEED-1-other: an asset or a doc is never whole while source files are cut"
    assert "Not shown (use read_file): " in ranked and "app/src/ui/layout.rs has" in ranked
    roomy = view.shown(4_000, 20)  # a cut attempt with room for every file: the assets still stay out
    assert "## app/src/features/issues/issue_table.rs\n```" in roomy and "## app/src/assets/sample.log\n```" not in roomy, "FEED-1-other: an asset or a doc is never whole while source files are cut"
    assert view.shown(12_000, None) == WholeView(ws, ["app", "tests/goals_L1.rs"], cfg).shown(12_000, None), "under budget (no count) the view is byte-identical to today's"
