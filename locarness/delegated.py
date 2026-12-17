"""D-220 part 1 (R-580, R-906): goal 2's measure from git, for one accepted commit at one reference head. Read-only on the repository; no printing.

**Changed after acceptance** is what a review leaves of the change: per file the commit touched, the lines it added, and of those the lines that are still that commit's at the
reference (`git blame --porcelain` on the reference counts the lines whose origin is the commit); the difference is the lines gone or altered since, per file and in all. A file
that no longer exists at the reference counts every added line as changed; a file renamed since is followed to its new path (blame follows a rename); a binary file is named
and not counted. **Later** is beside it, with no weight: the lines later commits added to the same files that do not replace a line of the diff they sit in (per hunk of
`git diff` from the commit to the reference, the added lines beyond the removed ones, never below zero), so a commit that alters two lines and adds three leaves two changed
and three later. **Used as is** is changed equals zero.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


class GitReadError(RuntimeError):
    pass


def _git(repo: Path, *args: str, check: bool = True) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise GitReadError(f"git {' '.join(args[:3])}: {(p.stderr or p.stdout).strip()[:300]}")
    return p.stdout if p.returncode == 0 else ""


@dataclass(frozen=True)
class FileMeasure:
    path: str
    added: int  # lines the commit added to the file
    removed: int  # lines it removed
    kept: int = 0  # of the added ones, those still the commit's at the reference
    note: str = ""  # "" | "binary" | "gone" | "renamed to <path>" | "unreadable"
    counted: bool = True

    @property
    def changed(self) -> int:
        return max(0, self.added - self.kept) if self.counted else 0


@dataclass(frozen=True)
class Measure:
    commit: str
    reference: str
    files: tuple[FileMeasure, ...] = ()
    later: int = 0
    later_by_file: dict[str, int] = field(default_factory=dict)

    @property
    def added(self) -> int:
        return sum(f.added for f in self.files if f.counted)

    @property
    def removed(self) -> int:
        return sum(f.removed for f in self.files if f.counted)

    @property
    def kept(self) -> int:
        return sum(f.kept for f in self.files)

    @property
    def changed(self) -> int:
        return sum(f.changed for f in self.files)

    @property
    def used_as_is(self) -> bool:
        return self.changed == 0

    def to_dict(self) -> dict:
        return {"commit": self.commit, "reference": self.reference, "added": self.added, "removed": self.removed, "kept": self.kept, "changed": self.changed,
                "later": self.later, "used_as_is": self.used_as_is,
                "files": [{"path": f.path, "added": f.added, "removed": f.removed, "kept": f.kept, "changed": f.changed, "later": self.later_by_file.get(f.path, 0),
                           **({"note": f.note} if f.note else {})} for f in self.files]}


def numstat(repo: Path, commit: str) -> list[tuple[str, int | None, int | None]]:
    """(path, lines added, lines removed) of every file the commit touched; None counts for a binary file. A rename inside the commit is an add and a delete."""
    out = []
    for line in _git(repo, "show", "--numstat", "--format=", "--no-renames", commit).splitlines():
        a, _, rest = line.partition("\t")
        r, _, path = rest.partition("\t")
        if path:
            out.append((path, int(a) if a.isdigit() else None, int(r) if r.isdigit() else None))
    return out


def _blamed(repo: Path, reference: str, path: str) -> dict[str, int]:
    """Lines per originating commit of `path` at `reference` (full hashes)."""
    counts: dict[str, int] = {}
    current = ""
    for line in _git(repo, "blame", "--porcelain", reference, "--", path).splitlines():
        if line.startswith("\t"):
            counts[current] = counts.get(current, 0) + 1
        elif re.match(r"^[0-9a-f]{40} \d+ \d+", line):
            current = line[:40]
    return counts


def _renames(repo: Path, commit: str, reference: str) -> dict[str, str]:
    """old path -> new path of the renames between the commit and the reference."""
    out = {}
    for line in _git(repo, "diff", "--name-status", "-M", commit, reference).splitlines():
        parts = line.split("\t")
        if parts[0].startswith("R") and len(parts) == 3:
            out[parts[1]] = parts[2]
    return out


def _exists(repo: Path, reference: str, path: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{reference}:{path}"], capture_output=True).returncode == 0


def _file_measure(repo: Path, commit: str, reference: str, path: str, added: int | None, removed: int | None, renames: dict[str, str]) -> FileMeasure:
    if added is None or removed is None:
        return FileMeasure(path, 0, 0, 0, "binary", False)
    where, note = path, ""
    if not _exists(repo, reference, path):
        if path not in renames:
            return FileMeasure(path, added, removed, 0, "gone")
        where, note = renames[path], f"renamed to {renames[path]}"
    if added == 0:
        return FileMeasure(path, added, removed, 0, note)
    try:
        kept = _blamed(repo, reference, where).get(commit, 0)
    except GitReadError:
        return FileMeasure(path, added, removed, 0, "unreadable")
    return FileMeasure(path, added, removed, min(kept, added), note)


_HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")


def _later_lines(repo: Path, commit: str, reference: str, paths: dict[str, str]) -> dict[str, int]:
    """Per touched file (by its path in the commit), the lines the diff from the commit to the reference adds beyond the lines it removes, hunk by hunk."""
    by_new = {new: old for old, new in paths.items()}
    out: dict[str, int] = {}
    current = None
    for line in _git(repo, "diff", "-U0", "-M", commit, reference).splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.*) b/(.*)$", line)
            current = by_new.get(m.group(2)) if m else None
        elif current is not None and (h := _HUNK.match(line)):
            removed, added = int(h.group(1) or 1), int(h.group(2) if h.group(2) is not None else 1)
            out[current] = out.get(current, 0) + max(0, added - removed)
    return out


def measure(repo: Path, commit: str, reference: str) -> Measure:
    """The measure of `commit` at `reference` (both revisions of `repo`); raises GitReadError when git cannot read either."""
    repo = Path(repo)
    full, ref = _git(repo, "rev-parse", f"{commit}^{{commit}}").strip(), _git(repo, "rev-parse", f"{reference}^{{commit}}").strip()
    renames = _renames(repo, full, ref)
    files = tuple(_file_measure(repo, full, ref, p, a, r, renames) for p, a, r in numstat(repo, full))
    paths = {f.path: renames.get(f.path, f.path) for f in files if f.counted and f.note != "gone"}
    later = _later_lines(repo, full, ref, paths) if paths else {}
    return Measure(full, ref, files, sum(later.values()), later)


@dataclass(frozen=True)
class Change:
    """The accepted change itself: its files and the lines it added and removed."""
    commit: str
    files: tuple[str, ...]
    added: int
    removed: int
    binary: tuple[str, ...] = ()


def change_of(repo: Path, commit: str) -> Change:
    rows = numstat(Path(repo), commit)
    return Change(commit, tuple(p for p, a, r in rows), sum(a or 0 for _, a, _r in rows), sum(r or 0 for _, _a, r in rows), tuple(p for p, a, r in rows if a is None))


__all__ = ["Change", "FileMeasure", "GitReadError", "Measure", "change_of", "measure", "numstat"]
