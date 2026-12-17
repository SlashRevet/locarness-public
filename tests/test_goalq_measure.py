"""D-217 (R-890), the measurement's library: the confirm step, the rule and the table, the read-only store reader, the clone helpers, the stand-in's script.
Every test is named by an entry of `tests/break_checks.toml` and its assertion message carries the entry's id."""
import sqlite3
from pathlib import Path

import pytest

from locarness.goalq import load
from locarness.goalq.clone import CloneError, clone_at, commit_all, git, take_out
from locarness.goalq.confirm import ConfirmError, confirmed_file, read_answers, sheet_text, tally, template
from locarness.goalq.measure import HandResult, hand_result, judge, report_text
from locarness.goalq.readstore import read_item, run_facts
from locarness.goalq.standin import accepted_steps, changed_paths
from locarness.store import Store

RECORD = Path(__file__).parent / "fixtures" / "goal_questions" / "rust_project" / "L2.toml"
IDS = {"L2": ["g1", "g2", "g3"]}


def test_answers_refuse_a_missing_an_unknown_and_an_unfilled_one():
    ok = {"L2": {"g1": "confirm", "g2": "strike", "g3": "strike-edit"}}
    assert read_answers(ok, IDS) == ok, "CONFIRM-answers: a complete set of answers is read as it is"
    bad = {"L2": {"g1": "confirm", "g2": "maybe", "g9": "strike"}}
    with pytest.raises(ConfirmError) as e:
        read_answers(bad, IDS)
    msg = str(e.value)
    assert "L2.g3: no answer" in msg and "L2.g9: unknown goal" in msg and "'maybe' is not one of" in msg, f"CONFIRM-answers: every problem is named: {msg}"
    with pytest.raises(ConfirmError, match="L2: no answers"):
        read_answers({}, IDS)
    with pytest.raises(ConfirmError, match="is not one of"):
        read_answers(template(IDS), IDS)  # the template's placeholder is not an answer


def test_a_struck_goal_leaves_the_record_and_the_uses_stay():
    qf = load(RECORD)
    kept = confirmed_file(qf, {"g1": "confirm", "g2": "strike", "g3": "strike-edit"})
    assert [q.id for q in kept.questions] == ["g1"], "CONFIRM-strike: only the confirmed goals remain"
    assert kept.uses == qf.uses and kept.values == qf.values, "CONFIRM-strike: the imports and shared values are kept so the rest renders as before"


def test_the_tally_counts_struck_as_edits_and_knows_when_every_goal_is_struck():
    t = tally({"g1": "strike", "g2": "strike-edit", "g3": "confirm"})
    assert (t.filled, t.confirmed, t.struck, t.struck_edit) == (3, 1, 2, 1), "CONFIRM-tally: struck includes the strike-edit ones, which are also counted apart"
    assert tally({"g1": "strike", "g2": "strike-edit"}).all_struck, "CONFIRM-tally: no confirmed goal means all goals struck"
    assert not t.all_struck, "CONFIRM-tally: one confirmed goal is not all struck"


def test_the_sheet_holds_the_request_and_per_goal_an_id_and_a_sentence():
    text = sheet_text({"L2": ("line one\n\nline three", {"g1": "`f` (answer) — situation: s — expected: e"})})
    assert "> line one\n>\n> line three" in text and "- g1: `f` (answer) — situation: s — expected: e" in text, "CONFIRM-sheet: the request and the goal's sentence"
    assert "green" not in text and "reference" not in text, "CONFIRM-sheet: no result of any run is on the sheet"


def test_an_item_counts_only_when_every_hand_written_goal_passes_on_an_accepted_run():
    full = HandResult(3, 3, True)
    assert judge(True, 2, True, full)[0], "MEASURE-judge: accepted with every hand-written goal passing counts"
    assert not judge(True, 2, True, HandResult(3, 2, True))[0], "MEASURE-judge: a hand-written goal that fails does not count"
    assert "2 of 3" in judge(True, 2, True, HandResult(3, 2, True))[1], "MEASURE-judge: the reason says how many"
    assert not judge(True, 2, True, HandResult(3, 0, False))[0], "MEASURE-judge: a file that does not compile does not count"
    assert judge(True, 2, False, None) == (False, "does not count: the run is not accepted"), "MEASURE-judge: an unaccepted run does not count"
    assert judge(True, 0, None, None) == (False, "does not count: all goals struck"), "MEASURE-judge: all struck is named before the run is"
    assert judge(False, 3, True, full) == (False, "does not count: the fill did not end good"), "MEASURE-judge: a fill that did not end good is named first"


def test_the_hand_written_goals_are_read_by_name_from_the_output_of_their_own_file():
    out = "test g1_a ... ok\ntest g2_b ... FAILED\ntest other ... ok\n"
    assert hand_result(out, ["g1_a", "g2_b", "g3_c"]) == HandResult(3, 1, True), "MEASURE-hand: a goal passes when its own line says ok; a missing line is not a pass"
    assert not hand_result("error: could not compile `rust_project`\ntest g1_a ... ok\n", ["g1_a"]).compiled, "MEASURE-hand: a build error means nothing of the file ran"


def test_the_report_counts_the_items_against_the_criterion():
    row = lambda item: {"item": item, "fill_ok": True, "filled": 3, "confirmed": 3, "struck": 0, "struck_edit": 0, "reference": {"g1": "green"}, "why": "applied"}  # noqa: E731
    after = lambda counts: {"counts": counts, "accepted": True, "hand": {"passed": 3, "total": 3}, "why": "x"}  # noqa: E731
    items = ["L1", "L2", "L3", "L4", "L5"]
    text = report_text([row(i) for i in items], {i: after(i != "L5") for i in items})
    assert "4 of 5 items count" in text and "criterion is at least 4 of 5: met" in text, f"MEASURE-criterion: four of five meets the bar: {text}"
    text = report_text([row(i) for i in items], {i: after(i not in ("L4", "L5")) for i in items})
    assert "3 of 5 items count" in text and "not met" in text, f"MEASURE-criterion: three of five does not: {text}"


def make_store(tmp_path, runs):
    """A store with one approved item and the runs `[(end_reason, commit, branch, [seconds, ...]), ...]`."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "project.db"
    store = Store(path)
    store.add_domain("issues", "Issues", kind="code")
    item = store.add_item("L2 Facets", "the request", primary="issues", accept="cargo test --offline --no-fail-fast", budget=20, hooks=["prove", "minimap"])
    store.set_status(item, "approved")
    for reason, commit, branch, seconds in runs:
        rid = store.start_run(item)
        for s in seconds:
            store.add_step(mode="code", prompt="p", output="o", run_id=rid, seconds=s)
        store.end_run(rid, reason, commit_sha=commit, branch=branch)
    store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    store.close()
    return path, item


def test_a_runs_facts_are_read_from_its_store(tmp_path):
    path, item = make_store(tmp_path, [("budget", None, "locarness/P-001-try-1", [1.5, 2.5]), ("accepted", "abc123", None, [3.0])])
    f = run_facts(path, item)
    assert (f.runs, f.steps, f.last_steps, f.end_reason, f.commit, f.accepted) == (2, 3, 1, "accepted", "abc123", True), f"STORE-facts: attempts are the run rows: {f}"
    assert f.model_seconds == 7.0, f"STORE-facts: model seconds are summed over every attempt: {f}"
    lost = run_facts(*make_store(tmp_path / "b", [("budget", None, "locarness/P-001-try-1", [1.0])]))
    assert not lost.accepted and lost.branch == "locarness/P-001-try-1", "STORE-facts: a run that is not accepted names where its changes went"
    with pytest.raises(LookupError):
        run_facts(make_store(tmp_path / "c", [])[0], "P-001")


def test_the_item_is_read_with_its_parameters_and_a_store_with_unflushed_frames_is_refused(tmp_path):
    path, item = make_store(tmp_path, [])
    spec = read_item(path, item)
    assert (spec.title, spec.request, spec.primary, spec.budget, spec.hooks) == ("L2 Facets", "the request", "issues", 20, ("prove", "minimap")), "STORE-wal: the item's parameters"
    wal_dir = tmp_path / "w"
    wal_dir.mkdir()
    live = sqlite3.connect(wal_dir / "project.db")  # a writer with its frames still in the -wal file
    live.execute("PRAGMA journal_mode=WAL")
    live.execute("PRAGMA wal_autocheckpoint=0")
    live.execute("CREATE TABLE t(x)")
    live.commit()
    try:
        assert (wal_dir / "project.db-wal").stat().st_size > 0
        raised = False
        try:
            read_item(wal_dir / "project.db", "P-001")
        except RuntimeError as e:
            raised = "unflushed" in str(e)
        except Exception:
            pass
        assert raised, "STORE-wal: an immutable read would miss the frames in the -wal file, so the store is refused"
    finally:
        live.close()


def make_repo(tmp_path) -> Path:
    repo = tmp_path / "src"
    repo.mkdir()
    git(repo.parent, "init", "-q", "-b", "master", str(repo))
    git(repo, "config", "user.name", "T")
    git(repo, "config", "user.email", "t@example.invalid")
    (repo / "app").mkdir()
    (repo / "app" / "a.rs").write_text("fn a() {}\n")
    (repo / "tests").mkdir()
    (repo / "tests" / "goals_L2.rs").write_text("// hand\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "start")
    return repo


def test_a_clone_has_its_own_branch_at_the_commit_and_no_remote(tmp_path):
    repo = make_repo(tmp_path)
    start = git(repo, "rev-parse", "HEAD").strip()
    (repo / "app" / "a.rs").write_text("fn a() { /* later */ }\n")
    commit_all(repo, "later")
    ws = tmp_path / "ws"
    clone_at(repo, ws, start, "measure-L2")
    assert git(ws, "branch", "--show-current").strip() == "measure-L2" and git(ws, "rev-parse", "HEAD").strip() == start, "CLONE-at: the branch stands at the start commit"
    assert (ws / "app" / "a.rs").read_text() == "fn a() {}\n", "CLONE-at: the tree is the start commit's, not the source's head"
    assert git(ws, "remote").strip() == "", "CLONE-at: no remote is left, nothing can be pushed to the source from the clone"
    with pytest.raises(CloneError, match="exists"):
        clone_at(repo, ws, start, "again")


def test_the_hand_written_file_is_moved_out_and_the_swap_is_one_commit(tmp_path):
    repo = make_repo(tmp_path)
    ws = tmp_path / "ws"
    clone_at(repo, ws, git(repo, "rev-parse", "HEAD").strip(), "m")
    git(ws, "config", "user.name", "T")
    git(ws, "config", "user.email", "t@example.invalid")
    kept = take_out(ws, "tests/goals_L2.rs", tmp_path / "hand")
    assert kept.read_text() == "// hand\n" and not (ws / "tests" / "goals_L2.rs").exists(), "CLONE-swap: the hand-written file is outside the workspace afterwards"
    (ws / "tests" / "goals_L2.rs").write_text("// confirmed\n")
    commit_all(ws, "swap")
    assert git(ws, "status", "--porcelain").strip() == "" and git(ws, "show", "HEAD:tests/goals_L2.rs") == "// confirmed\n", "CLONE-swap: the confirmed file is committed, the tree is clean"
    with pytest.raises(CloneError, match="exists"):
        (ws / "tests" / "goals_L2.rs").write_text("again")
        take_out(ws, "tests/goals_L2.rs", tmp_path / "hand")  # a second file of that name is not put over the first
    with pytest.raises(CloneError, match="not in"):
        take_out(ws, "tests/nope.rs", tmp_path / "hand2")


def test_the_scripted_change_writes_whole_files_and_refuses_what_a_run_could_not_make(tmp_path):
    repo = make_repo(tmp_path)
    start = git(repo, "rev-parse", "HEAD").strip()
    (repo / "app" / "a.rs").write_text("fn a() { 1 }\n")
    (repo / "app" / "b.rs").write_text("fn b() {}\n")
    accepted = commit_all(repo, "accepted")
    steps = accepted_steps(repo, start, accepted)
    writes = {s["call"]["args"]["path"]: s["call"]["args"]["content"] for s in steps if s["call"]["action"] == "write_file"}
    assert writes == {"app/a.rs": "fn a() { 1 }\n", "app/b.rs": "fn b() {}\n"}, f"STANDIN-steps: each changed file whole, as it is on the accepted commit: {writes}"
    assert [s["call"]["action"] for s in steps][-2:] == ["run_tests", "done"], "STANDIN-steps: the tests, then done"
    (repo / "app" / "a.rs").unlink()
    (repo / "README").write_text("x")
    deleted = commit_all(repo, "deleted and outside")
    refused = ""
    try:
        changed_paths(repo, accepted, deleted, "app")
    except CloneError as e:
        refused = str(e)
    assert "not a write under app/" in refused, "STANDIN-steps: a deletion, or a file outside the write roots, is refused: a run could not make it"
