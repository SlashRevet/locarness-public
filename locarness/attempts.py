"""D-105 (R-239): a restart at the attempt level, one form of LOOP-4's escalation (PLAN: a blocked item goes back);
D-117 (R-358, R-359): the escalation as a unit, which endings restart and which profile a later attempt runs with.

An attempt that ended without acceptance runs once more on a fresh start state. Right and wrong runs of an item start
from identical prompts and part by the sampled choice (R-217), and 66 of 71 lost runs since `pl-input-r1` ended
`blocked`. Two escalations:

- `SAME` (D-105, adopted): only a `blocked` ending restarts, and the next attempt runs with the same profile.
- `THINK_SECOND` (D-117, dark): a `blocked` or `budget` ending restarts, and the next attempt runs with thinking
  (D-112's `THINK`); the arm wins most items cheaply, thinking took the arm's losers (E15 3 of 3 in 8–11 steps, R-316).
  `error` is not restarted (in the record a thought that ran to the cap, which thinking can repeat; R-359).

Pure control flow: the caller builds each attempt (workspace, store, the model under `profile_for(k)`) and scores the last.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from .profile import THINK, Profile

T = TypeVar("T")


@dataclass(frozen=True)
class Escalation:
    name: str
    restart_on: tuple[str, ...]  # the endings a restart answers
    later: Profile | None  # the profile of every attempt after the first; None = the first attempt's

    def profile_for(self, k: int) -> Profile | None:
        """The profile attempt `k` runs with; None keeps the caller's model as it is."""
        return None if k == 1 else self.later


SAME = Escalation("same", ("blocked",), None)
SAME_ALL = Escalation("same_all", ("blocked", "budget"), None)
THINK_SECOND = Escalation("think_second", ("blocked", "budget"), THINK)
ESCALATIONS = {e.name: e for e in (SAME, SAME_ALL, THINK_SECOND)}


def escalation(name: str) -> Escalation:
    """The escalation by its config name; an unknown name fails loud."""
    if name not in ESCALATIONS:
        raise ValueError(f"unknown escalation {name!r}; known: {sorted(ESCALATIONS)}")
    return ESCALATIONS[name]


def run_attempts(attempt: Callable[[int], T], end_reason: Callable[[T], str | None], restarts: int,
                 esc: Escalation = SAME) -> list[T]:
    """Attempt 1, then up to `restarts` more while the last one ended in one of `esc.restart_on`; every attempt in order."""
    done = [attempt(1)]
    while len(done) <= restarts and end_reason(done[-1]) in esc.restart_on:
        done.append(attempt(len(done) + 1))
    return done


def model_for(model, esc: Escalation, k: int):
    """The model attempt `k` runs with: the caller's, or the same client under the escalation's later profile."""
    p = esc.profile_for(k)
    return model if p is None else model.with_profile(p.thinking, p.effort, p.name)


__all__ = ["ESCALATIONS", "Escalation", "SAME", "THINK_SECOND", "escalation", "model_for", "run_attempts"]
