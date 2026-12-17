"""D-216 (R-843 to R-845): onboarding's candidates in a form a person can get through: one per unit of meaning, a review list by group, one
command that answers a group, the door's one line for a confirmed test group, and a second initial run that keeps the owner's answers."""
import subprocess

import pytest
from test_onboard import _repo

from locarness import door
from locarness.cli import main
from locarness.config import Config
from locarness.onboard import candidates as cands
from locarness.onboard import run as run_unit
from locarness.onboard.reconcile import Known, collapse_duplicates, covers, parse_head
from locarness.onboard.run import initial_run, tree_snapshot
from locarness.onboard.shape import project_shape
from locarness.onboard.src_comments import comment_blocks, comment_findings
from locarness.onboard.src_tests import group_finding
from locarness.store import Store

RUST = "fn a() {}\n#[test]\nfn one() {}\n#[test]\nfn two() {}\n#[test]\nfn three() {}\n#[test]\nfn four() {}\n"
FILES = {
    "src/config.rs": "// the parser stays lenient because real logs\n// are never well formed, and a strict one\n// would drop whole files\nfn f() {}\n// plain note\nfn g() {} // never panic here: the UI thread calls it\n",
    "src/detect.rs": RUST,
    "tests/test_a.py": "def test_x():\n    \"\"\"pins x.\"\"\"\n\ndef test_y():\n    pass\n",
    "src/long.rs": "#[test]\nfn a_rather_long_test_name_for_the_first_case() {}\n#[test]\nfn a_rather_long_test_name_for_the_second_case() {}\n#[test]\nfn a_rather_long_test_name_for_the_third_case() {}\n",
    "src/ui/theme.rs": "// colours are never read twice, because the cache is the source\nfn t() {}\n",
}


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = _repo(tmp_path, FILES)
    monkeypatch.setattr(run_unit, "project_graph", lambda r: None)
    store = Store(tmp_path / "p.db")
    return root, store, tmp_path


def _d(store, **kw):
    return {r.id: (r.status, r.title, r.body) for r in store.records(kind="D", **kw)}


def test_a_test_file_is_one_candidate_with_its_tests_named_and_bounded():
    f = group_finding("src/detect.rs", [(n, "") for n in ("one", "two", "three", "four")])
    assert f.title == "pinned by 4 tests: one, two, three, four" and f.ref == "src/detect.rs" and f.files == ("src/detect.rs",) and f.units == 4, (
        f"CAND-test-group: one candidate per file, its title the door's line, its place the file: {f}")
    many = group_finding("t.py", [(f"test_a_rather_long_name_{n:03}", "pins it") for n in range(120)])
    assert len(many.title) < 200 and "(+" in many.title and len(many.body) < 2000 and "more tests" in many.body, (
        "CAND-test-bound: a file with a hundred tests gives one bounded candidate and says how many are not named")


def test_a_comment_block_is_one_candidate_and_no_sentence_is_split_over_two(project):
    root, _, _ = project
    blocks = comment_blocks("src/config.rs", (root / "src/config.rs").read_text())
    assert [(a, b) for a, b, _ in blocks] == [(1, 3), (6, 6)], f"CAND-comment-block: three adjacent lines are one block, a comment after code another: {blocks}"
    assert blocks[0][2] == "the parser stays lenient because real logs are never well formed, and a strict one would drop whole files", (
        "CAND-comment-block: the lines of a block are joined, the sentence stays whole")
    found, total = comment_findings(root, project_shape(root))
    by_file: dict[str, list[tuple[int, int]]] = {}
    for f in found:
        file, _, lines = f.ref.rpartition(":")
        a, _, b = lines.partition("-")
        by_file.setdefault(file, []).append((int(a), int(b or a)))
    for file, ranges in by_file.items():
        ranges.sort()
        assert all(b + 1 < nxt for (_, b), (nxt, _) in zip(ranges, ranges[1:])), (
            f"CAND-comment-split: two candidates of one file never touch, so no sentence is cut between them: {file} {ranges}")
    assert total == 3 and [f.ref for f in found if f.ref.startswith("src/config")] == ["src/config.rs:1-3", "src/config.rs:6"], (
        "CAND-comment-block: a comment after code is a block of its own, a one-line block keeps today's place")
    long = comment_blocks("a.rs", "\n".join(f"// never word{n} " * 6 for n in range(40)))
    assert len(long) == 1 and len(long[0][2]) <= 600, "CAND-comment-bound: a longer block is cut at its bound, not split in two"


def test_a_second_initial_run_keeps_every_answer_and_adds_only_what_is_new(project):
    root, store, tmp = project
    initial_run(root, store, Config(root))
    first = _d(store)
    groups = {parse_head(b)[1]: rid for rid, (_, _, b) in first.items() if parse_head(b)[0] == "test"}
    assert set(groups) == {"src/detect.rs", "src/long.rs", "tests/test_a.py"}, f"one candidate per test file: {sorted(groups)}"
    store.set_status(groups["src/detect.rs"], "active", note="mine")
    comment = next(rid for rid, (_, _, b) in first.items() if parse_head(b) == ("comment", "src/config.rs:1-3"))
    store.set_status(comment, "rejected", note="mine")
    before = _d(store)
    (root / "src" / "config.rs").write_text("// added line above\n" + (root / "src" / "config.rs").read_text())  # the comment moves down one line
    (root / "src" / "new.rs").write_text("// never do this, because it is slow\nfn n() {}\n")
    for args in (["add", "-A"], ["commit", "-qm", "a new file"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    initial_run(root, store, Config(root))
    after = _d(store)
    assert all(after[rid] == before[rid] for rid in before if before[rid][0] in ("active", "rejected")), (
        "CAND-rerun-keeps: an answered candidate is as it was after a second run")
    assert after[groups["src/detect.rs"]][0] == "active" and after[comment][0] == "rejected", "CAND-rerun-keeps: the confirmed group and the rejected block"
    new = {rid: v for rid, v in after.items() if rid not in before}
    assert [parse_head(b) for _, _, b in new.values()] == [("comment", "src/new.rs:1")] and all(s == "open" for s, _, _ in new.values()), (
        f"CAND-rerun-new: the moved comment is not asked again, the new one arrives open: {new}")
    initial_run(root, store, Config(root))
    assert _d(store) == after, "CAND-rerun-same: a run that finds nothing new writes no decision record"


def _old_candidate(store, source, ref, title, status="open"):
    rid = store.add_record("D", title, f"source: {source} · {ref}\n\n{title}", domains=["onboard"], author="code", status=status)
    store.link(rid, f"file:{ref.split('::')[0].rsplit(':', 1)[0] if source == 'comment' else ref.split('::')[0]}", "touches")
    return rid


def test_a_store_of_one_candidate_per_line_is_migrated_without_losing_an_answer(project):
    root, store, tmp = project
    store.add_domain("onboard", "onboard", kind="meta")
    kept = _old_candidate(store, "test", "src/detect.rs::one", "src/detect.rs::one", "active")
    open_tests = [_old_candidate(store, "test", f"src/detect.rs::{n}", f"src/detect.rs::{n}") for n in ("two", "three")]
    all_active = [_old_candidate(store, "test", "tests/test_a.py::test_x", "x", "active"), _old_candidate(store, "test", "tests/test_a.py::test_y", "y", "active")]
    rejected_line = _old_candidate(store, "comment", "src/config.rs:2", "are never well formed", "rejected")
    open_lines = [_old_candidate(store, "comment", "src/config.rs:1", "the parser stays lenient"), _old_candidate(store, "comment", "src/config.rs:1", "duplicate of it")]
    twins = [_old_candidate(store, "comment", "src/ui/theme.rs:1", "colours are never read twice") for _ in range(2)]
    initial_run(root, store, Config(root))
    after = _d(store)
    assert sorted(after[t][0] for t in twins) == ["open", "superseded"], "CAND-dedupe-wired: the run collapses the copies an earlier run left of one place"
    assert after[kept][0] == "active" and after[rejected_line][0] == "rejected" and all(after[r][0] == "active" for r in all_active), (
        "CAND-migrate-keeps: no confirmed or rejected answer is lost or changed")
    assert all(after[r][0] == "superseded" for r in open_tests + open_lines), "CAND-migrate-open: the open one-per-line candidates are superseded by the groups"
    groups = {parse_head(b)[1]: s for s, _, b in after.values() if parse_head(b) and parse_head(b)[0] == "test" and s == "open"}
    assert "src/detect.rs" in groups and "tests/test_a.py" not in groups, (
        "CAND-migrate-group: a file with a mixed answer gets an open group; a file whose tests were all confirmed gets none, its answers stand")
    notes = [e["note"] for e in store.db.execute("SELECT note FROM record_events WHERE note LIKE 'grouped into%' OR note LIKE 'duplicate of%'")]
    assert any(n.startswith("grouped into D-") for n in notes) and any(n.startswith("duplicate of D-") for n in notes), f"CAND-migrate-note: each is a record event with its note: {notes}"


def test_two_records_of_one_place_collapse_to_the_answered_one_and_never_touch_an_answered_duplicate(project):
    _, store, _ = project
    store.add_domain("onboard", "onboard", kind="meta")
    a = _old_candidate(store, "git", "abc123", "one")
    b = _old_candidate(store, "git", "abc123", "one", "rejected")
    c = _old_candidate(store, "git", "abc123", "one", "active")
    from locarness.onboard.reconcile import known_findings
    left = collapse_duplicates(store, known_findings(store))
    assert [k.id for k in left] == [b, c] and _d(store)[a][0] == "superseded", "CAND-dedupe: the open duplicate goes, both answered records stay"
    assert covers("test", "a.rs", "a.rs::t") and not covers("test", "a.rs", "b.rs::t") and covers("comment", "f.rs:3-5", "f.rs:4") and not covers("comment", "f.rs:3-5", "g.rs:4"), "CAND-covers"
    assert not covers("test", "a.rs", "a.rs2::t") and not covers("comment", "f.rs:3-5", "f.rs:9"), "CAND-covers-exact: a file and a block contain their own tests and lines, not a neighbour's"


def _store_with(tmp_path, db="q.db"):
    (tmp_path / db).parent.mkdir(parents=True, exist_ok=True)
    store = Store(tmp_path / db)
    store.add_domain("onboard", "onboard", kind="meta")
    ids = {n: _old_candidate(store, "test", f"app/{d}/{n}.rs", f"pinned by 2 tests: a, b") for n, d in (("x", "core"), ("y", "core"), ("z", "ui"))}
    ids["c"] = _old_candidate(store, "comment", "app/core/x.rs:4", "never block")
    ids["g"] = _old_candidate(store, "git", "abc", "Use a instead of b")
    return store, ids


def test_the_review_list_groups_by_source_folder_and_file_and_is_bounded(tmp_path):
    store, ids = _store_with(tmp_path)
    text = "\n".join(cands.review_text(cands.candidates(store)))
    assert text.index("test: 3 candidates") < text.index("comment: 1 candidates") < text.index("git: 1 candidates"), "CAND-list-order: by source"
    assert text.index("app/core/") < text.index("app/ui/") and f"{ids['x']}  app/core/x.rs: pinned by 2 tests: a, b" in text, "CAND-list-group: folder, then file, each with its id and text"
    assert "lc candidates confirm|reject --source test" in text, "the command that answers a group whole is named under it"
    bounded = "\n".join(cands.review_text(cands.candidates(store), per_source=2))
    assert "… 1 more not shown" in bounded and ids["z"] not in bounded, "CAND-list-bound: at most this many a source, and the rest is counted"


def test_a_selector_is_required_and_matches_by_source_path_and_ids(tmp_path):
    store, ids = _store_with(tmp_path)
    found = cands.candidates(store)
    with pytest.raises(ValueError, match="name what to answer"):
        cands.select(found)
    pick = lambda **kw: sorted(c.id for c in cands.select(found, **kw))
    assert pick(source="test") == sorted([ids["x"], ids["y"], ids["z"]]) and pick(path="app/core") == sorted([ids["x"], ids["y"], ids["c"]]), "CAND-select"
    assert pick(path="app/core/x.rs") == sorted([ids["x"], ids["c"]]) and pick(source="test", path="app/ui/") == [ids["z"]] and pick(ids=(ids["g"],)) == [ids["g"]], "CAND-select"
    assert pick(path="app/co") == [], "CAND-select-folder: a path is a file or a whole folder, not a prefix of a name"


def _cli(tmp_path, monkeypatch, capsys, *args):
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(tmp_path))
    code = main(["candidates", *args])
    return code, capsys.readouterr().out


def test_the_command_prints_what_it_would_change_and_writes_only_with_write_each_change_with_its_note(tmp_path, monkeypatch, capsys):
    store, ids = _store_with(tmp_path, ".locarness/project.db")
    store.db.close()
    snapshot = lambda: sorted(tuple(r) for r in Store(tmp_path / ".locarness" / "project.db").db.execute("SELECT record_id, status, note FROM record_events"))
    before = snapshot()
    code, out = _cli(tmp_path, monkeypatch, capsys, "confirm", "--source", "test")
    assert code == 0 and "would change 3 candidates -> active" in out and "add --write to write it" in out and snapshot() == before, (
        "CAND-dry: without --write nothing at all is written")
    assert _cli(tmp_path, monkeypatch, capsys, "confirm")[0] == 2 and snapshot() == before, "CAND-refuse: no selector, no change"
    code, out = _cli(tmp_path, monkeypatch, capsys, "confirm", "--source", "test", "--note", "read them", "--write")
    st = Store(tmp_path / ".locarness" / "project.db")
    assert "confirm: 3 candidates -> active" in out and {st.record(i).status for i in (ids["x"], ids["y"], ids["z"])} == {"active"} and st.record(ids["g"]).status == "open", "CAND-write"
    notes = [r["note"] for r in st.db.execute("SELECT note FROM record_events WHERE record_id = ? ORDER BY rowid", (ids["x"],))]
    assert notes[-1] == "lc candidates confirm: read them (source test)", f"CAND-note: every change is a record event with a note: {notes}"
    _cli(tmp_path, monkeypatch, capsys, "reject", "--path", "app/core", "--write")
    assert Store(tmp_path / ".locarness" / "project.db").record(ids["c"]).status == "rejected" and Store(tmp_path / ".locarness" / "project.db").record(ids["x"]).status == "active", (
        "CAND-only-open: reject takes the open candidates of the path; the confirmed one is not turned round")
    _cli(tmp_path, monkeypatch, capsys, "reopen", "--source", "test", "--write")
    assert {Store(tmp_path / ".locarness" / "project.db").record(i).status for i in (ids["x"], ids["z"])} == {"open"}, "CAND-reopen: an answer is taken back with the same command"
    out = _cli(tmp_path, monkeypatch, capsys, "--status", "rejected")[1]
    assert ids["c"] in out and ids["x"] not in out, "CAND-list-status: the list can show the answered ones"


def test_the_door_names_a_confirmed_test_group_in_one_line_with_its_source_and_nothing_unconfirmed(project):
    root, store, tmp = project
    (root / ".locarness").mkdir(exist_ok=True)
    live = Store(root / ".locarness" / "project.db")
    initial_run(root, live, Config(root))
    assert door.pre_tool_use({"tool_name": "Read", "tool_input": {"file_path": "src/detect.rs"}}, root, set()) == "", "CAND-door-open: an open candidate is never named (R-061)"
    gid = next(r.id for r in live.records(kind="D") if parse_head(r.body) == ("test", "src/detect.rs"))
    live.set_status(gid, "active", note="confirmed")
    line = door.pre_tool_use({"tool_name": "Read", "tool_input": {"file_path": "src/detect.rs"}}, root, set())
    assert line == f"[DECISIONS for src/detect.rs] {gid} · [test] pinned by 4 tests: one, two, three, four", f"CAND-door-line: one line, its source visible: {line!r}"
    long_id = next(r.id for r in live.records(kind="D") if parse_head(r.body) == ("test", "src/long.rs"))
    live.set_status(long_id, "active", note="confirmed")
    long_line = door.pre_tool_use({"tool_name": "Read", "tool_input": {"file_path": "src/long.rs"}}, root, set())
    assert all(n in long_line for n in ("first_case", "second_case", "third_case")) and "…" not in long_line, f"CAND-door-names: a group's tests are named whole, not cut at 100: {long_line!r}"
    assert door.pre_tool_use({"tool_name": "Read", "tool_input": {"file_path": "src/config.rs"}}, root, set()) == "", "the comment blocks of another file are still unconfirmed"
    assert "2 confirmed decisions in the store" in door.session_start(root) and "`lc candidates`" in door.session_start(root), "CAND-door-start: the count and the command"


def test_the_initial_run_writes_only_its_folders_and_its_report_names_the_command(project, capsys, monkeypatch):
    root, store, tmp = project
    before = tree_snapshot(root)
    report = initial_run(root, store, Config(root))
    assert tree_snapshot(root) == before, "CAND-readonly: the grouped run still writes only .locarness/ and graphify-out/ (ONBOARD-readonly)"
    text = "\n".join(report.lines())
    assert "confirm or reject" in text and "`lc candidates confirm --source test --write`" in text and "test files" in text, "CAND-report: the report names the new command"
    for rid in [r.id for r in store.records(kind="D") if r.status == "open"]:
        store.set_status(rid, "rejected", note="all")
    assert "no candidates wait for an answer" in "\n".join(initial_run(root, store, Config(root)).review), "CAND-report-none: a run after every answer says nothing waits"
