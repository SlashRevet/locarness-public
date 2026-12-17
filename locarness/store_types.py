"""The store's data types, vocabularies and small helpers (split out of store.py by record type, D-047 a).

Shared by the per-record-type parts of the store (`store_blocks.py`, `store_records.py`, `store_runs.py`,
`store_search.py`); `store.py` re-exports every public name, so callers keep importing from `locarness.store`.
"""
from __future__ import annotations

import json

import re
from dataclasses import dataclass
from datetime import datetime, timezone

RECORD_KINDS = {"D", "S", "C", "Q", "A", "EV", "F", "P"}
# Allowed statuses per kind (ANC-5 for records, PLAN-3 for plan items).
STATUSES = {
    "P": {"proposed", "approved", "active", "done", "blocked", "dropped"},
    "default": {"open", "active", "done", "superseded", "rejected"},
}
LINK_TYPES = {"answers", "supersedes", "worked_out_in", "implements", "blocks", "touches", "evidence_for", "in_domain", "depends_on", "corrects"}
BLOCK_KINDS = {"para", "list", "table", "code", "heading"}

_TAG = re.compile(r"^[a-z][a-z0-9_]{0,15}$")
_ANCHOR = re.compile(r"^\[?([A-Za-z][A-Za-z0-9_]*)\.(\d+)(?:-(\d+))?\]?$")


class StoreError(ValueError):
    """A request the store refuses: unknown tag, unknown id, a forbidden transition."""


@dataclass(frozen=True)
class Block:
    seq: int
    anchor: str  # current alias, e.g. 'auth.47'
    tag: str
    kind: str
    text: str
    important: bool
    author: str
    step_id: str | None

    @property
    def label(self) -> str:
        """The anchor as shown: upper case for important blocks (case = importance, §5.2)."""
        return self.anchor.upper() if self.important else self.anchor


@dataclass(frozen=True)
class Record:
    id: str
    kind: str
    title: str
    body: str
    status: str
    author: str
    supersedes: str | None
    domains: tuple[str, ...]
    links: tuple[tuple[str, str, str], ...]  # (from_id, to_id, type), both directions


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def block_ref(seq: int) -> str:
    """How a block is named as a link target: '#<seq>'."""
    return f"#{seq}"


def stored_step(row) -> dict | None:
    """D-201: a stored step's read call `{"note", "call": {"action", "args"}}`: the `call` column a run writes for every
    valid step in either reply form, else the raw `output` parsed as JSON (steps recorded before the column, or a row
    selected without it); None when neither holds an object. Resume, the web step log and the bench all read this."""
    keys = row.keys() if hasattr(row, "keys") else ()
    text = row["call"] if "call" in keys and row["call"] else row["output"]
    try:
        data = json.loads(text or "")
    except (json.JSONDecodeError, TypeError):
        return None
    return data if isinstance(data, dict) else None
