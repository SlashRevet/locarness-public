"""MAP-2's proposal (D-093 S8, R-008): code domains proposed from the graph's communities and edges, never decided by code.

PLAN.md §11: "Communities plus folders only propose rules and a set of about 10–25 domains. You name and correct the
domains once, and from then on they are permanent." Graphify's Leiden communities are too fine for that (176 communities,
about 48 groups over 60 modules on 2026-10-08), so the proposal merges them: every module starts in its majority
community, and the two groups with the most edges between them per module pair are merged until `target` groups remain;
ties go to the alphabetically first pair, so the proposal is reproducible. The owner's names and corrections live in
`docs/DOMAINS.toml`; this only writes a starting point. The 27B model never sees it (D-085).
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

SCOPE = ("locarness/", "bench/", "tools/", "spikes/")  # code that maps to a domain (MAP-3); tests follow what they test
EXCLUDE = ("bench/spreadsheet/",)  # benchmark material, not harness code


def in_scope(path: str) -> bool:
    return path.endswith(".py") and path.startswith(SCOPE) and not path.startswith(EXCLUDE)


def module_graph(graph: dict, scope: Callable[[str], bool] = in_scope) -> tuple[dict[str, int], Counter]:
    """(module -> its majority community, edge counts between module pairs) from a graphify graph.json; `scope` says
    which files are modules to group (this repository's by default; a target workspace's through ONBOARD-1 unit 3)."""
    files, per = {}, defaultdict(Counter)
    for n in graph["nodes"]:
        f = n.get("source_file") or ""
        if scope(f):
            files[n["id"]] = f
            per[f][n.get("community")] += 1
    edges: Counter = Counter()
    for link in graph.get("links", []):
        a, b = files.get(link.get("source")), files.get(link.get("target"))
        if a and b and a != b:
            edges[tuple(sorted((a, b)))] += 1
    return {f: c.most_common(1)[0][0] for f, c in per.items()}, edges


def _cohesion(a: frozenset, b: frozenset, edges: Counter) -> float:
    return sum(edges.get(tuple(sorted((x, y))), 0) for x in a for y in b) / (len(a) * len(b))


def propose(graph: dict, target: int = 10, scope: Callable[[str], bool] = in_scope) -> list[list[str]]:
    """Groups of modules, largest first, at most `target` of them (fewer when nothing connects the rest)."""
    community, edges = module_graph(graph, scope)
    groups: dict[object, set[str]] = defaultdict(set)
    for f, c in community.items():
        groups[c].add(f)
    current = sorted((frozenset(g) for g in groups.values()), key=lambda g: sorted(g))
    cap = 2 * -(-len(community) // target)  # no group grows past twice the average size: without it one group took 51 of 61
    while len(current) > target:
        pairs = [(i, j) for i in range(len(current)) for j in range(i + 1, len(current))
                 if len(current[i]) + len(current[j]) <= cap]
        if not pairs:
            break
        best = max(pairs, key=lambda p: (_cohesion(current[p[0]], current[p[1]], edges), -p[0], -p[1]))
        if _cohesion(current[best[0]], current[best[1]], edges) == 0:
            break
        merged = current[best[0]] | current[best[1]]
        current = sorted([g for k, g in enumerate(current) if k not in best] + [merged], key=lambda g: sorted(g))
    return sorted((sorted(g) for g in current), key=lambda g: (-len(g), g))


def load_graph(root: Path) -> dict:
    return json.loads((root / "graphify-out" / "graph.json").read_text(encoding="utf-8"))


__all__ = ["EXCLUDE", "SCOPE", "in_scope", "load_graph", "module_graph", "propose"]
