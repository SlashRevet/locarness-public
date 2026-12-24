"""CONTRACT-1 as an opt-in moment hook (D-055's order, step "a contract check after acceptance", D-064):
when `done`'s acceptance passes, the public signatures of the Python files the run wrote are compared
with their state at the run's start (`contracts.py`). A breaking change refuses `done` once, naming the
change and every caller site outside the changed file, so the model re-checks them; the same change does
not refuse twice, so an intentional one may finish. New files and compatible edits (E15's rule: new
parameters or fields with defaults) never refuse. Off unless a plan item names the hook `contract`.

D-089 measured a third moment, the same check at the edit (a line in the edit's result naming the change and the
files that call the symbol): read in 2 of 3 E15 runs, 0 of 3 accepted, the model took it as a list of callers to
adapt. Withdrawn as a moment (owner, 2026-10-08): the contract check lives at the two planned moments, before the
steps (MAP-9) and after acceptance (here). Return arity from the body stayed in `contracts.py`.
"""
from __future__ import annotations

from pathlib import Path

from .contracts import Change, Signature, Site, call_target, callers, public_signatures, signature_changes
from .hooks import Hook, HookContext, register
from .workspace import files_under, read_text

HEADER = "public signatures changed, re-check every caller:\n"
MAX_SITES = 8  # caller sites named per change; the rest are counted


@register("contract")
class Contract(Hook):
    name = "contract"

    def __init__(self, ctx: HookContext, cfg):
        self.ws = ctx.ws
        self.start = _snapshot(ctx.ws, cfg.write_roots, cfg.protected)
        self.warned: set[tuple[str, str, str]] = set()
        self.last: list[tuple[str, Change, list[Site]]] = []
        self.vetoes = 0

    def after_accept(self, files: list[str]) -> str | None:
        self.last = [(path, c, self._callers(path, c)) for path in files for c in self._changes(path)]
        new = [(path, c, sites) for path, c, sites in self.last if (path, c.name, c.kind) not in self.warned]
        if not new:
            return None
        self.warned |= {(path, c.name, c.kind) for path, c, _ in new}
        self.vetoes += 1
        return HEADER + "\n".join(_line(path, c, sites) for path, c, sites in new)

    def _changes(self, path: str) -> list[Change]:
        """Breaking changes in one written file; a file that is new to this run has none."""
        if not path.endswith(".py") or path not in self.start:
            return []
        source = read_text(self.ws / path)
        return signature_changes(self.start[path], public_signatures(source) if source is not None else {})

    def _callers(self, path: str, change: Change) -> list[Site]:
        return callers(self.ws, call_target(change, self.start[path]), exclude={path})

    def report(self) -> dict:
        changes = [{"path": p, "name": c.name, "kind": c.kind, "callers": len(s)} for p, c, s in self.last]
        return {"signature_changes": changes, "vetoes": self.vetoes}


def _snapshot(ws: Path, roots: list[str], protected: list[str]) -> dict[str, dict[str, Signature]]:
    """Public signatures of every writable Python file at the run's start, by workspace-relative path."""
    out = {}
    for p in files_under(ws, roots):
        if p.suffix != ".py" or any(p.resolve().is_relative_to((ws / d).resolve()) for d in protected):
            continue
        if (source := read_text(p)) is not None:
            out[p.relative_to(ws).as_posix()] = public_signatures(source)
    return out


def _line(path: str, change: Change, sites: list[Site]) -> str:
    """One veto line: `<path>: <name> <kind> (<detail>); callers: <path>:<line> <text>; ...`."""
    head = f"{path}: {change.name} {change.kind} ({change.detail})"
    if not sites:
        return f"{head}; no callers found"
    named = "; ".join(f"{s.path}:{s.line} {s.text}" for s in sites[:MAX_SITES])
    more = f"; and {len(sites) - MAX_SITES} more" if len(sites) > MAX_SITES else ""
    return f"{head}; callers: {named}{more}"
