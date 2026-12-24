"""PLAN-9's first form (D-112): a model profile per item, from a table or from the item's shape.

A profile is what the model call needs for an item: thinking on or off and the effort. The record (D-109, R-313, R-316)
shows the arm (no thinking) winning most bench items and thinking winning the four the arm loses; so the choice is per
item, not per installation. Two sources, the table first:

- the table: the item's own `profile` entry ("arm" or "think"), the record's verdict for a known item;
- the rule, recorded with a run and never choosing (R-332): the item's shape in its start state:
  (R1) a named existing public symbol whose span in the request shows a signature or a contract word (gains, returns, ->)
  and that has callers in other source modules: a contract change under callers, E15's class;
  (R2) a named existing symbol defined in the largest source module: a change inside the biggest file, E08's class.
  Either would give `think`; else `arm`. Measured offline on the bench (bench/profile_report.py): one real hit in twenty,
  two false alarms, no better than "always arm"; so an item without a table entry runs on the arm and the rule's verdict
  goes into the run's record, for a judgement on a real project's record (PLAN-9's criterion).
The shape is computed by code from what MAP-9 already reads (the request's backticked names, the start state's public
signatures and callers); the model never sees it (PRIN-13).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from locarness.contracts import caller_files
from locarness.minimap import definitions, request_names

CONTRACT_WORDS = re.compile(r"\bgains?\b|\breturns?\b|->")
_BACKTICK = re.compile(r"`([^`]+)`")


@dataclass(frozen=True)
class Profile:
    name: str
    thinking: bool
    effort: str | None


ARM = Profile("arm", False, None)
THINK = Profile("think", True, "medium")
PROFILES = {p.name: p for p in (ARM, THINK)}


@dataclass(frozen=True)
class Shape:
    """What the rule reads from an item: the request's names, which exist in the start state, their callers in other
    source modules (test files excluded), which existing names sit in the largest source module, and which existing
    names the request mentions with a contract word or a signature."""
    names: tuple[str, ...]
    existing: tuple[str, ...]
    callers_elsewhere: dict[str, int]
    in_largest: tuple[str, ...]
    contract_named: tuple[str, ...]
    largest: str


def shape_of(request: str, ws: Path, roots: list[str]) -> Shape:
    names = tuple(request_names(request))
    defs = definitions(ws, roots)
    existing = tuple(n for n in names if n in defs)
    largest = _largest_module(ws, roots)
    callers = {n: _callers_elsewhere(ws, n, defs[n]) for n in existing}
    return Shape(names=names, existing=existing, callers_elsewhere=callers,
                 in_largest=tuple(n for n in existing if largest in defs[n]),
                 contract_named=tuple(n for n in existing if _contract_span(request, n)), largest=largest)


def _callers_elsewhere(ws: Path, name: str, own: set[str]) -> int:
    """Calls of `name` in source files other than the ones defining it; test files are not callers that bind a contract."""
    return sum(n for path, n in caller_files(ws, name, exclude=own) if not _is_test(path))


def _is_test(path: str) -> bool:
    parts = Path(path).parts
    return parts[0].startswith("tests") or Path(path).name.startswith("test_")


def _largest_module(ws: Path, roots: list[str]) -> str:
    best, size = "", -1
    for root in roots:
        for p in sorted((ws / root).rglob("*.py")):
            n = len(p.read_text(errors="replace", encoding="utf-8").splitlines())
            if n > size:
                best, size = p.relative_to(ws).as_posix(), n
    return best


def _contract_span(request: str, name: str) -> bool:
    """The name appears in a backtick span that shows a signature (`name(...)`) or next to a contract word."""
    for span in _BACKTICK.findall(request):
        if name in span and (f"{name}(" in span or CONTRACT_WORDS.search(span)):
            return True
    for m in CONTRACT_WORDS.finditer(request):
        window = request[max(0, m.start() - 40): m.end() + 40]
        if f"`{name}" in window or f"{name}`" in window:
            return True
    return False


def profile_by_rule(shape: Shape) -> tuple[Profile, str]:
    """(profile, why). R1: a contract change under callers; R2: a change in the largest module; else the arm."""
    under_callers = [n for n in shape.contract_named if shape.callers_elsewhere.get(n, 0) > 0]
    if under_callers:
        return THINK, f"R1 contract under callers: {', '.join(under_callers)}"
    if shape.in_largest:
        return THINK, f"R2 in the largest module {shape.largest}: {', '.join(shape.in_largest)}"
    return ARM, "additive or local: no contract under callers, not in the largest module"


def profile_for(table_entry: str, shape: Shape | None) -> tuple[Profile, str, str]:
    """(profile, source, why): the table's entry when the item has one; else the arm. The rule never chooses (R-332: on the
    bench its verdict carried one item of twenty); its verdict is returned in `why` so a run records it for a later judgement."""
    if table_entry:
        if table_entry not in PROFILES:
            raise ValueError(f"unknown profile {table_entry!r}; known: {sorted(PROFILES)}")
        return PROFILES[table_entry], "table", "the item's profile entry"  # PROFILE-table: the record's verdict wins over the rule
    if shape is None:
        return ARM, "default", "no table entry and no shape"
    verdict, why = profile_by_rule(shape)
    return ARM, "default", f"no table entry: the arm; the rule would say {verdict.name} ({why})"  # PROFILE-rule-records: the rule never chooses (R-332)


__all__ = ["ARM", "THINK", "PROFILES", "Profile", "Shape", "shape_of", "profile_by_rule", "profile_for"]
