"""The store's chat half: domains, blocks and their anchors (split out of store.py by record type, D-047 a).

A block's identity is its `seq` (D-022); anchors `[domain.n]` are aliases, and a re-tag adds one while the old
ones keep resolving. Domains live here because every anchor is numbered per domain (§5.3).
"""
from __future__ import annotations

import sqlite3

from .store_types import _ANCHOR, _TAG, BLOCK_KINDS, Block, StoreError, _now


class BlockStore:
    """Mixin of `Store`: domains, blocks, anchors. Needs `self.db`."""

    db: sqlite3.Connection

    # -- domains -------------------------------------------------------------------------------
    def add_domain(self, tag: str, title: str, *, kind: str = "meta", description: str = "") -> None:
        if not _TAG.match(tag):
            raise StoreError(f"bad domain tag {tag!r}: lower case letters, digits, _; max 16 chars")
        with self.db:
            self.db.execute(
                "INSERT INTO domains(tag, kind, title, description, created_at) VALUES (?, ?, ?, ?, ?)",
                (tag, kind, title, description, _now()),
            )

    def domains(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM domains ORDER BY tag").fetchall()

    def _require_domain(self, tag: str) -> None:
        if not self.db.execute("SELECT 1 FROM domains WHERE tag = ?", (tag,)).fetchone():
            raise StoreError(f"unknown domain {tag!r} (domains are never invented silently)")

    def _alloc_anchor(self, tag: str, seq: int) -> str:
        n = self.db.execute("UPDATE domains SET next_n = next_n + 1 WHERE tag = ? RETURNING next_n - 1", (tag,)).fetchone()[0]
        anchor = f"{tag}.{n}"
        self.db.execute("INSERT INTO anchors(anchor, seq, tag, n, created_at) VALUES (?, ?, ?, ?, ?)", (anchor, seq, tag, n, _now()))
        return anchor

    # -- blocks --------------------------------------------------------------------------------
    def add_block(
        self,
        tag: str,
        text: str,
        *,
        kind: str = "para",
        author: str = "model",
        important: bool = False,
        exchange_id: int | None = None,
        step_id: str | None = None,
    ) -> Block:
        """Append one block to the chat. Headings get a seq but no anchor (ANC-1)."""
        self._require_domain(tag)
        if kind not in BLOCK_KINDS:
            raise StoreError(f"bad block kind {kind!r}")
        with self.db:
            seq = self.db.execute(
                "INSERT INTO blocks(tag, kind, text, important, author, exchange_id, step_id, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING seq",
                (tag, kind, text, int(important), author, exchange_id, step_id, _now()),
            ).fetchone()[0]
            anchor = "" if kind == "heading" else self._alloc_anchor(tag, seq)
        return Block(seq, anchor, tag, kind, text, important, author, step_id)

    def retag(self, seq: int, new_tag: str) -> str:
        """Move a block to another domain: a new alias; the old one keeps resolving (D-022)."""
        self._require_domain(new_tag)
        with self.db:
            if not self.db.execute("UPDATE blocks SET tag = ? WHERE seq = ? RETURNING seq", (new_tag, seq)).fetchone():
                raise StoreError(f"no block #{seq}")
            return self._alloc_anchor(new_tag, seq)

    def block(self, seq: int) -> Block:
        row = self.db.execute("SELECT * FROM blocks WHERE seq = ?", (seq,)).fetchone()
        if row is None:
            raise StoreError(f"no block #{seq}")
        return self._block(row)

    def _block(self, row: sqlite3.Row) -> Block:
        cur = self.db.execute("SELECT anchor FROM anchors WHERE seq = ? ORDER BY rowid DESC LIMIT 1", (row["seq"],)).fetchone()
        return Block(row["seq"], cur["anchor"] if cur else "", row["tag"], row["kind"], row["text"], bool(row["important"]), row["author"], row["step_id"])

    def resolve(self, ref: str) -> list[Block]:
        """'auth.47', '[AUTH.47]', or a range 'auth.40-47' → blocks in chat order. Case is ignored."""
        m = _ANCHOR.match(ref.strip())
        if not m:
            raise StoreError(f"not an anchor: {ref!r}")
        tag, lo, hi = m.group(1).lower(), int(m.group(2)), int(m.group(3) or m.group(2))
        rows = self.db.execute(
            "SELECT b.* FROM anchors a JOIN blocks b ON b.seq = a.seq WHERE a.tag = ? AND a.n BETWEEN ? AND ? ORDER BY b.seq",
            (tag, lo, hi),
        ).fetchall()
        if not rows:
            raise StoreError(f"anchor {ref!r} does not exist")
        return [self._block(r) for r in rows]

    def chat(self, after_seq: int = 0, limit: int = 200) -> list[Block]:
        """The chat in order: what the UI renders (§6.1)."""
        rows = self.db.execute("SELECT * FROM blocks WHERE seq > ? ORDER BY seq LIMIT ?", (after_seq, limit)).fetchall()
        return [self._block(r) for r in rows]
