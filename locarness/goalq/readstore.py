"""D-217 (R-890), what the measurement reads from a project store, read-only: an item's parameters (to add the same item to a fresh store) and a finished run's facts.

The store is opened `immutable=1`: SQLite takes no lock and writes nothing, not even the `-shm` file a read-only open of a WAL database touches, so a store that is
somebody's record (the RustProject copy's) stays byte for byte as it is. That reads the main file only, so a store with frames waiting in its `-wal` is refused.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


def _ro(db: Path) -> sqlite3.Connection:
    wal = Path(f"{Path(db).resolve()}-wal")
    if wal.exists() and wal.stat().st_size > 0:
        raise RuntimeError(f"{db} has unflushed frames in {wal.name}; an immutable read would miss them (open the store once with a writer to checkpoint it, on a copy)")
    con = sqlite3.connect(f"file:{Path(db).resolve()}?immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    return con


@dataclass(frozen=True)
class ItemSpec:
    id: str
    title: str
    request: str
    primary: str  # the item's domain tag
    accept: str
    budget: int  # the base; the goals add their steps when the item is added (D-124)
    hooks: tuple[str, ...]


@dataclass(frozen=True)
class DomainSpec:
    tag: str
    title: str
    kind: str
    description: str


def read_item(db: Path, item_id: str) -> ItemSpec:
    with closing(_ro(db)) as con:
        r = con.execute("SELECT r.title, r.body, p.primary_tag, p.accept_cmd, p.budget_steps, p.hooks FROM records r JOIN plan_items p ON p.record_id = r.id WHERE r.id = ?",
                        (item_id,)).fetchone()
    if r is None:
        raise LookupError(f"no item {item_id} in {db}")
    return ItemSpec(item_id, r["title"], r["body"], r["primary_tag"], r["accept_cmd"], int(r["budget_steps"]), tuple(json.loads(r["hooks"] or "[]")))


def read_domain(db: Path, tag: str) -> DomainSpec:
    with closing(_ro(db)) as con:
        r = con.execute("SELECT tag, title, kind, description FROM domains WHERE tag = ?", (tag,)).fetchone()
    if r is None:
        raise LookupError(f"no domain {tag} in {db}")
    return DomainSpec(r["tag"], r["title"], r["kind"], r["description"])


@dataclass(frozen=True)
class RunFacts:
    """What a store says of an item's runs: attempts are its run rows (a restart is a new run, D-117), steps and seconds are summed over them."""
    runs: int
    end_reason: str  # the last run's ending: accepted, budget, blocked, error, ...; `unfinished` when it has none
    steps: int
    last_steps: int
    model_seconds: float
    commit: str  # the accepted run's commit; empty when none was accepted
    branch: str  # where a run that did not end accepted left its changes

    @property
    def accepted(self) -> bool:
        return self.end_reason == "accepted"


def facts_on(con: sqlite3.Connection, item_id: str) -> RunFacts:
    """An item's run facts from an open connection (rows by name): the store of a running harness (`Store.db`) or a read-only one (`run_facts`). Raises LookupError when the item has no run."""
    runs = con.execute("SELECT id, end_reason, commit_sha, branch FROM runs WHERE item_id = ? ORDER BY id", (item_id,)).fetchall()
    if not runs:
        raise LookupError(f"no run of {item_id}")
    steps = {r["id"]: con.execute("SELECT COUNT(*), COALESCE(SUM(seconds), 0) FROM steps WHERE run_id = ?", (r["id"],)).fetchone() for r in runs}
    last = runs[-1]
    accepted = next((r for r in reversed(runs) if r["end_reason"] == "accepted"), None)
    return RunFacts(len(runs), last["end_reason"] or "unfinished", sum(s[0] for s in steps.values()), steps[last["id"]][0],
                    round(sum(s[1] for s in steps.values()), 1), (accepted["commit_sha"] if accepted else last["commit_sha"]) or "", last["branch"] or "")


def run_facts(db: Path, item_id: str) -> RunFacts:
    """Raises LookupError when the item has no run."""
    with closing(_ro(db)) as con:
        return facts_on(con, item_id)


__all__ = ["DomainSpec", "ItemSpec", "RunFacts", "facts_on", "read_domain", "read_item", "run_facts"]
