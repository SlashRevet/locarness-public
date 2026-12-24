"""D-219, a good record becomes the item's goals file: written at the goals path, committed by path, and taken back only as far as it is the install's own.

The check can take minutes, so the install looks at the workspace again right before it writes (`workspace_problems`, and the head the check ran on): a change that arrived
meanwhile is refused, never swept in. It writes only the goals file and the files the language needs beside it (`support_files`) and commits exactly those paths
(`gitops.commit_paths`), so no other change can enter the commit. `rollback` undoes only that: when the head is still the install's commit it moves the head back (tree and index
untouched) and removes the files the install wrote, if they are as it wrote them; when the head has moved on it rewrites nothing and says what it left.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .. import gitops
from ..lang import language_for
from .goalspath import support_files, workspace_problems
from .record import Assessment


class InstallRefused(ValueError):
    """The install did not happen, and nothing was written: `stage` and `problems` as a record check names them."""

    def __init__(self, stage: str, problems: tuple[str, ...]):
        super().__init__("; ".join(problems))
        self.stage, self.problems = stage, problems


@dataclass(frozen=True)
class Installed:
    goals: str  # workspace-relative path of the goals file
    commit: str  # the commit that holds the files
    head_before: str  # where `rollback` moves the head back to
    written: tuple[tuple[str, str], ...] = ()  # (path, the text written), the files the install made and may remove
    made: tuple[str, ...] = ()  # the folders the install made, innermost first, removed with the files when empty


def refusals(ws: Path, assessment: Assessment, paths: list[str]) -> tuple[str, ...]:
    """What has changed since the check: the workspace is no longer clean, the head moved, a path to write exists now."""
    out = list(workspace_problems(ws))
    if assessment.head and gitops.head(ws) != assessment.head:
        out.append(f"the head moved from {assessment.head[:10]} to {gitops.head(ws)[:10]} while the record was checked")
    out += [f"{p!r} exists now" for p in paths if (ws / p).exists()]
    return tuple(f"the workspace changed during the check: {m}" for m in out)


def install_record(ws: Path, assessment: Assessment, goals: str, accept: str, message: str) -> Installed:
    """Write the rendered file at `goals` (and the files the language needs beside it) and commit exactly those. Refuses, writing nothing, when the workspace is not as the check
    found it."""
    if not (assessment.good and assessment.rendered):
        raise InstallRefused("record", ("only a record that is good is installed",))
    ws = Path(ws)
    paths = [goals, *support_files(ws, language_for(accept), goals)]
    if problems := refusals(ws, assessment, paths):
        raise InstallRefused("workspace", problems)
    before, texts = gitops.head(ws), {p: assessment.rendered.text if p == goals else "" for p in paths}
    made = _missing_dirs(ws, paths)
    for p, text in texts.items():
        (ws / p).parent.mkdir(parents=True, exist_ok=True)
        (ws / p).write_text(text, encoding="utf-8")
    try:
        commit = gitops.commit_paths(ws, paths, message)
    except Exception:
        _remove(ws, tuple(texts.items()), made)
        raise
    return Installed(goals, commit, before, tuple(texts.items()), made)


def _missing_dirs(ws: Path, paths: list[str]) -> tuple[str, ...]:
    """The folders of `paths` that do not exist yet, innermost first: the ones the install will make."""
    out: list[str] = []
    for p in paths:
        d = (ws / p).parent
        while d != ws and not d.exists():
            if (rel := d.relative_to(ws).as_posix()) not in out:
                out.append(rel)
            d = d.parent
    return tuple(sorted(out, key=lambda r: -len(Path(r).parts)))


def _remove(ws: Path, written: tuple[tuple[str, str], ...], made: tuple[str, ...]) -> list[str]:
    """Remove the files the install wrote that are still as it wrote them, then the folders it made if they are empty; the paths it left (changed since) are returned."""
    left = []
    for p, text in written:
        f = ws / p
        if f.exists() and f.read_text(encoding="utf-8") != text:
            left.append(p)
        else:
            f.unlink(missing_ok=True)
    for rel in made:
        if (ws / rel).is_dir() and not any((ws / rel).iterdir()):
            (ws / rel).rmdir()
    return left


def rollback(ws: Path, installed: Installed) -> str:
    """Undo `install_record` as far as it is the install's own; returns "" when all is undone, else what was left and why. The head moves back only if it is still the install's
    commit; the tree and the index keep every other change."""
    ws = Path(ws)
    if gitops.head(ws) != installed.commit:
        return (f"the head moved on after the install (now {gitops.head(ws)[:10]}), so history was not rewritten: commit {installed.commit[:10]} with "
                f"{', '.join(p for p, _ in installed.written)} is still there (`git revert {installed.commit[:10]}` takes it out)")
    gitops.move_head_back(ws, installed.head_before, installed.commit)
    gitops.unstage(ws, [p for p, _ in installed.written])
    left = _remove(ws, installed.written, installed.made)
    return f"the commit is taken back; {', '.join(left)} changed since the install and was left in the tree" if left else ""


__all__ = ["Installed", "InstallRefused", "install_record", "refusals", "rollback"]
