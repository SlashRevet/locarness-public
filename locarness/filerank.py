"""FEED-1's first form (D-116): when the file view cannot show every file, which files are whole is decided by their
relevance to the item, never by path order.

The rank of a file, lowest first (the view spends its count from rank 0 down):
    0 pinned   the run read or edited it (D-101's pins; D-096's rule in its first form: whole up to the cap)
    1 named    the request names it: a backticked path (matched by its tail under the shown roots) or a backticked name
               defined in exactly one file (the mini-map's definitions where the contract reader reads, D-088; else a
               plain declaration search over the roots' source files)
    2 goals    the goals files the prove hook shows (D-108)
    3 near     a file in the folder of a named or pinned file
    4 source   the rest of the language's source files, smaller first
    5 other    non-source files (assets, logs, docs): last, and never whole while anything above them is cut
The ranking is applied only when the view must cut (a file count is set): a prompt under budget keeps today's path
order byte for byte (the no-hook snapshot, D-061). The model sees nothing of the ranking (PRIN-13).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .minimap import definitions, request_names
from .workspace import files_under, read_text

_BACKTICK = re.compile(r"`([^`]+)`")
_DECL = r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:fn|struct|enum|trait|type|const|static|impl(?:<[^>]*>)?|def|class)\s+{name}\b"


@dataclass(frozen=True)
class Ranking:
    """The item's fixed part of the ranking: the named files and the goals files; the pins come from the view per call."""
    named: tuple[str, ...]
    goals: tuple[str, ...]
    suffixes: tuple[str, ...]

    def order(self, paths: list[str], pinned: list[str], sizes: dict[str, int]) -> list[str]:
        """`paths` reordered by rank, stable within a rank (so path order still breaks ties)."""
        near = {str(Path(p).parent) for p in (*self.named, *pinned)}
        pinned_set, named_set, goals_set = set(pinned), set(self.named), set(self.goals)

        def rank(rel: str) -> tuple[int, int]:
            if rel in pinned_set:
                return 0, 0
            if rel in named_set:
                return 1, 0
            if rel in goals_set:
                return 2, 0
            if not rel.endswith(self.suffixes):
                return 5, sizes.get(rel, 0)
            if str(Path(rel).parent) in near:
                return 3, sizes.get(rel, 0)
            return 4, sizes.get(rel, 0)  # FEED-1-rank: the rest by size, smaller first

        return sorted(paths, key=rank)

    def is_other(self, rel: str) -> bool:
        return not rel.endswith(self.suffixes)


def named_files(ws: Path, request: str, roots: list[str], suffixes: tuple[str, ...], contracts_live: bool) -> list[str]:
    """The files the request names, workspace-relative, in order of first mention: a backticked path by its tail, a
    backticked name by the one file declaring it."""
    all_paths = [p.relative_to(ws).as_posix() for p in files_under(ws, roots)]
    out: list[str] = []
    for span in _BACKTICK.findall(request):
        span = span.strip()
        if "/" in span or span.endswith(suffixes):
            hits = [p for p in all_paths if p == span or p.endswith("/" + span.lstrip("./"))]
            if len(hits) == 1 and hits[0] not in out:
                out.append(hits[0])
    defs = definitions(ws, roots) if contracts_live else {}
    for name in request_names(request):
        files = sorted(defs.get(name, set())) if contracts_live else _declaring(ws, all_paths, name, suffixes)
        if len(files) == 1 and files[0] not in out:
            out.append(files[0])  # FEED-1-named: a name declared in exactly one file names that file
    return out


def _declaring(ws: Path, paths: list[str], name: str, suffixes: tuple[str, ...]) -> list[str]:
    pat = re.compile(_DECL.format(name=re.escape(name)), re.M)
    hits = []
    for rel in paths:
        if rel.endswith(suffixes) and (text := read_text(ws / rel)) is not None and pat.search(text):
            hits.append(rel)
    return hits


def make_ranking(ws: Path, request: str, roots: list[str], goals: list[str], suffixes: tuple[str, ...], contracts_live: bool) -> Ranking:
    return Ranking(tuple(named_files(ws, request, roots, suffixes, contracts_live)), tuple(goals), suffixes)


__all__ = ["Ranking", "make_ranking", "named_files"]
