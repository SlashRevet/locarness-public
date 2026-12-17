"""HOOK-1 (D-040, interface D-050): the project's moment scripts, from `.locarness/config.toml` [scripts].

Project-wide like GATE-1: built from the config, not named by a plan item; no commands, no hook. Each
script runs in the sandbox through `ctx.run_check` (recorded as evidence), and its exit code says what
it means:
    0          silent
    1          the script has something to say: its output (the last 1500 characters) is shown once
               per script per run (PRIN-12); later exit-1 output of the same script is suppressed
    2+, a timeout, or an exception
               fail-open: nothing shown, counted as failed, the run goes on
Moments:
    before_steps   once before step 1; the shown outputs are the step-1 notice
    before_edit    on every edit action, with the edited path appended; never refuses the edit, the
                   shown output reaches the next prompt's tail as `Script said: ...`
    after_accept   after `done`'s acceptance passed, with the written paths appended; exit 1 vetoes done
The model sees only the scripts' own output with those prefixes (PRIN-13).
"""
from __future__ import annotations

import shlex

from .hooks import Hook, HookContext
from .run_types import EDITS

MOMENTS = ("before_steps", "before_edit", "after_accept")
SHOWN_CHARS = 1500


class Scripts(Hook):
    """HOOK-1 (D-040): runs the configured scripts at their moments under the exit-code rule above."""
    name = "scripts"

    def __init__(self, ctx: HookContext, cfg):
        self.ctx = ctx
        self.scripts = {m: list(cfg.scripts.get(m, [])) for m in MOMENTS}
        self.spoken: set[tuple[str, str]] = set()  # (moment, command) whose exit-1 output was shown this run
        self.pending: list[str] = []  # before_edit outputs waiting for the next prompt's tail
        self.counts = {"ran": 0, "shown": 0, "suppressed": 0, "failed": 0, "vetoes": 0}

    def before_steps(self) -> str:
        said = [s for cmd in self.scripts["before_steps"] if (s := self._say("before_steps", cmd, []))]
        return "\n\n".join(said)

    def before_action(self, name: str, path: str | None) -> str | None:
        if name in EDITS and path is not None:
            for cmd in self.scripts["before_edit"]:
                if said := self._say("before_edit", cmd, [path]):
                    self.pending.append(f"Script said: {said}")
        return None  # HOOK-1 scripts inform, they never refuse an edit

    def after_accept(self, files: list[str]) -> str | None:
        for cmd in self.scripts["after_accept"]:
            if (said := self._say("after_accept", cmd, files)) is not None:
                self.counts["vetoes"] += 1
                return f"script objected: {said}"
        return None

    def tail(self) -> str:
        text = "".join(f"{p}\n" for p in self.pending)
        self.pending = []
        return text

    def report(self) -> dict:
        return dict(self.counts)

    def _say(self, moment: str, cmd: str, args: list[str]) -> str | None:
        """Run one script with `args` appended (shell-quoted); its output if it is shown now, else None."""
        self.counts["ran"] += 1
        try:
            code, out = self.ctx.run_check(" ".join([cmd, *map(shlex.quote, args)]), "script")
        except Exception:  # fail-open: a broken script or sandbox never stops the run
            code, out = -1, ""
        if code == 0:
            return None
        if code != 1:
            self.counts["failed"] += 1
            return None
        if (moment, cmd) in self.spoken:
            self.counts["suppressed"] += 1
            return None
        self.spoken.add((moment, cmd))
        self.counts["shown"] += 1
        return out.strip()[-SHOWN_CHARS:].strip()
