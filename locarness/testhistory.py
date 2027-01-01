"""D-095: the run's check history, so no guard ends a run on a state it never tested.

Every full check (`run_tests`, an auto-test, `done`) is recorded with the step it ran at, the workspace hash it ran on,
its verdict and the failing tests' ids. LOOP-1/LOOP-4 read a state's verdict before counting a return as a circle, and
LOOP-5 reads it before ending a stall: `pl-input-e15-r3` and `pl-input-r3` E19 were ended on files that pass every check,
because both guards treated an untested state like a failing one.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Check:
    step: int  # the step the check ran at
    state: str  # the workspace hash it ran on (`Run._state`)
    green: bool  # every check of the run passed
    failing: frozenset[str]  # failing test ids, `module.Class.test` (the digest's step B reads them)
    lines: tuple[str, ...] = ()  # D-100: the digest's failure lines, as the model saw them


class CheckHistory:
    """The checks of one run in order. A state's verdict is its latest check: green, red, or None (never tested)."""

    def __init__(self) -> None:
        self.checks: list[Check] = []
        self.by_label: dict[str, tuple[int, frozenset[str]]] = {}

    def record(self, step: int, state: str, green: bool, failing: list[str] | tuple[str, ...] = (),
               lines: list[str] | tuple[str, ...] = ()) -> None:
        self.checks.append(Check(step, state, green, frozenset(failing), tuple(lines)))

    def record_label(self, label: str, step: int, failing: list[str] | tuple[str, ...] = ()) -> None:
        self.by_label[label] = (step, frozenset(failing))

    def previous_label(self, label: str) -> tuple[int, frozenset[str]] | None:
        return self.by_label.get(label)

    def verdict(self, state: str) -> bool | None:
        return next((c.green for c in reversed(self.checks) if c.state == state), None)

    def previous(self) -> Check | None:
        """The run's latest check so far (D-095 step B: the one a new check's failures are compared with)."""
        return self.checks[-1] if self.checks else None

    def latest_since(self, step: int) -> Check | None:
        """D-100: the latest check run at `step` or later (an auto-test runs within the edit's own step)."""
        return next((c for c in reversed(self.checks) if c.step >= step), None)


_IMPORT_FAILED = "unittest.loader._FailedTest."  # unittest's id for a test module that did not import


def newly_red_for(failing: list[str] | tuple[str, ...], prev_failing: frozenset[str] | None) -> frozenset[str]:
    """Tests failing now that were not failing in `prev_failing` (excluding modules that failed to import before)."""
    if prev_failing is None:
        return frozenset()
    unimported = {f[len(_IMPORT_FAILED):] for f in prev_failing if f.startswith(_IMPORT_FAILED)}
    return frozenset(f for f in failing if f not in prev_failing
                     and not any(f.startswith(module + ".") for module in unimported))


def newly_passing_for(failing: list[str] | tuple[str, ...], prev_failing: frozenset[str] | None) -> frozenset[str]:
    """Tests that failed in `prev_failing` and now pass (guards against import-crash masking)."""
    if not prev_failing:
        return frozenset()
    cur = frozenset(failing)
    now_unimported = {f[len(_IMPORT_FAILED):] for f in cur if f.startswith(_IMPORT_FAILED)}
    return frozenset(
        f for f in prev_failing
        if not f.startswith(_IMPORT_FAILED) and f not in cur
        and not any(f.startswith(module + ".") for module in now_unimported)
    )


def newly_red(failing: list[str] | tuple[str, ...], previous: Check | None) -> frozenset[str]:
    """D-095 step B (R-059, R-181): the failing tests that were not failing at the previous check. A test whose module
    did not import at that check never ran there, so it is not newly red; with no previous check nothing is."""
    return newly_red_for(failing, previous.failing if previous is not None else None)


__all__ = ["Check", "CheckHistory", "newly_passing_for", "newly_red", "newly_red_for"]
