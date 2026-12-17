"""D-220 part 1: goal 2's measure from git and the store: the lines of an accepted change gone or altered, the lines added later, a call that closes a review, the report. A small git
repository and a store stand in for a project; nothing needs the sandbox. Every test is named by an entry of `tests/break_checks.toml` and its assertion message carries the entry's id."""
import asyncio
import json
import subprocess

import pytest

from locarness import gitops
from locarness.cli import main as lc
from locarness.config import init_workspace
from locarness.delegated import measure
from locarness.delegated_report import REVIEW_TITLE
from locarness.token_marks import NO_MARKS
from locarness.engine import Engine
from locarness.engine_record import record_engine
from locarness.mcp_server import build_server
from locarness.service import Harness
from locarness.store import StoreError

BASE = "".join(f"base line {i}\n" for i in range(5))
GOALS = "#[test]\nfn g1_a() {}\n\n#[test]\nfn g2_b() {}\n"


def git(ws, *args):
    return subprocess.run(["git", "-C", str(ws), *args], capture_output=True, text=True, check=True).stdout


def commit(ws, message):
    git(ws, "add", "-A")
    git(ws, "commit", "-q", "-m", message)
    return git(ws, "rev-parse", "HEAD").strip()


def make_repo(tmp_path):
    """A repository with a base commit and an accepted commit that adds ten lines to a.txt, a four-line b.txt and a goals file; returns (path, base, accepted)."""
    ws = tmp_path / "proj"
    (ws / "tests").mkdir(parents=True)
    git(tmp_path, "init", "-q", "-b", "main", str(ws))
    git(ws, "config", "user.name", "T")
    git(ws, "config", "user.email", "t@example.invalid")
    (ws / ".gitignore").write_text(".locarness/\n")
    (ws / "a.txt").write_text(BASE)
    base = commit(ws, "base")
    (ws / "a.txt").write_text(BASE + "".join(f"accepted line {i}\n" for i in range(10)))
    (ws / "b.txt").write_text("".join(f"b line {i}\n" for i in range(4)))
    (ws / "tests" / "goals_X.rs").write_text(GOALS)
    return ws, base, commit(ws, "P-001: the accepted change")


def edit_accepted(ws):
    """A later commit that alters two accepted lines of a.txt and adds three new ones."""
    text = (ws / "a.txt").read_text().replace("accepted line 3\n", "altered line 3\n").replace("accepted line 7\n", "altered line 7\n")
    (ws / "a.txt").write_text(text + "new 1\nnew 2\nnew 3\n")
    return commit(ws, "two altered, three added")


def test_the_lines_a_commit_added_and_those_still_its_are_counted_per_file_and_the_repository_is_not_touched(tmp_path):
    ws, base, accepted = make_repo(tmp_path)
    before = (git(ws, "status", "--porcelain=v1", "--ignored"), git(ws, "rev-parse", "HEAD"), git(ws, "for-each-ref"))
    m = measure(ws, accepted, accepted)
    assert (m.added, m.kept, m.changed, m.later, m.used_as_is) == (10 + 4 + 5, 19, 0, 0, True), f"DELEG-kept: at the accepted head every added line is still its own: {m.to_dict()}"
    assert {f.path: (f.added, f.kept) for f in m.files} == {"a.txt": (10, 10), "b.txt": (4, 4), "tests/goals_X.rs": (5, 5)}, "DELEG-kept: per file"
    edit_accepted(ws)
    before = (git(ws, "status", "--porcelain=v1", "--ignored"), git(ws, "rev-parse", "HEAD"), git(ws, "for-each-ref"))
    m = measure(ws, accepted, "HEAD")
    assert (m.changed, m.kept) == (2, 17) and m.files[0].path == "a.txt" and m.files[0].changed == 2, f"DELEG-kept: two lines altered since: {m.to_dict()}"
    assert before == (git(ws, "status", "--porcelain=v1", "--ignored"), git(ws, "rev-parse", "HEAD"), git(ws, "for-each-ref")), "DELEG-kept: read-only on the repository"


def test_two_altered_lines_and_three_added_ones_are_two_changed_and_three_later_not_five(tmp_path):
    ws, base, accepted = make_repo(tmp_path)
    edit_accepted(ws)
    m = measure(ws, accepted, "HEAD")
    assert m.changed == 2, f"DELEG-changed: the lines gone or altered since acceptance: {m.to_dict()}"
    assert m.later == 3 and m.later_by_file == {"a.txt": 3} and not m.used_as_is, f"DELEG-later: the lines added beyond the ones that replace an accepted line: {m.to_dict()}"


def test_a_file_removed_since_counts_every_added_line_changed_and_a_rename_is_followed(tmp_path):
    ws, base, accepted = make_repo(tmp_path)
    git(ws, "rm", "-q", "b.txt")
    git(ws, "mv", "tests/goals_X.rs", "tests/goals_Y.rs")
    commit(ws, "b removed, the goals file renamed")
    m = measure(ws, accepted, "HEAD")
    files = {f.path: f for f in m.files}
    assert (files["b.txt"].changed, files["b.txt"].note) == (4, "gone"), f"DELEG-gone: a file removed since counts every added line as changed: {files['b.txt']}"
    assert (files["tests/goals_X.rs"].changed, files["tests/goals_X.rs"].note) == (0, "renamed to tests/goals_Y.rs"), f"DELEG-renamed: a rename is followed, its lines are still the commit's: {files['tests/goals_X.rs']}"
    assert m.changed == 4, "DELEG-gone: and only the removed file's lines are changed"


def test_a_binary_file_is_named_and_not_counted(tmp_path):
    ws, base, accepted = make_repo(tmp_path)
    (ws / "img.bin").write_bytes(bytes(range(256)) * 4)
    binary = commit(ws, "a binary file")
    m = measure(ws, binary, "HEAD")
    assert [(f.path, f.note, f.counted) for f in m.files] == [("img.bin", "binary", False)] and m.added == 0 and m.used_as_is, f"DELEG-binary: named, not counted: {m.to_dict()}"


def make_harness(tmp_path, accepted=True):
    ws, base, commit_sha = make_repo(tmp_path)
    init_workspace(ws)
    h = Harness(ws)
    h.add_domain("calc", "Calc")
    item = h.store.add_item("An item", "the request", primary="calc", accept="cargo test", budget=10, hooks=["prove"], goals="tests/goals_X.rs")
    h.store.set_status(item, "approved")
    rid = h.store.start_run(item)
    h.store.add_step(mode="code", prompt="p", output="o", run_id=rid, seconds=2.5)
    h.store.add_step(mode="code", prompt="p", output="o", run_id=rid, seconds=1.5)
    h.store.end_run(rid, "accepted" if accepted else "to_plan", commit_sha=commit_sha if accepted else None, branch=None if accepted else "locarness/P-001-try-1")
    return h, item, commit_sha


def test_the_report_lists_the_item_with_its_goals_runs_accepted_change_review_engine_and_no_tokens(tmp_path):
    h, item, accepted = make_harness(tmp_path)
    record_engine(h.store, Engine(True, "pkg", "2.67.0", {"--spec-type": "none"}), item_id=item)
    (e,) = h.delegated_items()
    assert e["goals"] == {"count": 2, "source": "file"} and e["runs"] == {"attempts": 1, "steps": 2, "model_seconds": 4.0, "last_ending": "accepted"}, f"DELEG-report: goals and runs: {e}"
    assert e["accepted"]["commit"] == accepted and e["accepted"]["added"] == 19 and e["accepted"]["removed"] == 0 and len(e["accepted"]["files"]) == 3, f"DELEG-report: the accepted change: {e['accepted']}"
    assert e["engine"]["version"] == "2.67.0" and e["tokens"] == {"sessions": [], "note": NO_MARKS}, f"DELEG-report: the engine a run recorded, no marks: {e}"
    h.store.add_record("EV", "goal record for P-001: 2 goals in tests/goals_X.rs", "item = 'X'", domains=["calc"], author="user")
    h.store.link(h.store.records(kind="EV")[-1].id, item, "evidence_for")
    assert h.delegated_items()[0]["goals"]["source"] == "record", "DELEG-report: a goal record kept with the item makes its goals a record's"


def test_before_a_review_is_closed_the_count_at_the_current_head_is_provisional_and_after_it_is_not(tmp_path):
    h, item, accepted = make_harness(tmp_path)
    edit_accepted(h.ws)
    r = h.delegated_items()[0]["review"]
    assert (r["closed"], r["provisional"], r["changed"], r["later"]) == (False, True, 2, 3), f"DELEG-provisional: the same count at the current head, named provisional: {r}"
    h.close_review(item)
    r = h.delegated_items()[0]["review"]
    assert (r["closed"], r["provisional"], r["changed"], r["used_as_is"]) == (True, False, 2, False) and r["head"] == gitops.head(h.ws), f"DELEG-provisional: closed, no longer provisional: {r}"


def test_a_review_is_closed_at_the_head_with_the_measure_as_a_record_linked_to_the_item(tmp_path):
    h, item, accepted = make_harness(tmp_path)
    answer = h.close_review(item, note="looked it over")
    assert answer["used_as_is"] is True and answer["measure"]["changed"] == 0 and answer["head"] == accepted and not answer["provisional"], f"DELEG-close: at the accepted head nothing is changed: {answer}"
    rec = h.store.record(answer["record"])
    body = json.loads(rec.body)
    assert rec.title.startswith(REVIEW_TITLE) and body["head"] == accepted and body["note"] == "looked it over" and body["measure"]["added"] == 19, f"DELEG-close: the measure is the record's body: {body}"
    assert any(f == rec.id and t == item and typ == "evidence_for" for f, t, typ in h.store.record(item).links), "DELEG-close: linked evidence_for the item"


def test_an_item_without_an_accepted_run_is_listed_with_its_ending_and_no_measure_and_its_review_is_refused(tmp_path):
    h, item, _ = make_harness(tmp_path, accepted=False)
    try:
        e = h.delegated_items()[0]
    except Exception as ex:
        pytest.fail(f"DELEG-unaccepted: an item without an accepted run is listed, not a crash: {ex!r}")
    assert e["runs"]["last_ending"] == "to_plan" and e["accepted"] is None and e["review"] is None, f"DELEG-unaccepted: its ending, no measure: {e}"
    refused = ""
    try:
        h.close_review(item)
    except Exception as ex:
        refused = f"{type(ex).__name__}: {ex}"
    assert refused.startswith("StoreError") and "no accepted run" in refused and "to_plan" in refused, f"DELEG-refuse: a review of an item without an accepted run is refused: {refused!r}"
    assert not h.store.evidence_of(item, REVIEW_TITLE), "DELEG-refuse: nothing was recorded"
    with pytest.raises(StoreError, match="not a plan item"):
        h.close_review("EV-001")


def test_closing_a_review_again_adds_a_second_record_and_the_report_reads_the_last(tmp_path):
    h, item, accepted = make_harness(tmp_path)
    first = h.close_review(item)
    edit_accepted(h.ws)
    second = h.close_review(item, "after my edits")
    assert [r.id for r in h.store.evidence_of(item, REVIEW_TITLE)] == [first["record"], second["record"]], "DELEG-last: two records"
    r = h.delegated_items()[0]["review"]
    assert r["record"] == second["record"] and (r["changed"], r["later"], r["note"]) == (2, 3, "after my edits"), f"DELEG-last: the report reads the last closing: {r}"


def test_lc_review_done_and_lc_delegated_print_the_measure_and_a_refusal_exits_non_zero(tmp_path, monkeypatch, capsys):
    h, item, accepted = make_harness(tmp_path)
    edit_accepted(h.ws)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(h.ws))
    assert lc(["review-done", item, "--note", "n"]) == 0
    out = capsys.readouterr().out
    assert "changed after acceptance 2, later lines in the same files 3" in out and "not used as is" in out, f"DELEG-cli: review-done prints the count: {out!r}"
    assert lc(["delegated"]) == 0
    table = capsys.readouterr().out
    assert "2 (file)" in table and "closed at" in table and "no marks" in table, f"DELEG-cli: the table: {table!r}"
    assert lc(["delegated", "--json"]) == 0 and json.loads(capsys.readouterr().out)[0]["review"]["changed"] == 2, "DELEG-cli: --json"
    h2, item2, _ = make_harness(tmp_path / "x", accepted=False)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(h2.ws))
    assert lc(["review-done", item2]) == 2 and "no accepted run" in capsys.readouterr().err, "DELEG-cli: a refusal is an error, exit 2"


def test_the_mcp_tools_close_a_review_and_list_the_items_and_say_the_count_is_codes(tmp_path):
    h, item, accepted = make_harness(tmp_path)
    tools = {t.name: t for t in asyncio.run(build_server(h).list_tools())}
    assert {"close_review", "delegated_items"} <= set(tools), f"DELEG-mcp: both tools: {sorted(tools)}"
    assert "counted by code from git" in tools["close_review"].description and "code's count" in tools["delegated_items"].description, "DELEG-mcp: the descriptions say whose count it is"
