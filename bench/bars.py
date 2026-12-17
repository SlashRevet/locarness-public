"""D-080's four bars for a measured probe set, R-065's and R-227's time, D-102's exit condition (R-250; promoted from the
session scratchpad, where the same computation reproduced `pl-editcheck` 20/24 and 72.8 s and `pl-newly` 19/24 and 79.7 s).

A set is `<prefix>-r1..r3` (the probe set) and `<prefix>-reg-r1` (the regression set) under runs/p0. Fully right: accepted,
every hidden test green, no regression. Time (R-065): the median over items of each item's median seconds over its accepted
runs, over the items accepted in every set compared; pooled (R-227): the same with the runs of two sets taken together.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass
from pathlib import Path

PROBE_RUNS = 3


@dataclass(frozen=True)
class SetBars:
    fully_right: int
    runs: int
    accepted_with_regression: int
    regression_right: int
    regression_items: int


def fully_right(entry: dict) -> bool:
    return (entry.get("end_reason") == "accepted" and entry.get("hidden_total") is not None  # no hidden tests (D-214): never "fully right"
            and entry.get("hidden_passed") == entry.get("hidden_total") and not entry.get("regressions"))


def load_set(root: Path, prefix: str) -> tuple[list[dict], dict]:
    """The probe runs' item entries (r1..r3) and the regression run's, from their summary.json files."""
    def items(label: str) -> dict:
        return json.loads((root / label / "summary.json").read_text())["items"]
    return [items(f"{prefix}-r{i}") for i in range(1, PROBE_RUNS + 1)], items(f"{prefix}-reg-r1")


def set_bars(probe: list[dict], regression: dict) -> SetBars:
    """Bars 1-3 of D-080 for one set (bar 4, the time, needs the items accepted in the sets compared)."""
    entries = [e for run in probe for e in run.values()]
    return SetBars(sum(map(fully_right, entries)), len(entries),
                   sum(e.get("end_reason") == "accepted" and bool(e.get("regressions")) for e in entries),
                   sum(map(fully_right, regression.values())), len(regression))


def _accepted_seconds(runs: list[dict], item: str) -> list[float]:
    return [r[item]["seconds"] for r in runs if item in r and r[item].get("end_reason") == "accepted"]


def common_items(*sets: list[dict]) -> list[str]:
    """The probe items accepted at least once in every set given."""
    items = sorted(set().union(*(r.keys() for runs in sets for r in runs)))
    return [it for it in items if all(_accepted_seconds(runs, it) for runs in sets)]


def median_seconds(runs: list[dict], items: list[str]) -> float:
    """R-065: the median over `items` of each item's median accepted seconds in `runs` (pass two sets' runs for R-227)."""
    return statistics.median(statistics.median(_accepted_seconds(runs, it)) for it in items)


def three_of_three(*sets: list[dict]) -> dict[str, bool]:
    """D-102: for each probe item, whether it was fully right in all three runs of at least one set."""
    items = sorted(set().union(*(r.keys() for runs in sets for r in runs)))
    return {it: any(all(fully_right(r[it]) for r in runs if it in r) for runs in sets) for it in items}


__all__ = ["PROBE_RUNS", "SetBars", "common_items", "fully_right", "load_set", "median_seconds", "set_bars", "three_of_three"]
