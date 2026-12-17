"""ONBOARD-1 unit 5 (D-107): the decision inventory, recovered from deterministic sources, each entry with its source.

Decisions are hard to trace back in an existing project, so gaps are expected and the source stays on every entry
(R-062): `user` (a hand-written decision file, `src_user`), `test` (what a test pins was once wanted, `src_tests`),
`git` (a commit whose message gives a reason, `src_git`), `comment` (a source comment that gives a reason,
`src_comments`). Only the user's entries are confirmed by being written (R-061); every other finding is a candidate
that binds nothing until the owner confirms it. A later slice's own choice is an `A-###` assumption, never a `D`.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from .shape import Shape
from .src_comments import comment_findings
from .src_git import git_findings
from .src_tests import test_findings
from .src_codified import SHIMS, read_shims
from .src_user import user_findings

SOURCES = ("user", "codified", "test", "git", "comment")


@dataclass(frozen=True)
class Finding:
    source: str  # one of SOURCES
    title: str
    body: str
    ref: str  # where it was found: the entry's id, `file:line`, a commit sha
    files: tuple[str, ...] = ()  # the files it touches (`touches` links, unit 6)
    confirmed: bool = False  # ONBOARD-1 unit 5: a candidate binds nothing until the owner confirms it
    foreign_id: str | None = None  # the id the user's file gave it
    units: int = 1  # D-216: how many tests or comment lines this candidate groups (one candidate per unit of meaning)


@dataclass(frozen=True)
class Inventory:
    findings: list[Finding]
    user_file: str | None
    unparsed_user: int  # entry-like lines of the user's file the head pattern did not read
    git_total: int  # commits with a reason word, before the cap
    comment_total: int  # comment blocks with a reason word, before the cap (D-216: a block, not a line)
    counts: dict[str, int] = field(default_factory=dict)
    head_used: str = ""  # D-128: which head read the user's file ("configured", or the known shape chosen)
    units: dict[str, int] = field(default_factory=dict)  # D-216: tests and comment lines behind the grouped candidates, per source


def inventory(root: Path, shape: Shape, decisions_file: str, head: str, codified: str = "confirmed") -> Inventory:
    user, unparsed, path, head_used = user_findings(root, shape, decisions_file, head)
    user, shims = merge_codified(user, read_shims(root, set(shape.files)), path, codified == "confirmed")
    tests = test_findings(root, shape)
    git, git_total = git_findings(root)
    comments, comment_total = comment_findings(root, shape)
    found = user + shims + tests + git + comments
    assert all(f.confirmed == (f.source == "user" or (f.source == "codified" and codified == "confirmed")) for f in found), (
        "only the user's entries, and codified shims when so configured, are confirmed (R-061, R-594)")
    counts = {s: sum(f.source == s for f in found) for s in SOURCES}
    return Inventory(found, path, unparsed, git_total, comment_total, counts, head_used, {s: sum(f.units for f in found if f.source == s) for s in ("test", "comment")})


def merge_codified(user: list[Finding], shims: list, log: str | None, confirmed: bool) -> tuple[list[Finding], list[Finding]]:
    """D-128: a shim whose id the user's log also has adds its files to that entry (one record per id, the log's text and the
    shim's files); every other shim is its own finding, citing the shim (R-598: the project's own files are only read)."""
    by_id = {f.foreign_id: f for f in user if f.foreign_id}
    merged, rest = dict(by_id), []
    for s in shims:
        if s.id in merged:  # CODIFIED-merge: one record per decision id
            f = merged[s.id]
            merged[s.id] = replace(f, files=tuple(dict.fromkeys(f.files + s.files)))
        else:
            rest.append(Finding("codified", s.head or s.id, "", f"{SHIMS.as_posix()}/d_{s.id[2:].lower()}.py", s.files, confirmed=confirmed, foreign_id=s.id))
    return [merged.get(f.foreign_id, f) if f.foreign_id else f for f in user], rest


def inventory_lines(inv: Inventory) -> list[str]:
    c = inv.counts
    head = f", head: {inv.head_used}" if inv.head_used and inv.head_used != "locarness" else ""
    return [f"decisions from the user's file: {c.get('user', 0)}" + (f" ({inv.user_file}; {inv.unparsed_user} entry-like lines not read{head})" if inv.user_file else " (no decision file)"),
            *([f"decisions from codified shims ({SHIMS.as_posix()}/) not in the user's file: {c['codified']}"] if c.get("codified") else []),
            f"candidates: {c.get('test', 0)} test files pinning {inv.units.get('test', 0)} tests, {c.get('git', 0)} of {inv.git_total} commits with a reason, "
            f"{c.get('comment', 0)} of {inv.comment_total} comment blocks with a reason"]


__all__ = ["SOURCES", "Finding", "Inventory", "inventory", "inventory_lines", "merge_codified"]
