"""D-203's offline comparison: the code slicer's split of an item against the hand-cut split, the four points of the criterion
fixed in docs/EXPERIMENTS.md. No GPU, no model.

    uv run python -m spikes.slicer_compare --item E15
    uv run python -m spikes.slicer_compare --item E09
    uv run python -m spikes.p0.split --check --item E15-gen        # step 4's rule on the written file

Writes bench/spreadsheet/splits/<item>-gen.toml (the hand cut <item>.toml is only read) and prints each point.
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from bench.kit import Project
from bench.proofs import proof_file
from locarness.slicer_check import compare, generate
from locarness.slicer_split import read_records


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--item", required=True, help="the parent item, e.g. E15 or E09")
    ap.add_argument("--roots", nargs="+", default=["sheet"], help="the project's code folders, relative to the workspace")
    a = ap.parse_args()
    project = Project()
    parent = project.by_id[a.item]
    proof = proof_file(project, parent)
    if proof is None:
        ap.error(f"{a.item} has no proof file, so it has no goals to cut by")
    hand_path = project.root / "splits" / f"{a.item}.toml"
    _, hand = read_records(hand_path.read_text())
    with tempfile.TemporaryDirectory(prefix="slicer-") as tmp:
        ws = Path(tmp) / "ws"
        project.make_workspace(parent, ws)
        split, text = generate(ws, proof, parent.id, parent.title, parent.visible, hand, a.roots)
        out = project.root / "splits" / f"{a.item}-gen.toml"
        out.write_text(text)
        _, gen = read_records(out.read_text())  # the file as the readers see it
        points = compare(a.item, gen, hand, ws, proof, a.roots)
    print(f"{a.item}: generated {len(gen)} slices, hand cut {len(hand)}; written {out.relative_to(project.root.parent.parent)}")
    for n in split.notes:
        print(f"note: {n}")
    for goal, name, module in split.unresolved:
        print(f"unresolved: {goal} calls {name}, imported from {module}, defined nowhere in the start state")
    for p in points:
        print("\n".join(p.lines()))


if __name__ == "__main__":
    main()
