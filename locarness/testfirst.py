"""TEST-1 (D-044 a, D-049) as an opt-in moment hook: the model writes rule tests before any other change.

Phase "tests": only the tests folder may change; `tests_ready` checks by code that the tests compile,
run, and FAIL on the current code (ACCEPT-0's idea for the model's own tests). Phase "implement": the
tests are frozen, and `run_tests` and `done` run them after the acceptance; `done` needs both green.

Measured in the spike (docs/EXPERIMENTS.md): E06 passed 3/3 (the normal loop 0/9), but +150% time and
budget endings from wrong frozen tests, so it is opt-in per plan item, not the default.
Python/unittest only for now: the check and count commands assume it (`test_first_cmd` is configurable).
"""
from __future__ import annotations

import re
import shlex
from pathlib import Path

from .actions import Action
from .hooks import Check, Hook, HookContext, register
from .run_types import EDITS

_COMPILE = "import sys\nfor f in sys.argv[1:]: compile(open(f).read(), f, 'exec')"  # writes no bytecode


@register("test_first")
class TestFirst(Hook):
    name = "test_first"

    def __init__(self, ctx: HookContext, cfg):
        self.ctx, self.folder, self.cmd = ctx, cfg.test_first_dir, cfg.test_first_cmd
        self.phase = "tests"
        self.stats = {"ready_step": None, "tests": 0, "ready_refused": 0, "edits_refused": 0}

    def actions(self) -> list[Action]:
        return [Action("tests_ready", f"finish your rule tests in {self.folder}/; code checks they compile, run, and fail on the current code, then you may change other files", {})]

    def rules(self) -> str:
        return (
            f"- Tests first (TEST-1): before any other change, write unittest tests for the rules the task states into\n"
            f"  {self.folder}/ (file names start with test_), then call tests_ready. Code checks that they compile, run,\n"
            f"  and FAIL on the current code; only then may you change other files.\n"
            f"- After tests_ready, {self.folder}/ is frozen. `done` needs the acceptance and {self.folder}/ to pass.\n"
        )

    def write_roots(self) -> list[str]:
        return [self.folder]

    def before_action(self, name: str, path: str | None) -> str | None:
        in_tests = path is not None and Path(path).parts[:1] == (self.folder,)
        if name in EDITS and self.phase == "tests" and not in_tests:
            self.stats["edits_refused"] += 1
            return f"TEST-1: tests first. Write your rule tests under {self.folder}/, then call tests_ready; other files stay closed until then."
        if name in EDITS and self.phase == "implement" and in_tests:
            self.stats["edits_refused"] += 1
            return f"TEST-1: {self.folder}/ is frozen after tests_ready; change the code until your tests pass."
        if name == "done" and self.phase == "tests":
            return "TEST-1: call tests_ready before done; your rule tests come first."
        return None

    def execute(self, name: str, args: dict) -> str | None:
        return self._ready() if name == "tests_ready" else None

    def _ready(self) -> str:
        if self.phase != "tests":
            return f"TEST-1: tests_ready was already accepted; {self.folder}/ is frozen."
        files = sorted((self.ctx.ws / self.folder).glob("test*.py"))
        problem, out = self._problem(files)
        if problem:
            self.stats["ready_refused"] += 1
            return f"TEST-1: tests_ready refused: {problem}"
        # unittest counts a module that can't import as 1 test, so the methods are counted in the source
        methods = sum(len(re.findall(r"^\s+def test\w*\(", f.read_text(encoding="utf-8"), re.M)) for f in files)
        self.phase, self.stats["ready_step"], self.stats["tests"] = "implement", self.ctx.step(), methods
        return f"TEST-1: accepted, your tests fail on the current code as they should. {self.folder}/ is now frozen.\n{out[-800:]}"

    def _problem(self, files: list[Path]) -> tuple[str | None, str]:
        if not files:
            return f"no test files: write {self.folder}/test_<something>.py first", ""
        rels = " ".join(shlex.quote(f.relative_to(self.ctx.ws).as_posix()) for f in files)
        code, out = self.ctx.run_check(f"python3 -c {shlex.quote(_COMPILE)} {rels}", "model tests compile")
        if code != 0:
            return f"your tests do not compile:\n{out}", out
        code, out = self.ctx.run_check(self.cmd, "model tests on the start state")
        ran = int(m.group(1)) if (m := re.search(r"Ran (\d+) tests?", out)) else 0
        if ran == 0:
            return f"no test ran:\n{out}", out
        if code == 0:
            return f"your {ran} tests already PASS on the current code, so they check nothing new; test the rules the task adds.", out
        return None, out

    def checks(self, action: str) -> list[Check]:
        return [Check("model tests", self.cmd, before=False)] if self.phase == "implement" else []

    def tail(self) -> str:
        if self.phase == "tests":
            return f"Phase: TESTS FIRST. Write rule tests under {self.folder}/, then call tests_ready.\n"
        return f"Phase: IMPLEMENT. {self.folder}/ is frozen; make the acceptance and your tests pass, then call done.\n"

    def on_resume(self, steps: list) -> None:
        if any(s.action == "tests_ready" and s.result.startswith("TEST-1: accepted") for s in steps):
            self.phase = "implement"

    def report(self) -> dict:
        return {"phase": self.phase, **self.stats}
