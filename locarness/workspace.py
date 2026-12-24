"""Workspace file helpers shared by the run's prompt (which files are shown) and its guards (which
files are hashed): one definition of "a visible file under these roots"."""
from __future__ import annotations

from pathlib import Path


def read_text(p: Path) -> str | None:
    """The file's text, or None for a binary or unreadable file."""
    try:
        return p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def is_hidden(ws: Path, p: Path) -> bool:
    rel = p.relative_to(ws).parts
    return any(part.startswith(".") or part == "__pycache__" for part in rel)


def files_under(ws: Path, roots: list[str]) -> list[Path]:
    """Every visible file under the given roots (a root may also be a single file), in sorted order."""
    out = []
    for root in roots:
        base = ws / root
        if base.is_file():
            out.append(base)
        elif base.is_dir():
            out += [p for p in sorted(base.rglob("*")) if p.is_file() and not is_hidden(ws, p)]
    return out


def dir_entries(ws: Path, d: Path) -> list[str] | None:
    """The visible entries of directory `d` inside `ws`, sorted: text files, and sub-directories with a
    trailing `/` (binary files left out). None when `d` is no directory of the workspace."""
    if not d.is_dir() or not d.is_relative_to(ws):
        return None
    out = []
    for p in sorted(d.iterdir()):
        if is_hidden(ws, p):
            continue
        if p.is_dir():
            out.append(p.name + "/")
        elif read_text(p) is not None:
            out.append(p.name)
    return out
