"""D-127 (R-061): the session-start line says what is true of a store without shims: confirmed decisions as decisions, open candidates as
candidates still to confirm, and counts the set the door can actually name before a read (Store.decisions_touching)."""
from test_door import _project

from locarness import door
from locarness.store import Store


def _store(tmp_path):
    root = _project(tmp_path, shims=False)
    store = Store(root / ".locarness" / "project.db")
    store.add_domain("ui", "UI", kind="code")
    return root, store


def _decision(store, title, path, status):
    rid = store.add_record("D", title, domains=["ui"], author="code" if status == "open" else "user", status=status)
    store.link(rid, f"file:{path}", "touches")
    return rid


def test_a_store_with_candidates_only_says_none_is_confirmed_and_names_the_command(tmp_path):
    root, store = _store(tmp_path)
    for n in range(3):
        _decision(store, f"candidate {n}", f"app/f{n}.py", "open")
    text = door.session_start(root)
    assert "no confirmed decisions in the store, 3 candidates still to confirm" in text and "`lc status D-### active|rejected`" in text and "none are shown until then" in text, (
        f"DOOR-start-open: candidates are not decisions, and the line says how to confirm one: {text!r}")
    assert door.decisions_for(root, "app/f0.py") == [], "and the door names none of them"


def test_a_store_with_confirmed_decisions_counts_those_the_door_can_name(tmp_path):
    root, store = _store(tmp_path)
    _decision(store, "one", "app/a.py", "active")
    two = _decision(store, "two", "app/a.py", "active")
    store.link(two, "file:app/b.py", "touches")
    store.add_record("D", "confirmed but touching no file", domains=["ui"], author="user")
    text = door.session_start(root)
    assert "2 confirmed decisions in the store" in text and "candidate" not in text, (
        f"DOOR-start-confirmed: the count is the decisions with a file the door can name, not every active record: {text!r}")
    assert len(door.decisions_for(root, "app/a.py")) == 2 and store.nameable_decisions() == 2, "DOOR-start-same: one definition for the lookup and the count"


def test_a_store_with_both_says_both_and_a_confirmed_candidate_moves_from_one_count_to_the_other(tmp_path):
    root, store = _store(tmp_path)
    _decision(store, "kept", "app/a.py", "active")
    moved = _decision(store, "pending", "app/b.py", "open")
    _decision(store, "pending too", "app/c.py", "open")
    assert "1 confirmed decision in the store, 2 candidates still to confirm" in door.session_start(root), "DOOR-start-both: both counts"
    store.set_status(moved, "active", note="confirmed")
    text = door.session_start(root)
    assert "2 confirmed decisions in the store, 1 candidate still to confirm" in text and len(door.decisions_for(root, "app/b.py")) == 1, (
        f"DOOR-start-moves: confirming moves a candidate from one count to the other, and the door then names it: {text!r}")
