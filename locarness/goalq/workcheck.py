"""D-219, a record checked on the workspace's own state: the check command is the language's proof command run in the project's sandbox.

`WorkspaceCheck` is the check command `assess_record` calls (`fill.CheckCommand`): it writes the rendered file at the goals path (and the files it needs beside it, `goalspath.support_files`), runs `Language.proof_cmd` through
`run_in_sandbox` with the project's image, memory, cpus and timeout, reads the output with the language's reader, and takes the file out again in a `finally` (and the
folders it made), so whatever happens the workspace is as it was. `check_record` is the whole check: the workspace and the goals path, then the record through
`assess_record` with the definitions of the workspace's tracked files. The start state is the workspace's head when the call is made.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .. import gitops
from ..lang import Language, language_for
from ..sandbox import run_in_sandbox
from .checks import CheckResult, python_result, rust_result
from .conventions import conventions
from .definitions import Definitions
from .fill import Task, assess_record
from .goalspath import goals_path_problems, support_files, workspace_problems
from .prompt import FillContext
from .question import QuestionFile
from .record import Assessment, read_record_text
from .render import Rendered
from .reply import stubs_of

READERS = {"rust": rust_result, "python": python_result}


class WorkspaceCheck:
    """A `CheckCommand` over a workspace: the rendered file at `goals`, the language's proof command in the sandbox, the file out again."""

    def __init__(self, ws: Path, cfg, lang: Language, goals: str):
        self.ws, self.cfg, self.lang, self.goals = Path(ws), cfg, lang, goals

    def __call__(self, rendered: Rendered, qf: QuestionFile) -> CheckResult:
        paths = [self.ws / self.goals, *(self.ws / p for p in support_files(self.ws, self.lang, self.goals))]
        made = [d for p in paths for d in self._missing_dirs(p.parent)]
        try:
            for p in paths:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(rendered.text if p == paths[0] else "", encoding="utf-8")
            r = run_in_sandbox(self.lang.proof_cmd(self.ws, self.goals), self.ws, timeout=self.cfg.test_timeout, **self.cfg.sandbox)
            return READERS[self.lang.name](r.exit_code, r.output, tuple(q.test_name for q in qf.questions))
        finally:
            for p in paths:
                p.unlink(missing_ok=True)
            for d in sorted(set(made), key=lambda d: -len(d.parts)):  # innermost first
                if d.is_dir() and not any(d.iterdir()):
                    d.rmdir()

    def _missing_dirs(self, parent: Path) -> list[Path]:
        out = []
        while not parent.exists() and parent != self.ws:
            out.append(parent)
            parent = parent.parent
        return out


def tracked_files(ws: Path) -> set[str]:
    """The workspace's tracked files at the head (what the definitions reader may read)."""
    out = subprocess.run(["git", "-C", str(ws), "ls-files"], capture_output=True, text=True, check=True).stdout
    return {line for line in out.split("\n") if line}


def check_record(ws: Path, cfg, record_text: str, request: str, accept_cmd: str, goals: str, hooks: list[str] | None = None) -> Assessment:
    """The record on the workspace's head: stage `workspace` or `goals` when the place is wrong, `parse`, `record`, `render` or `run` as `assess_record` says, or good.
    Nothing is left in the workspace (`WorkspaceCheck`)."""
    ws = Path(ws).resolve()
    lang = language_for(accept_cmd)
    if problems := workspace_problems(ws):
        return Assessment("workspace", tuple(problems))
    if problems := goals_path_problems(ws, cfg, lang, goals, hooks or ["prove"]):
        return Assessment("goals", tuple(problems))
    qf, problems = read_record_text(record_text)
    if qf is None:
        return Assessment("parse", problems)
    head = gitops.head(ws)
    ctx = FillContext(conventions(lang.name), Definitions(ws, tracked_files(ws), lang.name))
    task = Task(stubs_of(qf), request, ctx, lang.test_style, WorkspaceCheck(ws, cfg, lang, goals))
    stage, found, rendered, result = assess_record(qf, task)
    return Assessment(stage, found + tuple(f"(harness defect, ours: {d})" for d in task.defects), qf, rendered, result, head)


__all__ = ["READERS", "WorkspaceCheck", "check_record", "tracked_files"]
