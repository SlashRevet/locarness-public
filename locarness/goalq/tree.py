"""D-217, the start state's sources on disk: the files the fill step reads signatures and types from, exported from one commit of a repository.

`export_sources(repo, commit, dest)` writes the commit's `.rs`, `.py` and `Cargo.toml` files (not `vendor/` nor `target/`) under `dest` and returns their
relative paths, so a `Definitions` can read them without a checkout of the whole tree. `dest` is the caller's, on disk (never /tmp: it is RAM here).
"""
from __future__ import annotations

import io
import subprocess
import tarfile
from pathlib import Path

KEEP = (".rs", ".py")
SKIP_DIRS = ("vendor/", "target/", ".git/")


def wanted(path: str) -> bool:
    return not path.startswith(SKIP_DIRS) and (path.endswith(KEEP) or path.rsplit("/", 1)[-1] == "Cargo.toml")


def export_sources(repo: Path, commit: str, dest: Path) -> set[str]:
    """The commit's source files as relative paths, written under `dest` (a folder for this commit alone)."""
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", commit], cwd=repo, capture_output=True, text=True, check=True).stdout.split("\n")
    paths = [n for n in names if n and wanted(n)]
    dest.mkdir(parents=True, exist_ok=True)
    if paths:
        data = subprocess.run(["git", "archive", commit, "--", *paths], cwd=repo, capture_output=True, check=True).stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(dest, filter="data")
    return set(paths)


__all__ = ["export_sources", "wanted"]
