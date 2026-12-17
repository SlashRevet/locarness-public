"""The questions panel (UI-6, D-131, D-016): the project's open `Q` records, and the UI's one write, an answer.

A question is a `Q` record (PLAN §5.4): the initial run writes the review list as such (ONBOARD-1 unit 7), plan mode
will write its own. Options live in the record's body as lines `(a) …`; a line that says "(recommended)" marks the
recommendation. An answer sets the record `done` with the answer's text as the status event's note, so the history
keeps the question and its answer together; parsing an answer into D, S or C records is ASK-4 (P5), not here.
"""
from __future__ import annotations

import re

from ..store import Store, StoreError

_OPTION = re.compile(r"^\(([a-z])\)\s+(.*)$")
RECOMMENDED = "(recommended)"


def options_of(body: str) -> list[dict]:
    """The `(a) …` lines of a body, each with whether it is the recommendation."""
    out = []
    for line in body.splitlines():
        m = _OPTION.match(line.strip())
        if m:
            text = m.group(2).strip()
            out.append({"key": m.group(1), "text": text.replace(RECOMMENDED, "").strip(), "recommended": RECOMMENDED in text})
    return out


def open_questions(store: Store) -> list[dict]:
    """The open `Q` records, newest first, with their options."""
    rows = store.records(kind="Q", status="open")  # insertion order; a Record carries no timestamp
    created = {r["id"]: r["created_at"] for r in store.db.execute("SELECT id, created_at FROM records WHERE kind = 'Q'")}
    return [{"id": r.id, "title": r.title, "body": r.body, "domains": list(r.domains), "created": created.get(r.id, ""),
             "options": options_of(r.body)} for r in reversed(rows)]


def answer_text(payload: dict, options: list[dict]) -> str:
    """The answer as one line: the chosen option's key and text, the free text, or both (`a — text`)."""
    key = str(payload.get("option") or "").strip()
    text = str(payload.get("text") or "").strip()
    if key:
        chosen = next((o for o in options if o["key"] == key), None)
        if chosen is None:
            raise StoreError(f"no option {key!r}")
        key = f"{key} — {chosen['text']}"
    return " · ".join(p for p in (key, text) if p)


def answer(store: Store, rid: str, payload: dict) -> dict:
    """The one write: an open `Q` record becomes `done`, the answer in the event's note. Refused otherwise."""
    rec = store.record(rid)
    if rec.kind != "Q" or rec.status != "open":
        raise StoreError(f"{rid} is not an open question ({rec.kind}, {rec.status})")
    line = answer_text(payload, options_of(rec.body))
    if not line:
        raise StoreError("an answer needs an option or a text")
    store.set_status(rid, "done", note=line)
    return {"id": rid, "status": "done", "answer": line}
