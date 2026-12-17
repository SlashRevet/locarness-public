"""D-221: the folder a run works in, as a unit behind one interface (a variant is a unit, never a flag).

`InPlace` (`[run] checkout = "workspace"`, the default) is today's behaviour: the run's folder is the project's working tree. `Worktree` (`"worktree"`) gives an item a git worktree of
the project outside it, on its own branch cut from the project's head, with Unix line endings; the run's files, sandbox, clean-tree rule, commit and try branches are all there, and the
project's working tree is neither read nor written. The store, the config, the door's files and the vocabulary stay the project's (`Run.project`).
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Protocol

from . import gitops
from .checkout_paths import branch_of, checkout_dir
from .gitops import LF
from .run_types import RunRefused


class RunFolder(Protocol):
    name: str
    separate: bool  # the run's folder is not the project's working tree

    def folder(self, project: Path, item_id: str) -> Path: ...


class InPlace:
    name, separate = "workspace", False

    def folder(self, project: Path, item_id: str) -> Path:
        return Path(project)


class Worktree:
    name, separate = "worktree", True

    def folder(self, project: Path, item_id: str) -> Path:
        """The item's checkout: the one that exists (a restart, a resume), else a new one on `locarness/<item>` cut from the project's head now."""
        path, branch = checkout_dir(project, item_id), branch_of(item_id)
        if path.is_dir():
            if gitops.current_branch(path) != branch:
                raise RunRefused(f"the checkout {path} is not on {branch}: remove it (`lc checkouts`) or take its result first")
            return path
        return add_worktree(project, path, branch)


def add_worktree(project: Path, path: Path, branch: str | None, detach: bool = False) -> Path:
    """`git worktree add` of the project's head at `path` on a new branch (or detached), checked out with Unix line endings; RunRefused with git's words when it cannot."""
    project = Path(project)
    if not gitops.is_repo(project):
        raise RunRefused(f"{project} is not a git repository: a checkout of its own is a git worktree of it")
    head = subprocess.run(["git", "-C", str(project), "rev-parse", "--verify", "-q", "HEAD"], capture_output=True, text=True)
    if head.returncode != 0:
        raise RunRefused(f"{project} has no commit yet: a checkout is cut from its head")
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["git", *LF, "-C", str(project), "worktree", "add", *(["--detach"] if detach else ["-b", branch]), str(path), "HEAD"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RunRefused(f"the checkout {path} could not be made: {(p.stderr or p.stdout).strip()[:300]}")
    return path


FOLDERS = {u.name: u for u in (InPlace(), Worktree())}


def run_folder(name: str) -> RunFolder:
    """The unit for a `[run] checkout` value; an unknown name fails here (at config load)."""
    if name not in FOLDERS:
        raise ValueError(f"unknown [run] checkout {name!r}: {', '.join(FOLDERS)}")
    return FOLDERS[name]


__all__ = ["FOLDERS", "InPlace", "RunFolder", "Worktree", "add_worktree", "run_folder"]
