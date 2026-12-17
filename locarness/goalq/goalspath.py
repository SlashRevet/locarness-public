"""D-219, where a record's goals file may go, and what the workspace must look like for it.

The goals file of a run is the item's proof (D-124, D-125): the prove hook freezes it against the model's edits, the language runs it by its own command. So its path has the
language's shape (Rust: `tests/goals_*.rs`, one integration test target; Python: `tests_proof/test_*.py`, found by the proof command's discover), lies inside the workspace,
holds no file yet, and is either under a path the run may not write (`protected`) or frozen by the prove hook, which an item with goals always has. The workspace is a git
repository with nothing uncommitted: the file is committed alone and a run refuses a dirty tree (D-035).
"""
from __future__ import annotations

import fnmatch
from pathlib import Path

from .. import gitops


def _under(ws: Path, path: Path, dirs: list[str]) -> bool:
    return any(path.is_relative_to((ws / d).resolve()) for d in dirs)


def goals_path_problems(ws: Path, cfg, lang, goals: str, hooks: list[str] | None = None) -> list[str]:
    """What is wrong with `goals` as the path of a record's goals file; empty when nothing is. `cfg` is the run's config (`write_roots`, `protected`), `lang` the language."""
    if not goals.strip():
        return ["no goals path: name the file the goals are written to (workspace-relative)"]
    rel = Path(goals)
    target = (ws / rel).resolve()
    if rel.is_absolute() or not target.is_relative_to(ws.resolve()):
        return [f"goals path {goals!r} is outside the workspace"]
    if str(rel.parent) != lang.proof_dir or not fnmatch.fnmatch(rel.name, lang.proof_glob):
        return [f"goals path {goals!r} must be {lang.proof_dir}/{lang.proof_glob}: the language's proof command runs and the prove hook freezes only files of that shape"]
    if target.exists():
        return [f"a file is already at {goals!r}: a record never overwrites a file"]
    if _under(ws.resolve(), target, cfg.write_roots) and not _under(ws.resolve(), target, cfg.protected) and "prove" not in (hooks or []):
        return [f"goals path {goals!r} is under a folder the run may write and is not protected: without the prove hook (which freezes it) the model could rewrite its own goals"]
    return []


def support_files(ws: Path, lang, goals: str) -> list[str]:
    """Files the goals file needs beside it that the workspace does not have: Python's proof command is `unittest discover -s tests_proof -t .`, which refuses a start
    directory that is not a package ("Start directory is not importable"), so `tests_proof/__init__.py` goes with the first goals file. Rust needs none."""
    need = [f"{lang.proof_dir}/__init__.py"] if lang.name == "python" else []
    return [p for p in need if not (ws / p).exists()]


def workspace_problems(ws: Path) -> list[str]:
    """The workspace must be a git repository with nothing uncommitted (the harness's own `.locarness/` aside)."""
    if not gitops.is_repo(ws):
        return [f"{ws} is not a git repository: the goals file is committed, and a run needs the commit"]
    changed = gitops.changed_files(ws)
    return [f"the workspace has uncommitted changes ({', '.join(changed[:5])}{', ...' if len(changed) > 5 else ''}): commit or discard them first"] if changed else []


__all__ = ["goals_path_problems", "support_files", "workspace_problems"]
