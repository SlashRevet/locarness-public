"""D-209 (R-762, R-764, R-769): is a slice's goals test a sound acceptance, slice by slice? For one item as the slicer cuts it: the first
slice's goals test is red on the item's start state (ACCEPT-0 would not refuse the slice), then, slice by slice in order, the
reference's version of the slice's write roots is put in place and the slice's goals test is run: green when the slice's roots
hold everything its goals need, red when a goal needs a file the roots do not hold (a file behind an entry point, a file the item
creates; D-207's uncovered items) or a name an unpruned share imported from a later slice.

The tests are written by `bench/slices.py::install_test`, the function a run uses, and run by `run_in_sandbox` as `bench.proofs` and
`spikes/p0/split.py --check` run theirs (docker). Library only: `tests/test_slice_goals.py` pins the table.
"""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from bench.kit import Item, Project
from bench.proofs import proof_file
from bench.slices import Slice, install_test
from locarness.sandbox import run_in_sandbox
from locarness.slicer import plan_split
from locarness.slicer_split import goals_test_name

CODE_ROOTS = ["sheet"]


@dataclass(frozen=True)
class GoalsCheck:
    item: str
    slices: tuple[str, ...]  # slice ids in the slicer's order
    first_red: bool  # the first slice's goals test fails on the start state
    green: tuple[bool, ...]  # per slice: its goals test passes once its roots (and the earlier slices') are at the reference
    tail: str  # the tail of the output of whatever was not as it should be

    @property
    def red_slices(self) -> tuple[str, ...]:
        return tuple(s for s, ok in zip(self.slices, self.green) if not ok)

    @property
    def sound(self) -> bool:
        return self.first_red and not self.red_slices


def goals_slices(project: Project, item: Item, ws: Path, roots: list[str] = CODE_ROOTS) -> list[Slice]:
    """The item's slices as the slicer cuts them at its start state `ws`, each with its goals test as its `visible`."""
    split = plan_split(ws, proof_file(project, item), item.id, item.title, roots)
    return [Slice(s.id, s.title, goals_test_name(s.id), "", s.write_roots, "", s.goals) for s in split.slices]


def _test_passes(ws: Path, name: str) -> tuple[bool, str]:
    r = run_in_sandbox(f"python3 -m unittest tests.{Path(name).stem}", ws, timeout=120)
    return r.exit_code == 0, r.output[-800:]


def _bring_in(reference: Path, ws: Path, roots: list[str]) -> None:
    """The reference's version of each root that the reference has, copied into the workspace."""
    for root in roots:
        if (reference / root).is_file():
            (ws / root).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(reference / root, ws / root)


def goals_check_item(project: Project, item: Item, work: Path, roots: list[str] = CODE_ROOTS,
                     extra: dict[str, list[str]] | None = None) -> GoalsCheck | None:
    """None when the item has no proof file. `extra` adds files to a slice's roots by slice id (a planner's answer, D-208)."""
    if proof_file(project, item) is None:
        return None
    ws, reference = work / f"{item.id}-ws", work / f"{item.id}-reference"
    project.make_workspace(item, ws)
    project.make_workspace(item, reference)
    shutil.rmtree(reference / "sheet")
    project.build_stage(item.n, reference)
    slices = goals_slices(project, item, ws, roots)
    install_test(project, item, slices[0], slices[0].visible, ws)
    passed, out = _test_passes(ws, slices[0].visible)
    first_red, notes, green = not passed, (out if passed else ""), []
    for s in slices:
        _bring_in(reference, ws, [*s.write_roots, *(extra or {}).get(s.id, [])])
        install_test(project, item, s, s.visible, ws)
        ok, out = _test_passes(ws, s.visible)
        green.append(ok)
        notes += "" if ok else f"\n[{s.id} with its roots at the reference]\n{out}"
    return GoalsCheck(item.id, tuple(s.id for s in slices), first_red, tuple(green), notes)


def goals_check_all(project: Project, roots: list[str] = CODE_ROOTS) -> list[GoalsCheck]:
    with tempfile.TemporaryDirectory(prefix="goals-check-") as tmp:
        return [c for item in project.items if (c := goals_check_item(project, item, Path(tmp), roots)) is not None]
