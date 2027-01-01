"""PROVE-1 (D-064) as an opt-in moment hook `prove`: done means every stated goal is proven.

The item's goals are the proof files already installed under `tests_proof/` (by the planner; in the
benchmark by `bench.runner`). The hook lists the goals once before step 1, freezes `tests_proof/`, runs
the proofs after the acceptance on every `run_tests` (output visible to the model), and vetoes an
accepted `done` while a goal is unproven, naming it. The tail shows the ledger as of the last `done`.
No proof files: the hook is inert, so the prompt equals a run without it.
"""
from __future__ import annotations

from pathlib import Path

from .hooks import Check, Hook, HookContext, register
from .proofs import PROOF_DIR, REGRESS_DIR, Goal, goals_in
from .run_types import EDITS

def goals_heading(where: str = f"{PROOF_DIR}/") -> str:
    return (f"Goals for this task (each is proven by a test under {where}, shown under Current files; "
            "run_tests runs them; done is refused while one is unproven):")


def frozen_line(where: str = f"{PROOF_DIR}/") -> str:
    return f"{where} is frozen: the proofs are the goals, make the code pass them"


GOALS_HEADING = goals_heading()  # the Python texts, as before D-108
FROZEN = frozen_line()
REGRESS_LINE = f"Regression proofs of earlier work run with the tests ({REGRESS_DIR}/); their rules must stay green."


@register("prove")
class Prove(Hook):
    name = "prove"

    def __init__(self, ctx: HookContext, cfg):
        self.ctx = ctx
        self.lang = ctx.lang  # D-108: where the goals live, how they are read and proven
        self.own = ctx.goals  # D-125: the item's own goals file; "" = every goals file
        self.goals: list[Goal] = self.lang.goals_in(ctx.ws, self.own)
        self.regress: list[Goal] = goals_in(ctx.ws, self.lang.regress_dir) if self.lang.regress_dir else []  # PROVE-1b (D-080): earlier items' proofs
        self.statuses: dict[str, str] | None = None  # None: no proof run through this hook yet
        self.regress_red: list[str] = []
        self.vetoes = 0
        self.clean = bool(getattr(cfg, "clean_feedback", False))

    def show_roots(self) -> list[str]:
        return self.lang.show_paths(self.ctx.ws, self.own) if self.goals else []  # the proofs are shown, never guessed (PRIN-10); regression proofs are not: too many, read on demand

    def before_steps(self) -> str:
        if not self.goals:
            return ""
        lines = [goals_heading(self.lang.goals_label(self.own))] + [f"- {g.name}: {g.sentence}" for g in self.goals]
        return "\n".join(lines + ([REGRESS_LINE] if self.regress else []))

    def before_action(self, name: str, path: str | None) -> str | None:
        if self.goals and name in EDITS and path is not None and self.lang.is_frozen(path, self.ctx.ws):
            return frozen_line(self.lang.goals_where)  # LANG-prove: the language says what is frozen and how it is proven
        return None

    def checks(self, action: str) -> list[Check]:
        if not self.goals or action != "run_tests":
            return []
        return [Check("proofs", self.lang.proof_cmd(self.ctx.ws, self.own), before=False)] + ([Check("regression proofs", self.lang.regress_cmd, before=False)] if self.regress else [])

    def on_check(self, label: str, code: int, output: str) -> None:
        if self.clean and self.goals and label == "proofs":
            self.statuses = self.lang.parse_statuses(output)

    def after_accept(self, files: list[str]) -> str | None:
        if not self.goals:
            return None
        _, out = self.ctx.run_check(self.lang.proof_cmd(self.ctx.ws, self.own), "proofs")
        self.statuses = self.lang.parse_statuses(out)
        unproven = self._unproven()
        self.regress_red = self._regression_red() if self.regress else []
        if unproven or self.regress_red:
            self.vetoes += 1
            parts = ["unproven goals: " + "; ".join(f"{g.name} ({g.sentence})" for g in unproven)] if unproven else []
            parts += ["earlier rules broken: " + "; ".join(self.regress_red)] if self.regress_red else []
            return "; ".join(parts)
        return None

    def _regression_red(self) -> list[str]:
        """PROVE-1b: the earlier items' proofs that are not green now, named with their sentences."""
        _, out = self.ctx.run_check(self.lang.regress_cmd, "regression proofs")
        statuses = self.lang.parse_statuses(out)
        return [f"{g.name} ({g.sentence})" for g in self.regress if statuses.get(g.name) != "ok"]

    def _unproven(self) -> list[Goal]:
        return [g for g in self.goals if (self.statuses or {}).get(g.name) != "ok"]

    def tail(self) -> str:
        if not self.goals:
            return ""
        if self.statuses is None:
            if self.clean:
                return f"Task goals: {len(self.goals)} stated (0/{len(self.goals)} verified yet).\n"
            return f"Goals: {len(self.goals)} stated, not checked by done yet.\n"
        missing = [g.name for g in self._unproven()]
        if self.clean:
            line = f"Task goals: {len(self.goals) - len(missing)}/{len(self.goals)} passing"
            return line + (f"; remaining: {', '.join(missing)}" if missing else " (all passing)") + "\n"
        line = f"Goals proven: {len(self.goals) - len(missing)}/{len(self.goals)}"
        return line + (f", unproven: {', '.join(missing)}" if missing else "") + "\n"

    def on_resume(self, steps: list) -> None:
        pass  # the statuses are unknown after a restart; the tail says "not checked by done yet"

    def report(self) -> dict:
        if not self.goals:
            return {"goals": 0, "note": "no proofs installed"}
        unproven = [g.name for g in self._unproven()]  # never checked: every goal is unproven, and proven is None
        proven = None if self.statuses is None else len(self.goals) - len(unproven)
        return {"goals": len(self.goals), "proven": proven, "unproven": unproven, "done_vetoes": self.vetoes,
                **({"regression_goals": len(self.regress), "regression_red": self.regress_red} if self.regress else {})}
