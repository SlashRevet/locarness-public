"""ONBOARD-1 unit 6 (D-107, R-268): the first anchors and the records, so every later step cites what the run found.

The run's report goes into the store as blocks in the `onboard` domain (ANC-1 assigns their anchors; a code-written
block has author `tool`), and every finding becomes a record with an address the planner can cite: the shape, the
profile, the domain proposal and the vocabulary as `EV` records pointing at their files; the user's decisions as `D`
records, author `user`, status `active` (confirmed by being written, R-061); every other finding as a `D` record,
author `code`, status `open`, which is the store's candidate state (ANC-5 has no `candidate`; `open` binds nothing).
Each record links `touches` to the files it names, and the block it came from is `evidence_for` it.
"""
from __future__ import annotations

from pathlib import Path

from ..store import Block, Store
from .domains import DOMAINS_FILE, Proposal
from .inventory import Finding, Inventory
from .profile import Profile, profile_lines
from .reconcile import Index, Known, collapse_duplicates, known_findings, supersede
from .shape import Shape, shape_lines
from .vocab import VOCAB_FILE, Term

ONBOARD_TAG = "onboard"
LINKS_PER_RECORD = 20
BODY_CHARS = 2000


def ensure_domain(store: Store) -> None:
    if not any(row["tag"] == ONBOARD_TAG for row in store.domains()):
        store.add_domain(ONBOARD_TAG, "the initial run's findings (ONBOARD-1, D-107)", kind="meta",
                         description="what code found on first contact, for the owner to name and confirm")


def write_blocks(store: Store, sections: list[list[str]]) -> list[Block]:
    """One anchored block per report section, author `tool` (code wrote it, nobody said it)."""
    return [store.add_block(ONBOARD_TAG, "\n".join(lines), kind="list", author="tool") for lines in sections if lines]


def _record(store: Store, kind: str, title: str, body: str, *, author: str, status: str, files: tuple[str, ...] = (),
            block: Block | None = None) -> str:
    rid = store.add_record(kind, title[:200], body[:BODY_CHARS], domains=[ONBOARD_TAG], author=author, status=status)
    for f in files[:LINKS_PER_RECORD]:
        store.link(rid, f"file:{f}", "touches")
    if block is not None:
        store.link(f"#{block.seq}", rid, "evidence_for")
    return rid


def write_facts(store: Store, shape: Shape, profile: Profile, proposal: Proposal, terms: list[Term], blocks: list[Block]) -> list[str]:
    """The EV records for what the run derived (units 1–4), each pointing at its data."""
    b = {i: blocks[i] for i in range(len(blocks))}
    ids = [_record(store, "EV", "project shape", "\n".join(shape_lines(shape)), author="code", status="active",
                   files=shape.decision_files, block=b.get(0)),
           _record(store, "EV", f"project profile: {profile.name or profile.readme_title or 'unnamed'}", "\n".join(profile_lines(profile)),
                   author="code", status="active", files=profile.docs[:LINKS_PER_RECORD], block=b.get(1)),
           _record(store, "EV", f"domain proposal: {len(proposal.groups)} groups, {len(proposal.uncovered)} files uncovered",
                   f"proposed in {DOMAINS_FILE}; tags: {', '.join(proposal.tags) or 'none'}", author="code", status="active",
                   files=(str(DOMAINS_FILE),), block=b.get(2)),
           _record(store, "EV", f"vocabulary: {len(terms)} public symbols", f"addresses in {VOCAB_FILE}",
                   author="code", status="active", files=(str(VOCAB_FILE),), block=b.get(3))]
    return ids


def write_findings(store: Store, inv: Inventory, block: Block | None) -> dict[str, int]:
    """The inventory as records: the user's as active decisions, the rest as open candidates; counts per source of what was written.
    A finding the store already knows by its source and place is not written again, and an answer the owner gave is never reopened
    or changed (D-216 part 5, `reconcile`)."""
    counts: dict[str, int] = {}
    index = Index(collapse_duplicates(store, known_findings(store)))
    for f in inv.findings:
        known, covered, own = index.match(f)
        if known:
            if own is not None:
                _add_links(store, own, f.files)  # RERUN-links: a known record gains the files its finding now touches, nothing else
            continue
        rid = _record(store, "D", f.title, _body(f), author="user" if f.confirmed else "code",
                      status="active" if f.confirmed else "open", files=f.files, block=block)
        supersede(store, covered, rid)
        counts[f.source] = counts.get(f.source, 0) + 1
    return counts


def _add_links(store: Store, own: Known, files: tuple[str, ...]) -> None:
    """D-216 amendment (R-865): a record the store already holds, answered or not, gains `touches` links to files its finding names now
    (a test group's source files) and one record event that says so; its status and its text are never changed."""
    have = {r["to_id"] for r in store.db.execute("SELECT to_id FROM links WHERE from_id = ? AND type = 'touches'", (own.id,))}
    room = max(LINKS_PER_RECORD - len(have), 0)
    new = [f for f in files if f"file:{f}" not in have][:room]
    for f in new:
        store.link(own.id, f"file:{f}", "touches")
    if new:
        store.set_status(own.id, own.status, note=f"links added by the initial run (D-216 amendment): {', '.join(new)}")


def _body(f: Finding) -> str:
    head = f"source: {f.source} · {f.ref}" + (f" · their id {f.foreign_id}" if f.foreign_id else "")
    return f"{head}\n\n{f.body}" if f.body else head


__all__ = ["BODY_CHARS", "LINKS_PER_RECORD", "ONBOARD_TAG", "ensure_domain", "write_blocks", "write_facts", "write_findings"]
