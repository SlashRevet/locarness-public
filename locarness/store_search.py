"""The store's keyword search over blocks and records (LOOKUP-1, D-040; split out of store.py, D-047 a).

Its own part because it spans both record types: the FTS indexes `blocks_fts` and `records_fts`.
Semantic search joins in P3/P4 (embeddings); this is the keyword half of `search` (§8).
"""
from __future__ import annotations

import re
import sqlite3


class SearchStore:
    """Mixin of `Store`: keyword search and what it searched. Needs `self.db` and `self.block`."""

    db: sqlite3.Connection

    def index_status(self) -> dict:
        """How much of the store the keyword index covers (LOOKUP-1). FTS keeps its own document count."""
        q = lambda sql: self.db.execute(sql).fetchone()[0]  # noqa: E731
        st = {
            "blocks": q("SELECT COUNT(*) FROM blocks"),
            "blocks_indexed": q("SELECT COUNT(*) FROM blocks_fts_docsize"),
            "records": q("SELECT COUNT(*) FROM records"),
            "records_indexed": q("SELECT COUNT(*) FROM records_fts"),
        }
        st["complete"] = st["blocks"] == st["blocks_indexed"] and st["records"] == st["records_indexed"]
        return st

    def search_report(self, text: str, *, domain: str | None = None, limit: int = 10) -> dict:
        """Search plus what was searched (LOOKUP-1, D-040): "nothing found" never looks like "nothing exists"."""
        hits = self.search(text, domain=domain, limit=limit)
        st = self.index_status()
        if domain:
            nb = self.db.execute("SELECT COUNT(*) FROM blocks WHERE tag = ?", (domain,)).fetchone()[0]
            nr = self.db.execute("SELECT COUNT(*) FROM record_domains WHERE tag = ?", (domain,)).fetchone()[0]
            where = f" in domain {domain!r}"
        else:
            nb, nr, where = st["blocks"], st["records"], ""
        note = f"{len(hits)} hits for {text!r} in {nb} blocks and {nr} records{where}"
        if not st["complete"]:
            note += (
                f". WARNING: the search index is incomplete ({st['blocks_indexed']}/{st['blocks']} blocks, "
                f"{st['records_indexed']}/{st['records']} records indexed): results may be missing"
            )
        return {"hits": hits, "searched": note, "index_complete": st["complete"]}

    def search(self, text: str, *, domain: str | None = None, limit: int = 10) -> list[tuple[str, str]]:
        """Keyword search over blocks and records → [(anchor or record id, text)], best first.

        Semantic search joins in P3/P4 (embeddings); this is the keyword half of `search` (§8).
        """
        query = " ".join(f'"{w}"' for w in re.findall(r"\w+", text))
        if not query:
            return []
        hits: list[tuple[float, str, str]] = []
        sql = "SELECT b.seq, bm25(blocks_fts) AS score FROM blocks_fts JOIN blocks b ON b.seq = blocks_fts.rowid WHERE blocks_fts MATCH ?"
        args: list = [query]
        if domain:
            sql += " AND b.tag = ?"
            args.append(domain)
        for r in self.db.execute(sql + " ORDER BY score LIMIT ?", (*args, limit)):
            b = self.block(r["seq"])
            hits.append((r["score"], b.label, b.text))
        sql = "SELECT f.id, f.title, bm25(records_fts) AS score FROM records_fts f WHERE records_fts MATCH ?"
        args = [query]
        if domain:
            sql += " AND f.id IN (SELECT record_id FROM record_domains WHERE tag = ?)"
            args.append(domain)
        for r in self.db.execute(sql + " ORDER BY score LIMIT ?", (*args, limit)):
            hits.append((r["score"], r["id"], r["title"]))
        hits.sort(key=lambda h: h[0])  # bm25: lower is better
        return [(ref, text) for _, ref, text in hits[:limit]]
