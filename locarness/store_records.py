"""The store's records: D S C Q A EV F P with domains, typed links, an append-only status history, plan items
(P records with their `plan_items` row) and review flags (split out of store.py by record type, D-047 a).

Nothing is deleted. Text is never edited in place (PRIN-4); a changed decision is a new record that supersedes the
old one. Status changes are logged in `record_events`.
"""
from __future__ import annotations

import json
import sqlite3

from .store_types import LINK_TYPES, RECORD_KINDS, STATUSES, Record, StoreError, _now, block_ref


class RecordStore:
    """Mixin of `Store`: records, links, plan items, review flags. Needs `self.db`, `self._next_id`,
    `self._require_domain` and `self.block` (the other parts of `Store`)."""

    db: sqlite3.Connection

    # -- records -------------------------------------------------------------------------------
    def add_record(
        self,
        kind: str,
        title: str,
        body: str = "",
        *,
        domains: list[str],
        author: str = "model",
        status: str | None = None,
        supersedes: str | None = None,
        step_id: str | None = None,
        worked_out_in: list[int] | None = None,
    ) -> str:
        """Create a record; `worked_out_in` takes block seqs (provenance comes from code, D-023)."""
        for seq in worked_out_in or []:
            self._check_source(block_ref(seq))
        if kind not in RECORD_KINDS:
            raise StoreError(f"bad record kind {kind!r}")
        if not domains:
            raise StoreError("a record needs at least one domain")
        for tag in domains:
            self._require_domain(tag)
        status = status or ("proposed" if kind == "P" else "active")
        self._check_status(kind, status)
        with self.db:
            rid = self._next_id(kind)
            self.db.execute(
                "INSERT INTO records(id, kind, title, body, status, author, supersedes, created_step, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (rid, kind, title, body, status, author, supersedes, step_id, _now()),
            )
            self.db.execute("INSERT INTO record_events(record_id, status, step_id, at) VALUES (?, ?, ?, ?)", (rid, status, step_id, _now()))
            self.db.executemany("INSERT INTO record_domains VALUES (?, ?)", [(rid, t) for t in domains])
            for seq in worked_out_in or []:
                self._link(rid, block_ref(seq), "worked_out_in")
            if supersedes:
                self._require_record(supersedes)
                self._link(rid, supersedes, "supersedes")
                self._set_status(supersedes, "superseded", step_id, f"superseded by {rid}")
        return rid

    def supersede(self, old_id: str, title: str, body: str = "", **kw) -> str:
        """A changed record is a new record (PRIN-4); the old one becomes 'superseded'."""
        old = self.record(old_id)
        kw.setdefault("domains", list(old.domains))
        return self.add_record(old.kind, title, body, supersedes=old_id, **kw)

    def set_status(self, rid: str, status: str, *, step_id: str | None = None, note: str = "") -> None:
        with self.db:
            self._set_status(rid, status, step_id, note)

    def _set_status(self, rid: str, status: str, step_id: str | None, note: str) -> None:
        kind = self._require_record(rid)["kind"]
        if status != "superseded":
            self._check_status(kind, status)
        self.db.execute("UPDATE records SET status = ? WHERE id = ?", (status, rid))
        self.db.execute("INSERT INTO record_events(record_id, status, step_id, note, at) VALUES (?, ?, ?, ?, ?)", (rid, status, step_id, note, _now()))

    def _check_status(self, kind: str, status: str) -> None:
        allowed = STATUSES.get(kind, STATUSES["default"])
        if status not in allowed:
            raise StoreError(f"status {status!r} is not allowed for {kind} records: {sorted(allowed)}")

    def _require_record(self, rid: str) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM records WHERE id = ?", (rid,)).fetchone()
        if row is None:
            raise StoreError(f"record {rid!r} does not exist")
        return row

    def record(self, rid: str) -> Record:
        row = self._require_record(rid)
        doms = tuple(r[0] for r in self.db.execute("SELECT tag FROM record_domains WHERE record_id = ? ORDER BY tag", (rid,)))
        links = tuple(
            (r["from_id"], r["to_id"], r["type"])
            for r in self.db.execute("SELECT * FROM links WHERE from_id = ? OR to_id = ? ORDER BY type, from_id, to_id", (rid, rid))
        )
        return Record(row["id"], row["kind"], row["title"], row["body"], row["status"], row["author"], row["supersedes"], doms, links)

    def history(self, rid: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM record_events WHERE record_id = ? ORDER BY rowid", (rid,)).fetchall()

    def records(self, *, kind: str | None = None, domain: str | None = None, status: str | None = None) -> list[Record]:
        sql = "SELECT DISTINCT r.id FROM records r LEFT JOIN record_domains d ON d.record_id = r.id WHERE 1=1"
        args: list = []
        for col, val in (("r.kind", kind), ("d.tag", domain), ("r.status", status)):
            if val is not None:
                sql += f" AND {col} = ?"
                args.append(val)
        return [self.record(r[0]) for r in self.db.execute(sql + " ORDER BY r.rowid", args)]

    def evidence_of(self, item_id: str, title_prefix: str = "") -> list[Record]:
        """The EV records linked `evidence_for` the item whose title starts with `title_prefix`, oldest first (D-219's goal record, the engine, a closed review)."""
        rows = self.db.execute("SELECT r.id FROM links l JOIN records r ON r.id = l.from_id WHERE l.to_id = ? AND l.type = 'evidence_for' AND r.kind = 'EV' "
                               "AND substr(r.title, 1, ?) = ? ORDER BY r.rowid", (item_id, len(title_prefix), title_prefix)).fetchall()
        return [self.record(r[0]) for r in rows]

    # -- links ---------------------------------------------------------------------------------
    def link(self, from_id: str, to_id: str, type: str) -> None:
        if type == "worked_out_in":
            self._check_source(to_id)
        with self.db:
            self._link(from_id, to_id, type)

    def _check_source(self, target: str) -> None:
        """SIM-1 (D-037): provenance may point only to original chat blocks or EV records.

        Generated text (tool blocks such as run summaries, focus records, summaries) is a view of
        something else; citing it as a source would build a chain of retellings. Refusals are counted.
        """
        reason = None
        if target.startswith("#"):
            row = self.db.execute("SELECT author FROM blocks WHERE seq = ?", (int(target[1:]),)).fetchone()
            if row is not None and row["author"] == "tool":
                reason = f"{target} is a generated block (author tool), not an original"
        else:
            row = self.db.execute("SELECT kind FROM records WHERE id = ?", (target,)).fetchone()
            if row is not None and row["kind"] != "EV":
                reason = f"{target} is a {row['kind']} record; only original blocks and EV records can be sources"
            elif row is None and target.startswith(("sym:", "file:", "commit:")):
                reason = f"{target} is not a chat block or EV record"
        if reason:
            with self.db:
                self.db.execute("INSERT INTO metrics VALUES (NULL, 'sim1_refused', 1)")
            raise StoreError(f"SIM-1: {reason}")

    def _link(self, from_id: str, to_id: str, type: str) -> None:
        if type not in LINK_TYPES:
            raise StoreError(f"bad link type {type!r}")
        for target in (from_id, to_id):
            if target.startswith("#"):
                self.block(int(target[1:]))
            elif not target.startswith(("sym:", "file:", "commit:")):
                self._require_record(target)
        self.db.execute("INSERT OR IGNORE INTO links VALUES (?, ?, ?)", (from_id, to_id, type))

    # -- plan items ----------------------------------------------------------------------------
    def add_item(
        self,
        title: str,
        goal: str,
        *,
        primary: str,
        accept: str,
        touches: list[str] | None = None,
        budget: int = 30,
        depends_on: list[str] | None = None,
        parent: str | None = None,
        author: str = "model",
        worked_out_in: list[int] | None = None,
        frame: str = "",
        hooks: list[str] | None = None,
        goals: str = "",
    ) -> str:
        """A plan item P-### (D-015): one primary domain, optional touches, an acceptance command,
        an optional frame line (PLAN-5), opt-in moment hooks by name (D-049; the service checks the names), and
        the item's own goals file (D-124; `locarness.budget.item_budget` checks it and sets the budget from it)."""
        touches = [t for t in (touches or []) if t != primary]
        rid = self.add_record("P", title, goal, domains=[primary, *touches], author=author, worked_out_in=worked_out_in)
        with self.db:
            self.db.execute(
                "INSERT INTO plan_items(record_id, primary_tag, accept_cmd, budget_steps, parent_id, frame, hooks, goals) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (rid, primary, accept, budget, parent, frame.strip(), json.dumps(hooks or []), goals),
            )
            self.db.executemany("INSERT INTO item_touches VALUES (?, ?)", [(rid, t) for t in touches])
            for dep in depends_on or []:
                self._link(rid, dep, "depends_on")
        return rid

    def item(self, rid: str) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM plan_items WHERE record_id = ?", (rid,)).fetchone()
        if row is None:
            raise StoreError(f"{rid!r} is not a plan item")
        return row

    # -- stale decisions (ANC-10) ----------------------------------------------------------------
    def flag_review(self, rid: str, note: str) -> None:
        """Mark a record for review without changing it; the flag lives in its history."""
        with self.db:
            status = self._require_record(rid)["status"]
            self.db.execute("INSERT INTO record_events(record_id, status, note, at) VALUES (?, ?, ?, ?)", (rid, status, f"review: {note}", _now()))

    def clear_review(self, rid: str, note: str = "") -> None:
        with self.db:
            status = self._require_record(rid)["status"]
            self.db.execute("INSERT INTO record_events(record_id, status, note, at) VALUES (?, ?, ?, ?)", (rid, status, f"reviewed: {note}".rstrip(": "), _now()))

    def needs_review(self, rid: str) -> str | None:
        """The open review note, or None if the last review flag was cleared (or there was none)."""
        rows = self.db.execute(
            "SELECT note FROM record_events WHERE record_id = ? AND (note LIKE 'review: %' OR note LIKE 'reviewed%') ORDER BY rowid DESC LIMIT 1",
            (rid,),
        ).fetchone()
        return rows["note"][len("review: "):] if rows and rows["note"].startswith("review: ") else None

    def flagged(self, *, domain: str | None = None) -> list[tuple[Record, str]]:
        return [(r, n) for r in self.records(kind="D", domain=domain, status="active") if (n := self.needs_review(r.id))]

    # D-127, R-061: what the door can name before a read is a confirmed (`active`) decision that touches a file; one definition for the
    # lookup and for the count the session-start line gives (an open candidate binds nothing and is never named)
    _NAMEABLE = "FROM links l JOIN records r ON r.id = l.from_id WHERE l.type = 'touches' AND r.kind = 'D' AND r.status = 'active'"

    def decisions_touching(self, paths: list[str]) -> list[str]:
        """Active decisions linked to any of these files (`touches → file:<path>`)."""
        targets = [f"file:{p}" for p in paths]
        if not targets:
            return []
        q = ",".join("?" * len(targets))
        rows = self.db.execute(f"SELECT DISTINCT l.from_id {self._NAMEABLE} AND l.to_id IN ({q}) ORDER BY l.from_id", targets).fetchall()
        return [r[0] for r in rows]

    def nameable_decisions(self) -> int:
        """How many decisions `decisions_touching` can ever return: the confirmed ones that touch a file."""
        return self.db.execute(f"SELECT COUNT(DISTINCT l.from_id) {self._NAMEABLE}").fetchone()[0]

    def open_candidates(self) -> int:
        """Decisions still `open`: onboarding's candidates, nothing the door names until the owner confirms them."""
        return self.db.execute("SELECT COUNT(*) FROM records WHERE kind = 'D' AND status = 'open'").fetchone()[0]
