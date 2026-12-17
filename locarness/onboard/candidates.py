"""D-216 parts 2 and 3: the review list of onboarding's candidates by group, and the one command's selection and change.

Library only (D-047 a): `lc candidates` (`cli_candidates.py`) parses, calls these and prints. A candidate is a `D` record the initial
run wrote with author `code` and a body head `source: <test|comment|git> · <place>` (R-062); nothing here reads anything else. The list
is by source, then folder, then file, each candidate with its id and text, bounded per source with the count of what is not shown. A
change is a selection (a source, a path or folder, ids; at least one, so a bare command cannot answer everything) and a target status;
`plan` says what would change and `apply` writes it, each change one record event with a note, as `lc status` writes one (so it can be
listed in the record's history and taken back with `reopen` or `lc status D-### open`).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from ..store import Store
from .reconcile import parse_head, place_file

SOURCES = ("test", "comment", "git")
PER_SOURCE = 40  # candidates the list shows per source; the rest is counted
TARGETS = {"confirm": ("open", "active"), "reject": ("open", "rejected"), "reopen": ("active", "open")}  # verb -> (from, to)
REOPENABLE = ("active", "rejected")


@dataclass(frozen=True)
class Candidate:
    id: str
    source: str
    ref: str
    file: str
    status: str
    title: str


def candidates(store: Store, status: str | None = None) -> list[Candidate]:
    """The initial run's candidates (author `code`, source test, comment or git), in id order, of one status or of every status."""
    out = []
    for r in store.records(kind="D", status=status):
        head = parse_head(r.body)
        if r.author == "code" and head and head[0] in SOURCES and r.status != "superseded":
            out.append(Candidate(r.id, head[0], head[1], place_file(head[0], head[1]), r.status, r.title))
    return out


def review_text(found: list[Candidate], per_source: int = PER_SOURCE) -> list[str]:
    """The review list: per source its count, the command that answers it whole, then folder by folder, file by file, each candidate with its
    id and text; at most `per_source` candidates a source, then how many are not shown."""
    if not found:
        return ["no candidates in this state"]
    lines = []
    for source in SOURCES:
        mine = [c for c in found if c.source == source]
        if not mine:
            continue
        status = ", ".join(sorted({c.status for c in mine}))
        lines += [f"{source}: {len(mine)} candidates ({status})", f"  answer them all: lc candidates confirm|reject --source {source} [--write]"]
        folder = None
        for c in sorted(mine, key=lambda c: (str(PurePosixPath(c.file).parent), c.file, c.id))[:per_source]:
            here = str(PurePosixPath(c.file).parent)
            if here != folder:
                folder = here
                lines.append(f"  {here}/")
            lines.append(f"    {c.id}  {c.ref if c.source != 'git' else c.file}: {c.title}")
        if len(mine) > per_source:
            lines.append(f"  … {len(mine) - per_source} more not shown (narrow with --path, or --limit)")
    return lines


def select(found: list[Candidate], *, source: str | None = None, path: str | None = None, ids: tuple[str, ...] = ()) -> list[Candidate]:
    """The candidates that match every selector given: a source, a path (a file, or a folder and what is under it), a list of ids. No
    selector at all is refused: a bare command must not answer every candidate."""
    if not (source or path or ids):
        raise ValueError("name what to answer: --source test|comment|git, --path FILE-OR-FOLDER, or --id D-###")
    if source and source not in SOURCES:
        raise ValueError(f"unknown source {source!r}: {', '.join(SOURCES)}")
    folder = path.rstrip("/") + "/" if path else None
    return [c for c in found if (not source or c.source == source) and (not ids or c.id in ids)
            and (not path or c.file == path.rstrip("/") or c.file.startswith(folder))]


def plan(verb: str, chosen: list[Candidate]) -> list[Candidate]:
    """The candidates the verb would change: confirm and reject take those still `open`, reopen those answered."""
    wanted = TARGETS[verb][0]
    return [c for c in chosen if c.status == wanted or (verb == "reopen" and c.status in REOPENABLE)]


def apply(store: Store, verb: str, changing: list[Candidate], note: str) -> int:
    """Write the change: one status event with its note for every candidate (the way `lc status` writes one); how many."""
    to = TARGETS[verb][1]
    for c in changing:
        store.set_status(c.id, to, note=note)
    return len(changing)


__all__ = ["PER_SOURCE", "SOURCES", "TARGETS", "Candidate", "apply", "candidates", "plan", "review_text", "select"]
