"""D-220 part 1 (R-580, R-906): goal 2's measure per delegated item, from the store and git alone: a call that closes a review, and a report of every item with a run.

`close_review` records the workspace's head, with the measure at that head (`delegated.measure`), as an EV record of the item's primary domain linked `evidence_for` the item:
EV is what code saw and counted, and `evidence_for` is the link a run's checks, D-219's goal record and the engine already use to hang a fact on an item. Closing again adds
a second record; the report reads the last. `delegated_items` lists every plan item with at least one run. Nothing in it is typed in by the one who delegates. Part 2 (the
delegating session's tokens, D-220 part 2) comes from the door's hook marks (`token_marks`).
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import gitops
from .delegated import GitReadError, change_of, measure
from .engine_record import item_engine
from .goalq.readstore import facts_on
from .proofs import goals_of
from .store import Store, StoreError
from .take import is_taken
from .token_marks import has_review_mark, tokens_of

REVIEW_TITLE = "review closed: "
RECORD_TITLE = "goal record for "  # D-219's EV record of an item added with a goal record


def accepted_commit(store: Store, item_id: str) -> str | None:
    """The commit of the item's last accepted run; None when no run was accepted."""
    for run in reversed(store.runs_of(item_id)):
        if run["end_reason"] == "accepted" and run["commit_sha"]:
            return run["commit_sha"]
    return None


def _repo_problem(ws: Path) -> str:
    return "" if gitops.is_repo(ws) else f"{ws} is not a git repository: the measure is read from its history"


def close_review(store: Store, ws: Path, item_id: str, note: str = "") -> dict:
    """Close the item's review at the workspace's head: the measure of its accepted change at that head, kept as a record. Refused for an item with no accepted run."""
    row = store.item(item_id)  # raises StoreError for an id that is not a plan item
    commit = accepted_commit(store, item_id)
    if commit is None:
        last = (store.runs_of(item_id) or [None])[-1]
        raise StoreError(f"{item_id} has no accepted run (" + (f"its last run ended {last['end_reason'] or 'unfinished'}" if last else "it has not run") + "): there is no change to review")
    if problem := _repo_problem(ws):
        raise StoreError(problem)
    if not is_taken(ws, commit):  # D-221: a result still in its checkout is not in the history the measure reads
        raise StoreError(f"the result of {item_id} is not in the workspace's history yet (its accepted commit {commit[:10]} is on the branch locarness/{item_id}): `lc take {item_id}` first")
    head = gitops.head(ws)
    try:
        m = measure(ws, commit, head)
    except GitReadError as e:
        raise StoreError(f"the measure could not be read from git: {e}") from e
    body = {"item": item_id, "commit": commit, "head": head, "closed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "note": note, "measure": m.to_dict()}
    rid = store.add_record("EV", f"{REVIEW_TITLE}{item_id} at {head[:10]}: {m.changed} changed, {m.later} later", json.dumps(body, indent=1), domains=[row["primary_tag"]], author="code")
    store.link(rid, item_id, "evidence_for")
    return {"item": item_id, "record": rid, "commit": commit, "head": head, "provisional": False, "measure": m.to_dict(), "used_as_is": m.used_as_is}


def last_closing(store: Store, item_id: str) -> dict | None:
    """The body of the item's last review record, with its record id; None when the review is not closed."""
    for rec in reversed(store.evidence_of(item_id, REVIEW_TITLE)):
        try:
            return {**json.loads(rec.body), "record": rec.id}
        except ValueError:
            continue
    return None


def goal_count(ws: Path, goals: str, commit: str | None) -> int | None:
    """How many goals the item's goals file states: as it is at the accepted commit, else at the head; None when the file is in neither."""
    if not goals:
        return 0
    path = Path(ws) / goals
    if commit:
        text = subprocess.run(["git", "-C", str(ws), "show", f"{commit}:{goals}"], capture_output=True, text=True)
        if text.returncode == 0:
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / Path(goals).name
                f.write_text(text.stdout, encoding="utf-8")
                return len(goals_of(f))
    return len(goals_of(path)) if path.is_file() else None


def _review(store: Store, ws: Path, item_id: str, commit: str) -> dict:
    closing = last_closing(store, item_id)
    if closing:
        m = closing["measure"]
        return {"closed": True, "record": closing["record"], "head": closing["head"], "closed_at": closing["closed_at"], "note": closing.get("note", ""), "changed": m["changed"],
                "later": m["later"], "used_as_is": m["used_as_is"], "provisional": False,
                "closed_outside_session": not has_review_mark(ws, item_id)}  # `lc review-done` leaves no mark: a closing with none was made outside a session
    try:
        m = measure(ws, commit, gitops.head(ws)).to_dict()
    except (GitReadError, subprocess.SubprocessError) as e:
        return {"closed": False, "provisional": True, "error": str(e)}
    return {"closed": False, "provisional": True, "head": m["reference"], "changed": m["changed"], "later": m["later"], "used_as_is": m["used_as_is"]}


def _result(ws: Path, item_id: str, commit: str) -> dict:
    """D-221: whether the accepted result is in the project's history ("result not taken" until it is) and, when not, the branch that holds it."""
    taken = is_taken(ws, commit)
    return {"taken": taken, **({} if taken else {"branch": f"locarness/{item_id}", "state": "result not taken"})}


def _item_entry(store: Store, ws: Path, rec) -> dict | None:
    try:
        facts = facts_on(store.db, rec.id)
    except LookupError:
        return None
    row, commit = store.item(rec.id), accepted_commit(store, rec.id)
    record = bool(store.evidence_of(rec.id, RECORD_TITLE))
    entry = {"id": rec.id, "title": rec.title, "status": rec.status,
             "goals": {"count": goal_count(ws, row["goals"], commit), "source": "record" if record else "file" if row["goals"] else "none"},
             "runs": {"attempts": facts.runs, "steps": facts.steps, "model_seconds": facts.model_seconds, "last_ending": facts.end_reason},
             "accepted": None, "review": None, "engine": item_engine(store, rec.id), "tokens": tokens_of(ws, rec.id)}
    if commit and gitops.is_repo(ws):
        try:
            c = change_of(ws, commit)
            entry["accepted"] = {"commit": commit, "files": list(c.files), "added": c.added, "removed": c.removed, **({"binary": list(c.binary)} if c.binary else {})}
            result = _result(ws, rec.id, commit)
            if not result["taken"]:  # D-221: only a result still in its checkout says so; an item whose commit is in the history reads as before
                entry["result"] = result
            entry["review"] = _review(store, ws, rec.id, commit) if result["taken"] else {"closed": False, "provisional": True, "note": f"result not taken: `lc take {rec.id}` first"}
        except GitReadError as e:
            entry["accepted"] = {"commit": commit, "error": str(e)}
    return entry


def delegated_items(store: Store, ws: Path) -> list[dict]:
    """Every plan item with at least one run, in the order they were made."""
    return [e for rec in store.records(kind="P") if (e := _item_entry(store, ws, rec))]


__all__ = ["REVIEW_TITLE", "accepted_commit", "close_review", "delegated_items", "goal_count", "last_closing"]
