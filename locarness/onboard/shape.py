"""ONBOARD-1 unit 1 (D-107): the project's shape, read by code before anything else.

What the other units and the review list need to know first: which files the project tracks, the languages by file
count, where its tests are, whether a hand-written decision file exists, how long its history is. Tracked files come
from git when the project is a repository (so build output a `.gitignore` excludes stays out: RustProject's `target/` held
27,000 files against 124 `.rs` sources); otherwise from a walk that skips the usual output folders.
"""
from __future__ import annotations

import os
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

CODE_EXT = {".py": "python", ".rs": "rust", ".go": "go", ".ts": "typescript", ".tsx": "typescript", ".js": "javascript",
            ".java": "java", ".c": "c", ".cpp": "c++", ".cs": "c#", ".kt": "kotlin", ".swift": "swift", ".rb": "ruby",
            ".lua": "lua"}
SKIP_DIRS = {".git", ".locarness", "graphify-out", "target", "node_modules", ".venv", "__pycache__", "dist", "build"}
TEST_DIRS = ("tests", "test", "spec")  # ONBOARD-1 unit 1: the test directories, by their conventional names
DECISION_FILES = ("docs/DECISIONS.md", "DECISIONS.md", "docs/DECISION_LOG.md", "docs/decisions.md")


@dataclass(frozen=True)
class Shape:
    files: tuple[str, ...]  # tracked files, relative to the root, sorted
    languages: dict[str, int]  # language -> code files, by CODE_EXT
    test_dirs: tuple[str, ...]  # top-level test directories present
    decision_files: tuple[str, ...]  # hand-written decision files present (unit 5's user source reads the first)
    commits: int  # the history's length, 0 outside git

    @property
    def main_language(self) -> str | None:
        return max(self.languages, key=self.languages.get) if self.languages else None


def project_files(root: Path) -> list[str]:
    """The project's files: `git ls-files` in a repository, else a walk that skips SKIP_DIRS."""
    try:
        r = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        r = None
    if r is not None and r.returncode == 0:
        return sorted(f for f in r.stdout.split("\0") if f)
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        rel = Path(dirpath).relative_to(root)
        out += [str(rel / f) if str(rel) != "." else f for f in filenames]
    return sorted(out)


def commit_count(root: Path) -> int:
    try:
        r = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=root, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return 0
    return int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else 0


def project_shape(root: Path) -> Shape:
    files = project_files(root)
    languages = Counter(CODE_EXT[Path(f).suffix] for f in files if Path(f).suffix in CODE_EXT)
    tops = {f.split("/", 1)[0] for f in files if "/" in f}
    return Shape(tuple(files), dict(languages.most_common()), tuple(d for d in TEST_DIRS if d in tops),
                 tuple(d for d in DECISION_FILES if d in files), commit_count(root))


def shape_lines(shape: Shape) -> list[str]:
    """The report's lines for the shape (unit 6 stores them as the first block)."""
    langs = ", ".join(f"{lang} {n}" for lang, n in shape.languages.items()) or "no code files by extension"
    return [f"files tracked: {len(shape.files)}; languages: {langs}",
            f"test directories: {', '.join(shape.test_dirs) or 'none found'}",
            f"decision files: {', '.join(shape.decision_files) or 'none found'}; commits: {shape.commits}"]


__all__ = ["CODE_EXT", "DECISION_FILES", "SKIP_DIRS", "TEST_DIRS", "Shape", "commit_count", "project_files", "project_shape",
           "shape_lines"]
