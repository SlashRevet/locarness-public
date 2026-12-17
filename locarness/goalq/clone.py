"""D-217 (R-890), a workspace for one item of the measurement, made from a repository's history without touching it.

A fresh clone (hard links to the source's objects, nothing written in the source), put at the item's start commit on a branch of its own; the hand-written
goals file taken out and the confirmed one put in its place under the same name, committed (a run refuses a dirty tree, D-035); the files git does not carry and
a run needs copied over. Every function does one thing and raises on a failed command; none prints.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class CloneError(RuntimeError):
    pass


def git(ws: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(ws), *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise CloneError(f"git {' '.join(args)}: {(p.stderr or p.stdout).strip()}")
    return p.stdout


def clone_at(src: Path, dest: Path, commit: str, branch: str) -> None:
    """`dest` a new clone of `src` at `commit` on `branch`; no remote is left in it (nothing can be pushed to the source from here)."""
    if dest.exists():
        raise CloneError(f"{dest} exists; a workspace is made once")
    p = subprocess.run(["git", "clone", "-q", "--no-checkout", str(src), str(dest)], capture_output=True, text=True)
    if p.returncode != 0:
        raise CloneError(f"git clone: {p.stderr.strip()}")
    git(dest, "checkout", "-q", "-b", branch, commit)
    git(dest, "remote", "remove", "origin")


def copy_identity(src: Path, dest: Path) -> None:
    """The source repository's git user in the clone (a run's commits use the repository's own user, D-036)."""
    for key in ("user.name", "user.email"):
        git(dest, "config", key, git(src, "config", key).strip())


def take_out(ws: Path, rel: str, into: Path) -> Path:
    """Move the tracked file `rel` out of the workspace to `into/<name>`; the file is gone from the tree, not yet from a commit."""
    src = ws / rel
    if not src.is_file():
        raise CloneError(f"{rel} is not in {ws}")
    into.mkdir(parents=True, exist_ok=True)
    dest = into / src.name
    if dest.exists():
        raise CloneError(f"{dest} exists; it holds an earlier file of that name")
    shutil.move(str(src), str(dest))
    return dest


def commit_all(ws: Path, message: str) -> str:
    git(ws, "add", "-A", "--", ".")
    git(ws, "commit", "-q", "-m", message)
    return git(ws, "rev-parse", "HEAD").strip()


def copy_tree(src: Path, dest: Path) -> None:
    """A copy-on-write copy where the filesystem has one (btrfs), a plain copy elsewhere; `dest` must not exist."""
    if dest.exists():
        raise CloneError(f"{dest} exists")
    p = subprocess.run(["cp", "-a", "--reflink=auto", str(src), str(dest)], capture_output=True, text=True)
    if p.returncode != 0:
        raise CloneError(f"cp {src}: {p.stderr.strip()}")


def copy_files(src: Path, dest: Path, names: list[str]) -> None:
    """Files that git does not carry, by their path under `src`, to the same path under `dest`."""
    for name in names:
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / name, dest / name)


__all__ = ["CloneError", "clone_at", "commit_all", "copy_files", "copy_identity", "copy_tree", "git", "take_out"]
