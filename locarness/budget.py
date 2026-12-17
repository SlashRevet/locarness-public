"""BUDGET-1 on the product path (D-124): the budget follows the item's own goals.

BUDGET-1 (D-077, adopted D-079) gives an item two steps per proof goal on top of its base budget, so a run that is right
but one step short of `done` is not ended by a fixed count. The benchmark adds them where it installs the proofs
(`bench/runner.py`); an item added by `lc item add`, the service or MCP names its own goals file (`--goals`) and gets them
here, when it is created. The goals file is the prove hook's input: naming one without the hook is refused, so is a file
that is missing or states no goal (a silent fallback would be a plain run with a wrong budget).
"""
from __future__ import annotations

from pathlib import Path

from .lang import language_for
from .store import StoreError

PER_GOAL = 2  # BUDGET-1 (D-077, D-079): extra steps per proof goal; the benchmark's default reads this value


def require_prove(goals: str, hooks: list[str]) -> None:
    """A goals file is the prove hook's input: naming one without the hook is refused (also before a record is checked, D-219: the refusal costs nothing then)."""
    if "prove" not in hooks:
        raise StoreError(f"--goals {goals} needs the prove hook (--hooks prove): only it reads the goals file")


def item_budget(base: int, ws: Path, goals: str, accept: str, hooks: list[str], per_goal: int = PER_GOAL) -> int:
    """The item's step budget: `base`, plus `per_goal` for each goal of its own goals file when the prove hook proves them."""
    if not goals:
        return base
    require_prove(goals, hooks)
    path = (ws / goals).resolve()
    if not path.is_relative_to(ws.resolve()) or not path.is_file():
        raise StoreError(f"goals file {goals} not found in the workspace {ws}")
    n = len(language_for(accept).goals_in(ws, goals))
    if n == 0:
        raise StoreError(f"goals file {goals} states no goal")
    return base + per_goal * n  # BUDGET-own: the budget follows the item's own goals


__all__ = ["PER_GOAL", "item_budget", "require_prove"]
