"""D-203's offline comparison: a generated split against a hand-cut one, the four points of the criterion fixed in
docs/EXPERIMENTS.md (R-707) before the slicer existed. Each point is met, not met, or has nothing to compare (None);
a difference is printed, never explained away. Library only.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .slicer import GoalReach, Split, goal_reaches, path_lines, plan_split, project_classes
from .slicer_split import Record, goals_test_name, render, request_files

# Fixed from the hand cuts' text before the slicer existed (EXPERIMENTS, "How each point is read"): the contracts a hand cut
# names, per item and hand-cut slice, as (name, defining file, return arity); the slices whose background names a path.
HAND_CUT_CONTRACTS = {"E15": {"E15b": (("parse_ref", "sheet/refs.py", 2),)}}
HAND_CUT_PATHS = {"E15": ("E15a",)}


@dataclass(frozen=True)
class Point:
    n: int
    title: str
    met: bool | None  # None: the hand cut names nothing to compare
    details: tuple[str, ...]

    def lines(self) -> list[str]:
        verdict = {True: "MET", False: "NOT MET", None: "NOTHING TO COMPARE"}[self.met]
        return [f"point {self.n} ({self.title}): {verdict}", *(f"    {d}" for d in self.details)]


def roots_of(h: Record) -> tuple[str, ...]:
    """A hand cut's write roots: its `write_roots`, else the files its request says it changes (E09)."""
    return h.write_roots or request_files(h.request)


def same_slice(g: Record, h: Record) -> bool:
    """Goal sets equal when the hand cut names goals; else the generated roots share a file with the hand cut's."""
    return set(g.goals) == set(h.goals) if h.goals else bool(set(g.write_roots) & set(roots_of(h)))


def visible_names(split: Split, hand: list[Record], parent_visible: str) -> dict[str, str]:
    """R-706: each generated slice takes the `visible` of the hand-cut slice sharing the most goals, else the most files, else
    the parent's own test. D-209: with no hand cut at all, every slice's `visible` names its goals test, which the runner writes
    (the last slice also gets the item's own test there)."""
    if not hand:
        return {s.id: goals_test_name(s.id) for s in split.slices}
    out = {}
    for s in split.slices:
        by_goals = [len(set(s.goals) & set(h.goals)) for h in hand]
        by_files = [len(set(s.write_roots) & set(roots_of(h))) for h in hand]
        scores = by_goals if any(by_goals) else by_files
        out[s.id] = hand[scores.index(max(scores))].visible if any(scores) else parent_visible
    return out


def generate(ws: Path, proof: Path, item: str, title: str, parent_visible: str, hand: list[Record], roots: list[str]) -> tuple[Split, str]:
    """The code slicer's split of an item and the text of its file (R-706's `visible` names taken from the hand cut)."""
    split = plan_split(ws, proof, item, title, roots)
    return split, render(split, visible_names(split, hand, parent_visible))


def compare(item: str, gen: list[Record], hand: list[Record], ws: Path, proof: Path, roots: list[str]) -> list[Point]:
    """The four points, in the criterion's order. `ws` is the item's start state, `proof` its proof file."""
    pairs = [(g, h) if g is not None and same_slice(g, h) else None for g, h in _zip_hand(gen, hand)]
    return [_same_slices(gen, hand, pairs), _write_roots(gen, hand, pairs), _contracts(item, gen, hand, pairs),
            _paths(item, gen, hand, pairs, goal_reaches(ws, proof, roots), project_classes(ws, roots), ws)]


def _zip_hand(gen: list[Record], hand: list[Record]) -> list[tuple[Record | None, Record]]:
    return [(gen[k] if k < len(gen) else None, h) for k, h in enumerate(hand)]


def _desc(r: Record) -> str:
    return f"{r.id} goals {sorted(r.goals) or '-'} roots {list(roots_of(r))}"


def _same_slices(gen: list[Record], hand: list[Record], pairs: list) -> Point:
    details = [f"slices: generated {len(gen)}, hand cut {len(hand)}"]
    for k, (g, h) in enumerate(_zip_hand(gen, hand)):
        details.append(f"position {k + 1}: " + ("same" if pairs[k] else "DIFFERENT") + f" | hand {_desc(h)} | generated " + (_desc(g) if g else "none"))
    details += [f"position {k + 1}: generated slice has no hand-cut counterpart | {_desc(g)}" for k, g in enumerate(gen) if k >= len(hand)]
    return Point(1, "the same slices and order", len(gen) == len(hand) and all(pairs), tuple(details))


def _write_roots(gen: list[Record], hand: list[Record], pairs: list) -> Point:
    details, ok = [], True
    for k, (g, h) in enumerate(_zip_hand(gen, hand)):
        hr, gr = set(roots_of(h)), set(g.write_roots) if g else set()
        verdict = "equal" if hr == gr else "superset, extra " + str(sorted(gr - hr)) if hr <= gr else "missing " + str(sorted(hr - gr))
        if pairs[k] is None:
            details.append(f"{h.id}: no matched generated slice (point 1) | for information, generated position {k + 1}: {verdict}")
            ok = False
        else:
            details.append(f"{h.id} ~ {g.id}: {verdict}")
            ok = ok and hr <= gr
    return Point(2, "write roots equal or a superset", ok, tuple(details))


def _contracts(item: str, gen: list[Record], hand: list[Record], pairs: list) -> Point:
    named = HAND_CUT_CONTRACTS.get(item, {})
    if not named:
        return Point(3, "every kept contract the hand cut names present", None, ("the hand cut names no kept contract",
                     f"generated contract lines: {sum(r.background.count('defined in ') for r in gen)} in all (noise count, not a pass condition)"))
    details, ok = [], True
    for k, h in enumerate(hand):
        for name, file, arity in named.get(h.id, ()):
            if f"`{name}`" not in h.background:
                raise ValueError(f"{h.id}: the hand cut no longer names `{name}`; HAND_CUT_CONTRACTS is stale")
            g = gen[k] if k < len(gen) else None
            line = next((x for x in (g.background.splitlines() if g else []) if x.startswith(f"- {name}: defined in {file}")), None)
            found = pairs[k] is not None and line is not None and f"returns {arity} values" in line
            ok = ok and found
            details.append(f"{h.id} names {name} ({file}, returns {arity} values): " + _contract_verdict(g, pairs[k] is not None, line))
    extra = sum(r.background.count("defined in ") for r in gen) - sum(len(v) for v in named.values())
    return Point(3, "every kept contract the hand cut names present", ok, (*details, f"contract lines beyond the hand cut's: {extra} (a superset is allowed)"))


def _contract_verdict(g: Record | None, matched: bool, line: str | None) -> str:
    if g is None:
        return "ABSENT, no generated slice at this position"
    if line is None:
        return f"ABSENT in generated {g.id}" + ("" if matched else " (not the matched slice either)")
    return f"present in generated {g.id}: {line}" if matched else f"NOT COUNTED, generated {g.id} is not the matched slice (point 1); it carries: {line}"


def _paths(item: str, gen: list[Record], hand: list[Record], pairs: list, reaches: list[GoalReach], classes: set[str], ws: Path) -> Point:
    by_name = {r.name: r for r in reaches}
    details, ok = [], True
    for g in gen:
        expected = path_lines(ws, frozenset(g.write_roots), [by_name[n] for n in g.goals], classes)
        have = [x[2:] for x in g.background.splitlines() if " values are made at " in x]
        good = have == expected  # the expected lines are the one form, so any other text in a path line fails
        ok = ok and good
        details.append(f"{g.id}: {len(expected)} construction site(s) of a checked value in {list(g.write_roots)}; " +
                       ("path lines present" if good and expected else "no constructed value" if good else f"MISMATCH have {have} expected {expected}"))
        details += [f"    {x}" for x in have]
    for hid in HAND_CUT_PATHS.get(item, ()):
        k, h = next((k, h) for k, h in enumerate(hand) if h.id == hid)
        if "is made in" not in h.background:
            raise ValueError(f"{hid}: the hand cut no longer names a path; HAND_CUT_PATHS is stale")
        has = pairs[k] is not None and " values are made at " in gen[k].background
        ok = ok and has
        details.append(f"{hid} names a path in the hand cut: " + (f"generated {gen[k].id} has a path line" if has else "no matched generated slice with a path line"))
    return Point(4, "the path line present for each slice with a constructed value", ok, tuple(details))
