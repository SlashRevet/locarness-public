"""D-221: taking a result: an accepted run's branch merged into the project's checked-out branch, fast-forward where possible, else a merge commit, so the accepted commit stays in the history.

It refuses, changing nothing, when the merge would not be clean (`git merge-tree` computes it without touching anything) or when the result touches a file the working tree has changed. It
never forces and never resolves. **What "changed" means in a tree whose files differ from the repository by line endings (R-912: 135 files `i/lf w/crlf`):** a file is changed when it
differs from the head ignoring a carriage return at the end of a line (`git diff --ignore-cr-at-eol`); one that differs only so is not changed. Git itself would still refuse to merge over such
a file, so just before the merge those files are written with the head's line endings, and after it, when they were all Windows line endings before, the merged file is written with
Windows ones again; if the merge fails every such file is put back byte for byte. A file that differs by line endings alone and has MIXED ones is not guessed at: the take is refused for it, naming it.
With `core.autocrlf` set in the repository git does all of this itself (a Windows working file is not a change to it) and none of it runs.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from . import gitops
from .checkout_paths import branch_of, checkout_dir
from .checkouts import remove_checkout
from .onboard.vocab import refresh_vocabulary


class TakeRefused(RuntimeError):
    pass


def _run(project: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True)


def _ok(project: Path, *args: str) -> bool:
    return _run(project, *args).returncode == 0


def is_taken(project: Path, commit: str) -> bool:
    """Whether the accepted commit is in the history of the project's checked-out branch."""
    return _ok(project, "merge-base", "--is-ancestor", commit, "HEAD")


def _conflicts(project: Path, branch: str) -> list[str]:
    """The files a merge of the branch into the head would conflict in; empty when it is clean. Nothing is written (`merge-tree`)."""
    p = _run(project, "merge-tree", "--write-tree", "--name-only", "--no-messages", "HEAD", branch)
    if p.returncode == 0:
        return []
    return [line for line in p.stdout.splitlines()[1:] if line] or [p.stderr.strip()[:200] or "the merge is not clean"]


def _touched(project: Path, branch: str) -> list[str]:
    base = _run(project, "merge-base", "HEAD", branch).stdout.strip()
    return [f for f in _run(project, "diff", "--name-only", base, branch).stdout.splitlines() if f]


def _in_head(project: Path, f: str) -> bool:
    return _ok(project, "cat-file", "-e", f"HEAD:{f}")


def _changed(project: Path, f: str) -> bool:
    return _run(project, "diff", "--ignore-cr-at-eol", "--quiet", "HEAD", "--", f).returncode == 1


def _eol_only(project: Path, f: str) -> bool:
    """Differs from the head by line endings alone."""
    return _run(project, "diff", "--quiet", "HEAD", "--", f).returncode == 1 and not _changed(project, f)


def foreign_changes(project: Path, touched: list[str]) -> list[str]:
    """The files the result touches that the working tree has changed (line endings aside), or that stand in the way untracked."""
    out = []
    for f in touched:
        if _in_head(project, f):
            if _changed(project, f):
                out.append(f)
        elif (project / f).exists():
            out.append(f + " (untracked, in the way)")
    return out


def _all_crlf(data: bytes) -> bool:
    return b"\n" in data and data.count(b"\n") == data.count(b"\r\n")


def _all_lf(data: bytes) -> bool:
    return b"\r" not in data


def mixed_endings(files: dict[str, bytes]) -> list[str]:
    """The files that differ from the head by line endings alone and are neither all Windows nor all Unix: no style is guessed for them."""
    return sorted(f for f, data in files.items() if not (_all_crlf(data) or _all_lf(data)))


def take(project: Path, item_id: str, accepted: str, title: str) -> dict:
    """Merge the item's branch into the project's head. Raises TakeRefused (nothing changed) or returns what was done."""
    project, branch = Path(project), branch_of(item_id)
    if not _ok(project, "rev-parse", "--verify", "-q", f"refs/heads/{branch}"):
        raise TakeRefused(f"there is no branch {branch}: nothing to take" + (" (the result is already in the project's history)" if is_taken(project, accepted) else ""))
    if not _ok(project, "merge-base", "--is-ancestor", accepted, branch):
        raise TakeRefused(f"{branch} does not hold the accepted commit {accepted[:10]}")
    if is_taken(project, accepted):
        raise TakeRefused(f"the result of {item_id} is already in the project's history")
    if conflicts := _conflicts(project, branch):
        raise TakeRefused(f"the merge of {branch} would not be clean: {', '.join(conflicts[:8])}; nothing was changed")
    touched = _touched(project, branch)
    if changed := foreign_changes(project, touched):
        raise TakeRefused(f"the working tree has changes in files the result touches: {', '.join(changed[:8])}; commit or discard them, nothing was changed")
    eol = {f: (project / f).read_bytes() for f in touched if (project / f).is_file() and _in_head(project, f) and _eol_only(project, f)}
    if mixed := mixed_endings(eol):
        raise TakeRefused(f"{', '.join(mixed)} differs from the head by line endings only and has mixed ones (some lines Windows, some Unix); no style is guessed for it: commit it, or set core.autocrlf "
                          "in the repository so that git handles line endings itself; nothing was changed")
    for f, data in eol.items():
        (project / f).write_bytes(data.replace(b"\r\n", b"\n"))  # the head's line endings, so that git does not refuse to merge over them
    before = gitops.head(project)
    p = _run(project, "merge", "--no-edit", "-m", f"Take {item_id}: {title}", branch)
    if p.returncode != 0:
        _run(project, "merge", "--abort")
        for f, data in eol.items():
            (project / f).write_bytes(data)
        raise TakeRefused(f"git could not merge {branch}: {(p.stderr or p.stdout).strip()[:300]}; the tree is as it was")
    restored = []
    for f, data in eol.items():
        if _all_crlf(data) and (project / f).is_file():
            merged = (project / f).read_bytes()
            (project / f).write_bytes(merged.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))  # the file the owner had, in the owner's line endings
            restored.append(f)
    how = "merge commit" if _ok(project, "rev-parse", "--verify", "-q", "HEAD^2") else "fast-forward"
    if checkout_dir(project, item_id).is_dir():
        remove_checkout(project, item_id)
    _run(project, "branch", "-d", branch)  # merged: git refuses to delete one that is not
    refresh_vocabulary(project, touched)  # the files reached the project now (RUN-vocab, MAP-4)
    return {"item": item_id, "branch": branch, "merge": how, "head": gitops.head(project), "head_before": before, "files": touched, "line_endings_restored": sorted(restored)}


__all__ = ["TakeRefused", "foreign_changes", "is_taken", "take"]
