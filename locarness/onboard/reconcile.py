"""D-216 part 5: a second initial run keeps the owner's answers.

A finding is matched with the store's records by its source and its place, the two things the record's body head holds
(`source: test · app/src/x.rs`, R-062). Matching never opens, changes or deletes an answered record (`active` or `rejected`):
- the same source and place, or a comment of the same text in the same file (it moved): nothing is written;
- a finding that covers records of an earlier, finer grouping (a test file for its `file::test` candidates, a comment block for the
  lines it joins): when those records are all answered alike, nothing is written (the answers stand as they are); otherwise the
  finding arrives `open`, and the covered records still `open` are superseded by it (a note names it); answered ones stay;
- nothing matches: the finding arrives `open` (or confirmed, for the user's own entries).
A store written by today's initial run, one candidate per test and per comment line, is migrated by these rules on its next run.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..store import Store
from .inventory import Finding

HEAD = re.compile(r"^source: (\w+) · ([^\n]*?)(?: · their id \S+)?$")
ANSWERED = ("active", "rejected")
_LINES = re.compile(r"^(.*):(\d+)(?:-(\d+))?$")


@dataclass(frozen=True)
class Known:
    id: str
    source: str
    ref: str
    status: str
    text: str  # the record's body after its head: what a comment said, the tests a group lists


def parse_head(body: str) -> tuple[str, str] | None:
    """(source, ref) from a record body written by the initial run, else None (the project's own records have no such head)."""
    m = HEAD.match(body.split("\n", 1)[0])
    return (m.group(1), m.group(2)) if m else None


def known_findings(store: Store) -> list[Known]:
    out = []
    for r in store.records(kind="D"):
        head = parse_head(r.body)
        if head and r.status != "superseded":
            out.append(Known(r.id, head[0], head[1], r.status, r.body.split("\n\n", 1)[1] if "\n\n" in r.body else ""))
    return out


def open_by_source(store: Store) -> dict[str, int]:
    """The candidates still waiting for an answer, per source (the user's and the codified entries are never candidates)."""
    out: dict[str, int] = {}
    for k in known_findings(store):
        if k.status == "open":
            out[k.source] = out.get(k.source, 0) + 1
    return out


def place_file(source: str, ref: str) -> str:
    """The file a place is in: `file::test` and `file` for tests, `file:3-4` for comments, a sha for git, the ref itself otherwise."""
    if source == "test":
        return ref.split("::", 1)[0]
    m = _LINES.match(ref) if source == "comment" else None
    return m.group(1) if m else ref


def covers(source: str, new_ref: str, old_ref: str) -> bool:
    """Whether the new place contains the old one: a test file its tests, a comment block the lines inside it (a one-line old place
    inside a block, or the same block)."""
    if source == "test":
        return old_ref.startswith(new_ref + "::")
    if source == "comment":
        new, old = _LINES.match(new_ref), _LINES.match(old_ref)
        if new and old and new.group(1) == old.group(1):
            a, b = int(new.group(2)), int(new.group(3) or new.group(2))
            return a <= int(old.group(2)) <= b
    return False


class Index:
    """The known findings by (source, file) and by (source, place), built once per run (GameCodebase has 9,912)."""

    def __init__(self, known: list[Known]):
        self.by_place = {(k.source, k.ref): k for k in known}
        self.by_file: dict[tuple[str, str], list[Known]] = {}
        for k in known:
            self.by_file.setdefault((k.source, place_file(k.source, k.ref)), []).append(k)

    def match(self, f: Finding) -> tuple[bool, list[Known], Known | None]:
        """(already known, the earlier records this finding covers, the record it is). Known means: no record is to be written for it; when
        it is a record of its own (the same place, or the same comment moved) that record is the third part."""
        if (own := self.by_place.get((f.source, f.ref))) is not None:
            return True, [], own
        here = self.by_file.get((f.source, place_file(f.source, f.ref)), [])
        if f.source == "comment" and (moved := next((k for k in here if k.text == f.body), None)):
            return True, [], moved  # the same comment, moved
        covered = [k for k in here if covers(f.source, f.ref, k.ref)]
        answered = {k.status for k in covered if k.status in ANSWERED}
        return bool(covered) and all(k.status in ANSWERED for k in covered) and len(answered) == 1, covered, None


def collapse_duplicates(store: Store, known: list[Known]) -> list[Known]:
    """A store written by today's initial run holds every finding once more for each later run (the run never looked): of the records
    with one source and place, the first answered one is kept, else the first, and the others still `open` are superseded with a note
    naming it. An answered duplicate is never touched. Returns the known findings without the superseded."""
    kept: dict[tuple[str, str], Known] = {}
    for k in sorted(known, key=lambda k: (k.status not in ANSWERED, k.id)):
        kept.setdefault((k.source, k.ref), k)
    gone = {k.id for k in known if k.status == "open" and kept[(k.source, k.ref)] is not k}
    for k in known:
        if k.id in gone:
            store.set_status(k.id, "superseded", note=f"duplicate of {kept[(k.source, k.ref)].id} (D-216)")
    return [k for k in known if k.id not in gone]


def supersede(store: Store, covered: list[Known], by: str) -> None:
    """The earlier candidates this one replaces, those still `open` (an answered one is never touched)."""
    for k in covered:
        if k.status == "open":
            store.set_status(k.id, "superseded", note=f"grouped into {by} (D-216)")


__all__ = ["ANSWERED", "Index", "Known", "collapse_duplicates", "covers", "known_findings", "open_by_source", "parse_head", "place_file", "supersede"]
