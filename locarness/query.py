"""The query layer: read-only views over the store (PLAN.md §8, DOC-4).

The same functions serve four users: query-back tools for the model, the context feeder, `lcdoc`,
and the UI. Every result carries anchors or record ids, so whatever is shown can be cited and
expanded (FEED-2). Results are capped and paged (QB-1).
"""
from __future__ import annotations

from dataclasses import dataclass

from .store import Block, Record, Store, StoreError

PAGE = 20


@dataclass(frozen=True)
class DomainPage:
    tag: str
    title: str
    description: str
    decisions: list[Record]  # active D records
    steers: list[Record]  # active S records
    open_items: list[Record]  # plan items not done or dropped
    open_questions: list[Record]  # open Q records and unconfirmed A records
    important: list[Block]  # important blocks, newest first
    block_count: int
    review: list[tuple[Record, str]]  # decisions whose code changed since (ANC-10)


def recall(store: Store, ref: str) -> list[Block]:
    """`recall(anchor or range)`: the blocks, word for word."""
    return store.resolve(ref)


def domain_page(store: Store, tag: str, *, important_limit: int = 10) -> DomainPage:
    """`domain(tag)`: overview, active decisions and steers, open items and questions, important blocks."""
    row = store.db.execute("SELECT * FROM domains WHERE tag = ?", (tag,)).fetchone()
    if row is None:
        raise StoreError(f"unknown domain {tag!r}")
    imp = store.db.execute(
        "SELECT seq FROM blocks WHERE tag = ? AND important = 1 ORDER BY seq DESC LIMIT ?", (tag, important_limit)
    ).fetchall()
    count = store.db.execute("SELECT COUNT(*) FROM blocks WHERE tag = ? AND kind != 'heading'", (tag,)).fetchone()[0]
    items = [r for r in store.records(kind="P", domain=tag) if r.status not in ("done", "dropped")]
    questions = store.records(kind="Q", domain=tag, status="open") + store.records(kind="A", domain=tag, status="active")
    return DomainPage(
        tag=tag,
        title=row["title"],
        description=row["description"],
        decisions=store.records(kind="D", domain=tag, status="active"),
        steers=store.records(kind="S", domain=tag, status="active"),
        open_items=items,
        open_questions=questions,
        important=[store.block(r["seq"]) for r in imp],
        block_count=count,
        review=store.flagged(domain=tag),
    )


def history(store: Store, tag: str, *, after_seq: int = 0, limit: int = PAGE) -> tuple[list[Block], int | None]:
    """`history(domain, since?)`: the domain's blocks in order, one page; returns (blocks, next cursor)."""
    rows = store.db.execute(
        "SELECT seq FROM blocks WHERE tag = ? AND seq > ? AND kind != 'heading' ORDER BY seq LIMIT ?",
        (tag, after_seq, limit + 1),
    ).fetchall()
    blocks = [store.block(r["seq"]) for r in rows[:limit]]
    cursor = blocks[-1].seq if len(rows) > limit else None
    return blocks, cursor


def decisions(store: Store, *, domain: str | None = None, status: str | None = "active") -> list[tuple[Record, list[str]]]:
    """`decisions(domain?, status?)`: D records, each with the anchors it was worked out in."""
    out = []
    for rec in store.records(kind="D", domain=domain, status=status):
        anchors = [store.block(int(t[1:])).anchor for f, t, typ in rec.links if typ == "worked_out_in" and f == rec.id]
        out.append((rec, anchors))
    return out


def map_view(store: Store, *, recent_decisions: int = 8) -> dict:
    """The map in every prompt (PRIN-10, feeder [b]): what exists, so the model knows what to ask for."""
    doms = [(r["tag"], r["title"]) for r in store.domains()]
    open_q = store.records(kind="Q", status="open")
    assumptions = store.records(kind="A", status="active")
    items = [r for r in store.records(kind="P") if r.status in ("proposed", "approved", "active", "blocked")]
    recent = store.records(kind="D", status="active")[-recent_decisions:]
    review = store.flagged()
    return {"domains": doms, "open_questions": open_q, "assumptions": assumptions, "open_items": items, "recent_decisions": recent, "review": review}
