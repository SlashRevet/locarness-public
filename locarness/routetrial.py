"""Scoring the coding-functions trial against its bar (docs/EXPERIMENTS.md, entry R-161, fixed before this code).

Three criteria: recall on located misses (docs/RULE_MISSES.toml, R-164), rule lines per session, and F1 on the owner's
labelled sample. Rules CLAUDE.md always loads are left out of the primary counts (R-155) and counted separately as
surfaced everywhere. Pure functions over `routing.replay`'s traces; nothing here reads a transcript.
"""
from __future__ import annotations

import random
import tomllib
from dataclasses import dataclass
from pathlib import Path

SAMPLE_SEED = 161  # fixed in the bar (R-161)
SAMPLE_SIZE = 40


@dataclass(frozen=True)
class Miss:
    id: str
    rules: frozenset[str]
    uid: str  # the tool call where it happened; "" while unlocated


def load_misses(root: Path) -> list[Miss]:
    data = tomllib.loads((root / "docs" / "RULE_MISSES.toml").read_text(encoding="utf-8"))
    return [Miss(m["id"], frozenset(m.get("rules", [])), m.get("uid", "")) for m in data.get("miss", [])]


def surfaced(trace: dict, session: str, index: int, window: int | None = None) -> set[str]:
    """The rules surfaced in this session at or before this event; with `window`, only within the `window` events before
    it (R-167: presence at the moment)."""
    low = -1 if window is None else index - window
    return {rid for i, rid in trace.get(session, []) if low <= i <= index}


def recall(trace: dict, misses: list[Miss], where: dict[str, tuple[str, int]], loaded: frozenset[str],
           loaded_everywhere: bool = False, window: int | None = None) -> tuple[int, int, list[str]]:
    """(hits, counted, hit ids) over located misses. Primary count: loaded rules are left out, and a miss whose rules are
    all loaded counts for neither router; with `loaded_everywhere`, loaded rules count as surfaced at every event."""
    hits, counted, ids = 0, 0, []
    for m in misses:
        if not m.rules or m.uid not in where:
            continue
        rules = m.rules if loaded_everywhere else m.rules - loaded
        if not rules:
            continue
        counted += 1
        session, index = where[m.uid]
        have = surfaced(trace, session, index, window) | (set(loaded) if loaded_everywhere else set())
        if rules & have:
            hits += 1
            ids.append(m.id)
    return hits, counted, ids


def lines_per_session(trace: dict, sessions: list[str], loaded: frozenset[str]) -> float:
    """The mean number of rules surfaced per session, loaded rules left out; sessions with nothing surfaced count as 0."""
    if not sessions:
        return 0.0
    return sum(len({rid for _, rid in trace.get(s, []) if rid not in loaded}) for s in sessions) / len(sessions)


def lines_per_100(trace: dict, n_events: int, loaded: frozenset[str]) -> float:
    """Rule lines per 100 events over all sessions, loaded rules left out (R-167: repeats count, they are noise)."""
    lines = sum(1 for surfacings in trace.values() for _, rid in surfacings if rid not in loaded)
    return 100 * lines / n_events if n_events else 0.0


def sample(n_events: int, size: int = SAMPLE_SIZE, seed: int = SAMPLE_SEED) -> list[int]:
    """The owner's sample: event indexes drawn uniformly with the bar's fixed seed, in order."""
    return sorted(random.Random(seed).sample(range(n_events), min(size, n_events)))


def f1(trace: dict, labelled: dict[str, set[str]], where: dict[str, tuple[str, int]], loaded: frozenset[str]) -> float:
    """F1 of a router's surfaced sets against the owner's labels (keyed by event id) over the sample, loaded rules left
    out of both."""
    tp = fp = fn = 0
    for uid, labels in labelled.items():
        session, index = where[uid]
        got = surfaced(trace, session, index) - loaded
        want = labels - loaded
        tp, fp, fn = tp + len(got & want), fp + len(got - want), fn + len(want - got)
    return 2 * tp / (2 * tp + fp + fn) if tp else 0.0
