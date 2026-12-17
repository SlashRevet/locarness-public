"""The store: one SQLite file per project, the backbone of the harness (D-002, PLAN.md §16).

What lives in it, one module per record type (split by record type, D-047 a):
- domains, the hub every block and record hangs off (§5.3), and
  blocks, the whole chat in order; a block's identity is its `seq` (D-022), with
  anchors, `[domain.n]` aliases of blocks; a re-tag adds an alias and old ones keep resolving   → store_blocks.py
- records (D S C Q A EV F P) with domains, typed links, and an append-only status history,
  plan items and review flags                                                                     → store_records.py
- exchanges, runs, steps (T-####), and provenance: what each step was fed or fetched (ANC-9)     → store_runs.py
- the keyword search over blocks and records (LOOKUP-1)                                           → store_search.py
- the data types and vocabularies they share                                                      → store_types.py
- the SQL schema and its migrations                                                               → store_schema.py

`Store` composes the parts; this module opens the file, migrates it, and hands out ids. Every public name
of the parts is importable from here, as before the split.

Nothing is deleted. Text is never edited in place (PRIN-4); a changed decision is a new record
that supersedes the old one. Status changes are logged in `record_events`.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .store_blocks import BlockStore
from .store_records import RecordStore
from .store_runs import RunStore
from .store_schema import MIGRATIONS, SCHEMA_SQL, SCHEMA_VERSION
from .store_search import SearchStore
from .store_types import (  # noqa: F401  re-exported: callers import these from locarness.store
    _ANCHOR,
    _TAG,
    BLOCK_KINDS,
    LINK_TYPES,
    RECORD_KINDS,
    STATUSES,
    Block,
    Record,
    StoreError,
    _now,
    stored_step,
    block_ref,
)


class Store(BlockStore, RecordStore, RunStore, SearchStore):
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.db = sqlite3.connect(self.path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA journal_mode = WAL")  # a background run and the frontends read and write concurrently
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            with self.db:
                self.db.executescript(SCHEMA_SQL)
                self.db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        elif version > SCHEMA_VERSION:
            raise StoreError(f"store schema v{version} is newer than this code (v{SCHEMA_VERSION})")
        while version < SCHEMA_VERSION and version > 0:
            with self.db:
                self.db.execute(MIGRATIONS[version])
                version += 1
                self.db.execute(f"PRAGMA user_version = {version}")

    def close(self) -> None:
        self.db.close()

    # -- ids -----------------------------------------------------------------------------------
    def _next_id(self, kind: str) -> str:
        row = self.db.execute(
            "INSERT INTO counters(kind, n) VALUES (?, 1) ON CONFLICT(kind) DO UPDATE SET n = n + 1 RETURNING n",
            (kind,),
        ).fetchone()
        width = 4 if kind == "T" else 3
        return f"{kind}-{row['n']:0{width}d}"
