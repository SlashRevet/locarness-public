"""D-217 (R-890), the rule of the measurement and its table: when an item counts, and the report of all of them.

An item counts when its fill ended good, at least one goal was confirmed, its run was accepted on the confirmed goals, and every hand-written goal of the item
passes on the result. The whole suite is recorded beside and does not decide (the method counts the hand-written goals; the acceptance already ran the suite
on the confirmed goals). The criterion is the count against `CRITERION` of `TOTAL` items. Pure: rows are dicts that the phases write as JSON.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..testreport_cargo import counts as libtest_counts
from ..testreport_cargo import parse_statuses

CRITERION, TOTAL = 4, 5  # FOUNDATION §9: at least 4 of the 5 items count


@dataclass(frozen=True)
class HandResult:
    """The hand-written goals file run alone on the result."""
    total: int  # the goals the file states
    passed: int
    compiled: bool  # false when the file did not build on the result: nothing of it ran


def hand_result(output: str, names: list[str]) -> HandResult:
    status = parse_statuses(output)
    return HandResult(len(names), sum(status.get(n) == "ok" for n in names), "could not compile" not in output and bool(status))


@dataclass(frozen=True)
class Suite:
    ran: int
    failed: int
    compiled: bool


def suite_result(output: str) -> Suite:
    got = libtest_counts(output)
    return Suite(*(got or (0, 0)), got is not None and "could not compile" not in output)


def judge(fill_ok: bool, confirmed: int, accepted: bool | None, hand: HandResult | None) -> tuple[bool, str]:
    """(counts, why) by the method's rule; the first reason that applies, in the order the chain runs."""
    if not fill_ok:
        return False, "does not count: the fill did not end good"
    if confirmed == 0:
        return False, "does not count: all goals struck"
    if accepted is None:
        return False, "not run yet"
    if not accepted:
        return False, "does not count: the run is not accepted"
    if hand is None:
        return False, "not run yet: the hand-written goals on the result"
    if not hand.compiled:
        return False, "does not count: the hand-written goals file does not compile on the result"
    if hand.passed < hand.total:
        return False, f"does not count: hand-written goals {hand.passed} of {hand.total} pass"
    return True, f"counts: accepted, hand-written goals {hand.passed} of {hand.total} pass"


def _cell(value: object) -> str:
    return "-" if value is None else str(value)


def reds(goals: dict[str, str]) -> str:
    """The confirmed goals that are not green on the accepted change, as `g2 (red)`; `none` when each is."""
    bad = [f"{gid} ({v})" for gid, v in goals.items() if v != "green"]
    return ", ".join(bad) or "none"


COLUMNS = ("item", "fill", "filled", "confirmed", "struck", "struck-edit", "not green on accepted", "run accepted", "attempts", "steps", "model s", "hand goals", "suite", "verdict")


def table_row(apply_row: dict, after_row: dict | None) -> list[str]:
    a = after_row or {}
    hand, suite = a.get("hand"), a.get("suite")
    return [apply_row["item"], "good" if apply_row["fill_ok"] else "not good", _cell(apply_row["filled"]), _cell(apply_row["confirmed"]), _cell(apply_row["struck"]),
            _cell(apply_row["struck_edit"]), reds(apply_row["reference"]) if apply_row["confirmed"] else "-", _cell(a.get("accepted")), _cell(a.get("attempts")),
            _cell(a.get("steps")), _cell(a.get("model_seconds")), f"{hand['passed']} of {hand['total']}" if hand else "-",
            f"{suite['ran']} ran, {suite['failed']} failed" if suite else "-", a.get("why") or apply_row["why"]]


def report_text(apply_rows: list[dict], after_rows: dict[str, dict]) -> str:
    """The table of every item and the count against the criterion."""
    rows = [table_row(r, after_rows.get(r["item"])) for r in apply_rows]
    n = sum(bool((after_rows.get(r["item"]) or {}).get("counts")) for r in apply_rows)
    head = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    verdict = "met" if n >= CRITERION else "not met"
    return "\n".join([*head, *("| " + " | ".join(r) + " |" for r in rows), "", f"{n} of {len(apply_rows)} items count; the criterion is at least {CRITERION} of {TOTAL}: {verdict}.", ""])


__all__ = ["COLUMNS", "CRITERION", "HandResult", "Suite", "TOTAL", "hand_result", "judge", "reds", "report_text", "suite_result", "table_row"]
