"""D-206: whether a slice hands its files on is decided by code, with the check `done` runs.

`Run._accept` and the `done` branch of `Run.execute` run, in this order: the hooks' before-checks (GATE-1), the acceptance
command, the hooks' after-checks, then the hooks' `after_accept` (the `prove` hook's proofs and its regression proofs). The
same hooks answer here, built from the same names, so a slice is handed on exactly when `done` would have been accepted on its
files; no run, no store and no step is involved. Library only: it returns the verdict.
"""
from __future__ import annotations

from pathlib import Path

from . import run as _run  # noqa: F401  registers every opt-in hook, as a run does
from .gates import Gates
from .hooks import HookContext, HookSet
from .hooks import build as build_hooks
from .lang import language_for
from .run_types import RunConfig
from .sandbox import run_in_sandbox
from .scripts import Scripts


def acceptance_green(ws: Path, accept: str, cfg: RunConfig, hook_names: list[str], goals: str = "") -> bool:
    """True when the acceptance `accept` and the named hooks' checks all pass on the workspace as it is now."""
    def sandbox(cmd: str) -> tuple[int, str]:
        r = run_in_sandbox(cmd, ws, timeout=cfg.test_timeout, **cfg.sandbox)
        return r.exit_code, r.output

    ctx = HookContext(ws, lambda cmd, label: sandbox(cmd), lambda: 0, lang=language_for(accept), goals=goals)
    extra = ([Gates(ctx, cfg)] if cfg.gates else []) + ([Scripts(ctx, cfg)] if any(cfg.scripts.values()) else [])
    hooks = HookSet(extra + build_hooks(hook_names, ctx, cfg))
    if any(sandbox(c.cmd)[0] != 0 for c in hooks.checks("done", before=True)):
        return False
    if sandbox(accept)[0] != 0 or any(sandbox(c.cmd)[0] != 0 for c in hooks.checks("done", before=False)):
        return False
    return hooks.after_accept([]) is None


__all__ = ["acceptance_green"]
