"""D-207 (R-742, R-745): the slicer scored against the reference. For one item: the files the reference changes or creates between
the stage before the item and the stage after it, the write roots the slicer cuts the item into, the changed files outside the
roots (missing: a slice that needs one cannot do it, the write is refused) and the roots the reference does not change (extra).

Lives on the bench side because it builds the reference stages (`Project.build_stage`); `locarness/` does not import `bench/`.
Library only: `spikes/slicer_reach.py` prints it, `tests/test_slicer_reach.py` pins it.
"""
from __future__ import annotations

import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from bench.kit import Item, Project
from bench.proofs import proof_file
from locarness.slicer import Split, plan_split

ROOTS = ["sheet"]  # the benchmark's code folder
FinalRoots = Callable[[Item, Split, Path], dict[str, tuple[str, ...]]]  # D-208: (item, the slicer's cut, its start state) -> slice id -> final roots


@dataclass(frozen=True)
class Reach:
    item: str
    changed: tuple[str, ...]  # files under the code roots the reference changes or creates (`__init__.py` left out)
    slices: tuple[tuple[str, ...], ...]  # each slice's write roots, in the slicer's order
    missing: tuple[str, ...]  # changed files outside every slice's roots
    extra: tuple[str, ...]  # files in the roots' union the reference does not change

    @property
    def covered(self) -> bool:
        return not self.missing


def reference_changes(project: Project, item: Item, roots: list[str]) -> set[str]:
    """The files under `roots` that the reference changes or creates from the stage before `item` to the stage after it."""
    with tempfile.TemporaryDirectory(prefix="reach-") as tmp:
        before, after = Path(tmp) / "before", Path(tmp) / "after"
        project.build_stage(item.n - 1, before)
        project.build_stage(item.n, after)
        found = {str(p.relative_to(after)) for p in after.rglob("*.py") if p.name != "__init__.py"}
        return {f for f in found if _under(f, roots) and (not (before / f).exists() or (before / f).read_bytes() != (after / f).read_bytes())}


def _under(rel: str, roots: list[str]) -> bool:
    return any(rel == r or rel.startswith(r.rstrip("/") + "/") for r in roots)


def item_reach(project: Project, item: Item, roots: list[str] = ROOTS, final_roots: FinalRoots | None = None) -> Reach | None:
    """The item scored; None when it has no proof file, so no goals to cut by. With `final_roots` the slices' roots are the ones it
    gives for the slicer's cut (D-208: the planner's, after code's rule), not the slicer's own."""
    proof = proof_file(project, item)
    if proof is None:
        return None
    changed = reference_changes(project, item, roots)
    with tempfile.TemporaryDirectory(prefix="reach-") as tmp:
        ws = Path(tmp) / "ws"
        project.make_workspace(item, ws)
        split = plan_split(ws, proof, item.id, item.title, roots)
        given = final_roots(item, split, ws) if final_roots else {}
    slices = tuple(tuple(given[s.id]) if final_roots else s.write_roots for s in split.slices)
    union = set().union(*(set(s) for s in slices)) if slices else set()
    return Reach(item.id, tuple(sorted(changed)), slices, tuple(sorted(changed - union)), tuple(sorted(union - changed)))


def all_reaches(project: Project, roots: list[str] = ROOTS, final_roots: FinalRoots | None = None) -> list[Reach]:
    return [r for item in project.items if (r := item_reach(project, item, roots, final_roots)) is not None]


def totals(reaches: list[Reach]) -> tuple[list[str], int, int]:
    """(the items whose changed files are all inside the roots, changed files outside the roots, roots the reference leaves alone)."""
    return [r.item for r in reaches if r.covered], sum(len(r.missing) for r in reaches), sum(len(r.extra) for r in reaches)
