"""The store's run side: exchanges, runs, steps (T-####) with their provenance, results and metrics
(split out of store.py by record type, D-047 a).

Provenance is recorded by code (D-023): what each step was fed or fetched (ANC-9).
"""
from __future__ import annotations

import sqlite3

from .store_types import StoreError, _now


class RunStore:
    """Mixin of `Store`: exchanges, runs, steps. Needs `self.db`, `self._next_id`, `self._require_record`,
    `self._set_status` and `self.block` (the other parts of `Store`): a run moves its item's status."""

    db: sqlite3.Connection

    # -- exchanges -----------------------------------------------------------------------------
    def start_exchange(self) -> int:
        with self.db:
            return self.db.execute("INSERT INTO exchanges(started) VALUES (?) RETURNING id", (_now(),)).fetchone()[0]

    def end_exchange(self, exchange_id: int, reason: str) -> None:
        with self.db:
            self.db.execute("UPDATE exchanges SET ended = ?, end_reason = ? WHERE id = ?", (_now(), reason, exchange_id))

    # -- runs ----------------------------------------------------------------------------------
    def start_run(self, item_id: str, exchange_id: int | None = None) -> int:
        if self._require_record(item_id)["status"] not in ("approved", "active", "blocked"):
            raise StoreError(f"{item_id} must be approved before it can run (D-014)")
        with self.db:
            self._set_status(item_id, "active", None, "run started")
            return self.db.execute(
                "INSERT INTO runs(item_id, exchange_id, started) VALUES (?, ?, ?) RETURNING id", (item_id, exchange_id, _now())
            ).fetchone()[0]

    def end_run(self, run_id: int, reason: str, *, commit_sha: str | None = None, branch: str | None = None) -> None:
        item_id = self.db.execute("SELECT item_id FROM runs WHERE id = ?", (run_id,)).fetchone()[0]
        with self.db:
            self.db.execute(
                "UPDATE runs SET ended = ?, end_reason = ?, commit_sha = ?, branch = ? WHERE id = ?",
                (_now(), reason, commit_sha, branch, run_id),
            )
            self._set_status(item_id, "done" if reason == "accepted" else "blocked", None, f"run {run_id}: {reason}")

    def run(self, run_id: int) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise StoreError(f"no run {run_id}")
        return row

    def runs(self, limit: int = 200) -> list[sqlite3.Row]:
        """All runs, newest first, with their item's title and their step count (moved from `web/queries.py`, R-381)."""
        return self.db.execute(
            "SELECT r.*, rec.title AS item_title, COUNT(s.id) AS step_count FROM runs r "
            "LEFT JOIN records rec ON rec.id = r.item_id LEFT JOIN steps s ON s.run_id = r.id "
            "GROUP BY r.id ORDER BY r.id DESC LIMIT ?",
            (limit,),
        ).fetchall()

    def run_summary_block(self, run_id: int):
        """The run's summary block in the chat (FEED-6): the last tool block whose text starts with
        'Run <id> ' (the headline `run_finish._summary_text` writes), or None while the run has not ended
        (moved from `web/queries.py`, R-381)."""
        row = self.db.execute(
            "SELECT seq FROM blocks WHERE author = 'tool' AND text LIKE ? ORDER BY seq DESC LIMIT 1",
            (f"Run {run_id} %",),
        ).fetchone()
        return self.block(row["seq"]) if row else None

    def runs_of(self, item_id: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM runs WHERE item_id = ? ORDER BY id", (item_id,)).fetchall()

    def unfinished_runs(self) -> list[sqlite3.Row]:
        """Runs that never ended: the harness stopped mid-run (D-024 resume)."""
        return self.db.execute("SELECT * FROM runs WHERE ended IS NULL ORDER BY id").fetchall()

    # -- steps ---------------------------------------------------------------------------------
    def add_step(
        self,
        *,
        mode: str,
        prompt: str,
        output: str,
        exchange_id: int | None = None,
        run_id: int | None = None,
        reasoning: str = "",
        action: str = "",
        valid: bool = True,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        seconds: float = 0.0,
        fed: list[str] | None = None,
        queried: list[str] | None = None,
        call: str = "",
    ) -> str:
        """Record one step (T-####) and its provenance: ids it was fed and ids it fetched (ANC-9)."""
        with self.db:
            sid = self._next_id("T")
            self.db.execute(
                "INSERT INTO steps(id, exchange_id, run_id, mode, prompt, output, call, reasoning, action, valid, "
                "prompt_tokens, completion_tokens, seconds, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (sid, exchange_id, run_id, mode, prompt, output, call, reasoning, action, int(valid), prompt_tokens,
                 completion_tokens, seconds, _now()),
            )
            rows = [(sid, t, "fed") for t in fed or []] + [(sid, t, "queried") for t in queried or []]
            self.db.executemany("INSERT OR IGNORE INTO provenance VALUES (?, ?, ?)", rows)
        return sid

    def set_step_result(self, step_id: str, result: str) -> None:
        with self.db:
            self.db.execute("UPDATE steps SET result = ? WHERE id = ?", (result, step_id))

    def add_metric(self, step_id: str | None, name: str, value: float) -> None:
        with self.db:
            self.db.execute("INSERT INTO metrics VALUES (?, ?, ?)", (step_id, name, value))

    def run_steps(self, run_id: int) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM steps WHERE run_id = ? ORDER BY rowid", (run_id,)).fetchall()

    def provenance(self, step_id: str) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {"fed": [], "queried": [], "cited": []}
        for r in self.db.execute("SELECT target_id, how FROM provenance WHERE step_id = ? ORDER BY rowid", (step_id,)):
            out[r["how"]].append(r["target_id"])
        return out
