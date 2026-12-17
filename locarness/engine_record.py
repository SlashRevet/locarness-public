"""D-213's amendment (R-882): where the engine of a load is kept, and what it is compared with.

An engine is an EV record (`engine: <line>`, the facts as JSON, author `code`) in the meta domain `model_load` where D-122's loads already live; a run's engine record is
linked `evidence_for` the item it ran. EV is what a run's checks already use for what code saw. `last_engine` is the latest known engine record, the baseline of the
difference line (`engine.difference`) at `lc model up` and at a run's start.
"""
from __future__ import annotations

import json

from .backend import LOAD_TAG
from .engine import Engine, difference

TITLE = "engine: "


def last_engine(store) -> tuple[str, Engine] | None:
    """(record id, engine) of the latest engine record that names a known engine; None when there is none."""
    if not any(r["tag"] == LOAD_TAG for r in store.domains()):
        return None
    for rec in reversed(store.records(kind="EV", domain=LOAD_TAG)):
        if rec.title.startswith(TITLE):
            try:
                e = Engine.from_dict(json.loads(rec.body))
            except ValueError:
                continue
            if e.known:
                return rec.id, e
    return None


def item_engine(store, item_id: str) -> dict | None:
    """The engine a run of the item recorded at its start (the latest such record linked to the item), as its facts; None when none was recorded."""
    for rec in reversed(store.evidence_of(item_id, TITLE)):
        try:
            return {**json.loads(rec.body), "record": rec.id}
        except ValueError:
            continue
    return None


def record_engine(store, engine: Engine, *, item_id: str | None = None, note: str = "") -> tuple[str, str]:
    """Keep the engine as an EV record (linked `evidence_for` the item when there is one) and return (its id, the difference line against the last known record, "" if none).
    The difference is computed before the record is written, and is kept in the record."""
    if not any(r["tag"] == LOAD_TAG for r in store.domains()):
        store.add_domain(LOAD_TAG, "model loads the harness started itself (D-122)", kind="meta", description="each load's facts, and the engine of each load and run (D-213)")
    previous = last_engine(store)
    diff = difference(previous[1] if previous else None, engine)
    facts = {**engine.to_dict(), **({"differs": diff, "last_record": previous[0]} if diff and previous else {}), **({"note": note} if note else {})}
    rid = store.add_record("EV", TITLE + engine.line().removeprefix("engine: "), json.dumps(facts, indent=1), domains=[LOAD_TAG], author="code")
    if item_id:
        store.link(rid, item_id, "evidence_for")
    return rid, diff


__all__ = ["TITLE", "item_engine", "last_engine", "record_engine"]
