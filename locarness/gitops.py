"""Git for code mode: one commit per accepted item, failed attempts on a branch (PLAN.md §10.6).

Thin wrappers around the git CLI. The harness's own state directory (`.locarness/`) is never
counted as a change and never committed.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .checkout_paths import is_checkout

INTERNAL = ".locarness"


class GitError(RuntimeError):
    pass


LF = ("-c", "core.autocrlf=false", "-c", "core.eol=lf", "-c", "core.safecrlf=false")  # D-221: a run's checkout of its own is Unix line endings whatever the repository's setting says


def _git(ws: Path, *args: str, check: bool = True) -> str:
    conf = LF if is_checkout(ws) else ()
    p = subprocess.run(["git", *conf, "-C", str(ws), *args], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {p.stderr.strip() or p.stdout.strip()}")
    return p.stdout


def is_repo(ws: Path) -> bool:
    return subprocess.run(["git", "-C", str(ws), "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode == 0


def changed_files(ws: Path) -> list[str]:
    """Files that differ from HEAD, including untracked ones; the harness's own directory excluded."""
    out = _git(ws, "status", "--porcelain", "--untracked-files=all")
    paths = []
    for line in out.splitlines():
        path = line[3:]
        if " -> " in path:  # rename: keep the new name
            path = path.split(" -> ", 1)[1]
        path = path.strip('"')
        if not (path == INTERNAL or path.startswith(INTERNAL + "/")):
            paths.append(path)
    return sorted(paths)


def is_clean(ws: Path) -> bool:
    return not changed_files(ws)


def head(ws: Path) -> str:
    return _git(ws, "rev-parse", "HEAD").strip()


def current_branch(ws: Path) -> str:
    return _git(ws, "rev-parse", "--abbrev-ref", "HEAD").strip()


def _add_all(ws: Path) -> None:
    """Stage everything but the harness's directory. Never name `.locarness` in the pathspec: a project that ignores it (as it
    should) makes git refuse the whole add ("paths are ignored by one of your .gitignore files"; L1's first run on RustProject,
    2026-10-12). Stage all, then take the directory back out of the index when it got in."""
    _git(ws, "add", "-A", "--", ".")
    _git(ws, "reset", "-q", "--", INTERNAL)  # GIT-internal: the harness's own directory never enters a run's commit


def commit_all(ws: Path, message: str) -> tuple[str, list[str]]:
    """Commit every change (except the harness's directory); returns (sha, files)."""
    files = changed_files(ws)
    if not files:
        return head(ws), []
    _add_all(ws)
    _git(ws, "commit", "-q", "-m", message)
    return head(ws), files


def commit_paths(ws: Path, paths: list[str], message: str) -> str:
    """Commit exactly `paths` (workspace-relative) and nothing else: they are staged by name and committed by name, so another change in the tree or the index never enters
    the commit (D-219). Returns the new head."""
    _git(ws, "add", "--", *paths)
    _git(ws, "commit", "-q", "-m", message, "--", *paths)
    return head(ws)


def move_head_back(ws: Path, to: str, expected: str) -> None:
    """Move the current branch from `expected` to `to` and nothing else: the tree and the index stay as they are. Fails, changing nothing, when the head is no longer `expected`."""
    _git(ws, "update-ref", "-m", f"undo {expected[:10]}", "HEAD", to, expected)


def unstage(ws: Path, paths: list[str]) -> None:
    """Take `paths` out of the index (the files stay in the tree)."""
    _git(ws, "rm", "--cached", "-q", "--ignore-unmatch", "--", *paths)


def save_attempt(ws: Path, branch: str, message: str) -> str | None:
    """Commit the current changes to a new branch, then return to the original branch with a clean tree (D-031).

    Returns the branch name, or None when there was nothing to save.
    """
    if is_clean(ws):
        return None
    original = current_branch(ws)
    _git(ws, "checkout", "-q", "-b", branch)
    _add_all(ws)
    _git(ws, "commit", "-q", "-m", message)
    _git(ws, "checkout", "-q", original)
    return branch


def files_in(ws: Path, sha: str) -> list[str]:
    return [p for p in _git(ws, "show", "--name-only", "--format=", sha).splitlines() if p]
