"""Moment hooks for the code-mode run (D-047 b): extensions plug into fixed moments of the loop
instead of branching inside it. GATE-1 (`gates.py`) and TEST-1 (`testfirst.py`) are hooks; HOOK-1's
project scripts will be too.

A hook implements only the moments it needs; every moment is a no-op by default. Hooks never see the
store or the run: they get a narrow `HookContext` (the workspace and a way to run a check that is
recorded as evidence). With no hooks, the run's prompt is byte-identical to the loop without them.

Moments:
    actions()             extra actions for this run's schema
    rules()               extra system-rule lines, frozen for the run
    write_roots()         extra writable folders (the loop guard hashes them too)
    show_roots()          extra folders shown under "Current files", not writable (PRIN-10: the model must know what exists)
    before_steps()        once before step 1 of a new run (not on resume): a notice for the first prompt
    before_action(n, p)   may refuse an action (p: the edited path, workspace-relative, or None)
    execute(n, args)      handles the hook's own action; None for actions it doesn't own
    checks(action)        extra commands on `run_tests` / `done`, before or after the acceptance
    after_accept(files)   when `done`'s acceptance has passed, with the files the run wrote: a text
                          vetoes (the model keeps working), None accepts
    tail()                one line at the end of the prompt, where it changes every step anyway
    on_resume(steps)      rebuilds the hook's state from the stored steps
    report()              fields for the run summary (SUM-1)
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .lang import PYTHON, RUST, Language  # noqa: F401 (RUST: the break check LANG-ctx swaps the default)
from .actions import Action


@dataclass
class Check:
    label: str  # how results name it, e.g. "gate", "model tests"
    cmd: str
    before: bool  # True: runs before the acceptance and a failure stops there; False: after it


@dataclass
class HookContext:
    ws: Path
    run_check: Callable[[str, str], tuple[int, str]]  # (cmd, label) -> (exit code, output), recorded as EV
    step: Callable[[], int]  # the number of the step being executed
    request: str = ""  # the item's request text (MAP-9 reads the names it mentions in backticks)
    edited: Callable[[], list[str]] = lambda: []  # the files the run has written, workspace-relative (MAP-9's second source, D-092)
    lang: Language = PYTHON  # D-108: the run's language (the digest, the goals, which checks are live)
    goals: str = ""  # D-125: the item's own goals file (D-124), workspace-relative; "" = every goals file is the goals
    project: Path | None = None  # D-221: the project's own folder when `ws` is a checkout of its own (the vocabulary and the decisions are the project's); None = `ws`

    @property
    def root(self) -> Path:
        return self.project or self.ws


class Hook:
    name = ""

    def actions(self) -> list[Action]:
        return []

    def hide_actions(self) -> set[str]:
        return set()

    def rules(self) -> str:
        return ""

    def write_roots(self) -> list[str]:
        return []

    def show_roots(self) -> list[str]:
        return []

    def before_steps(self) -> str:
        return ""

    def before_action(self, name: str, path: str | None) -> str | None:
        return None

    def execute(self, name: str, args: dict) -> str | None:
        return None

    def checks(self, action: str) -> list[Check]:
        return []

    def on_check(self, label: str, code: int, output: str) -> None:
        pass

    def after_accept(self, files: list[str]) -> str | None:
        return None

    def tail(self) -> str:
        return ""

    def on_resume(self, steps: list) -> None:
        pass

    def report(self) -> dict:
        return {}


REGISTRY: dict[str, Callable] = {}  # opt-in hooks a plan item may name: name -> factory(ctx, cfg)


def register(name: str):
    def deco(factory):
        REGISTRY[name] = factory
        return factory
    return deco


class HookSet:
    """The run's hooks, asked in order. The loop calls one method per moment."""

    def __init__(self, hooks: list[Hook]):
        self.hooks = hooks

    def actions(self) -> list[Action]:
        return [a for h in self.hooks for a in h.actions()]

    def hide_actions(self) -> set[str]:
        return {name for h in self.hooks for name in h.hide_actions()}

    def rules(self) -> str:
        return "".join(h.rules() for h in self.hooks)

    def write_roots(self) -> list[str]:
        return [r for h in self.hooks for r in h.write_roots()]

    def show_roots(self) -> list[str]:
        return [r for h in self.hooks for r in h.show_roots()]

    def before_steps(self) -> str:
        return "".join(h.before_steps() for h in self.hooks)

    def refusal(self, name: str, path: str | None) -> str | None:
        return next((r for h in self.hooks if (r := h.before_action(name, path))), None)

    def execute(self, name: str, args: dict) -> str | None:
        return next((r for h in self.hooks if (r := h.execute(name, args)) is not None), None)

    def checks(self, action: str, before: bool) -> list[Check]:
        return [c for h in self.hooks for c in h.checks(action) if c.before == before]

    def on_check(self, label: str, code: int, output: str) -> None:
        for h in self.hooks:
            h.on_check(label, code, output)

    def after_accept(self, files: list[str]) -> str | None:
        return next((v for h in self.hooks if (v := h.after_accept(files))), None)

    def tail(self) -> str:
        return "".join(h.tail() for h in self.hooks)

    def on_resume(self, steps: list) -> None:
        for h in self.hooks:
            h.on_resume(steps)

    def reports(self) -> dict:
        return {h.name: r for h in self.hooks if (r := h.report())}


def build(names: list[str], ctx: HookContext, cfg) -> list[Hook]:
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        raise ValueError(f"unknown hook(s) {unknown}; known: {sorted(REGISTRY)}")
    out = [REGISTRY[n](ctx, cfg) for n in names]
    if getattr(cfg, "extensions", None) or getattr(cfg, "commands_file", ""):
        from .extensions import load_extensions
        out.extend(load_extensions(ctx, cfg))
    return out
