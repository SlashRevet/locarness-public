"""GATE-1 (D-039) as a moment hook (D-047 b): the project's gate commands (`.locarness/config.toml`
[gate] commands) run in order before the acceptance on `done`; the first failure stops there."""
from __future__ import annotations

from .hooks import Check, Hook, HookContext


class Gates(Hook):
    name = "gates"

    def __init__(self, ctx: HookContext, cfg):
        self.commands = list(cfg.gates)

    def checks(self, action: str) -> list[Check]:
        return [Check("gate", cmd, before=True) for cmd in self.commands] if action == "done" else []
