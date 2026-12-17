"""D-212 (R-785, R-793): which items have E13's class, counted offline. For one item as the slicer cuts it: every piece of the reference's
change (a changed block; a block of new lines split at blank lines) is taken out of the reference alone and each slice's goals test is
run; a slice NEEDS a piece when its test is green on the reference and red without the piece. A slice that needs a piece in a file it
may not write is classed by whose file that is:

- `A` (E13's): the file is an earlier slice's, and that slice's own goals stay green without the piece;
- `A-forced`: the same, but the earlier slice's goals need the piece too, so it writes it anyway;
- `B` (D-207's): the file is no slice's;
- `C` (the order): the file is only a LATER slice's.

A diagnosis of the benchmark, not something a run can use: it needs the reference. A piece whose removal stops a module from importing counts as
needed by every slice that imports it; pieces are paragraphs, not statements. Library only: `spikes/shared_files.py` prints and writes it.
"""
from __future__ import annotations

import difflib
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from bench.kit import Item, Project
from bench.proofs import goals_text, proof_file
from locarness.sandbox import run_in_sandbox
from locarness.slicer import plan_split
from locarness.slicer_split import goals_test_name

KINDS = ("A", "A-forced", "B", "C")
Runner = Callable[[Path, str], bool]  # (workspace, test file name under tests/) -> the test passes
SliceFiles = tuple[str, tuple[str, ...], str]  # (slice id, its write roots, its goals test file name)


@dataclass(frozen=True)
class Finding:
    kind: str  # one of KINDS
    slice: str  # the slice that needs the piece
    file: str
    lines: str  # `file:first-last` of the piece in the reference (1-based)
    text: str  # the piece's first characters
    owners: tuple[str, ...]  # the slices that may write the file


def local_runner(ws: Path, test: str) -> bool:
    """The test run with the host's python in the workspace (no docker): the reference's own code, a few tenths of a second each."""
    return subprocess.run([sys.executable, "-m", "unittest", f"tests.{Path(test).stem}"], cwd=ws, capture_output=True).returncode == 0


def sandbox_runner(ws: Path, test: str) -> bool:
    """The same run in the project's sandbox (docker), as the other checks run their tests."""
    return run_in_sandbox(f"python3 -m unittest tests.{Path(test).stem}", ws, timeout=120).exit_code == 0


def change_pieces(old: list[str], new: list[str]) -> list[tuple[int, int, int, int]]:
    """The pieces of the change from `old` to `new` as (old first, old end, new first, new end) line ranges: every changed block, and an
    inserted block paragraph by paragraph (split at blank lines), so one new line beside a new function is a piece of its own."""
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag != "insert":
            out.append((i1, i2, j1, j2))
            continue
        k = j1
        while k < j2:
            while k < j2 and not new[k].strip():
                k += 1
            end = k
            while end < j2 and new[end].strip():
                end += 1
            if end > k:
                out.append((i1, i1, k, end))
            k = end
    return out


def without_piece(old: list[str], new: list[str], piece: tuple[int, int, int, int]) -> str:
    """The new text with only that piece taken out: the old lines stand where the piece was."""
    i1, i2, j1, j2 = piece
    return "".join(new[:j1] + old[i1:i2] + new[j2:])


def classify(owners: list[str], needer: str, needers: set[str], order: list[str]) -> str:
    """The class of a piece that `needer` needs in a file it may not write; `owners` are the slices that may, `needers` all that need it."""
    if not owners:
        return "B"
    earlier = [o for o in owners if order.index(o) < order.index(needer)]
    if not earlier:
        return "C"
    return "A-forced" if any(o in needers for o in earlier) else "A"


def code_files(ws: Path, code_root: str) -> list[str]:
    return sorted(p.relative_to(ws).as_posix() for p in (ws / code_root).rglob("*.py"))


def find_shared(start: Path, ref: Path, slices: list[SliceFiles], runner: Runner, code_root: str = "sheet") -> list[Finding]:
    """The findings for a split: `start` is the item's start state, `ref` the reference after it with each slice's goals test already in
    `ref/tests/`. The reference is edited piece by piece and restored; slices whose test is not green on the reference are not judged."""
    order = [sid for sid, _, _ in slices]
    base = {sid: runner(ref, test) for sid, _, test in slices}
    found = []
    for f in code_files(ref, code_root):
        new = (ref / f).read_text().splitlines(keepends=True)
        old = (start / f).read_text().splitlines(keepends=True) if (start / f).exists() else []
        owners = [sid for sid, roots, _ in slices if f in roots]
        for piece in change_pieces(old, new):
            (ref / f).write_text(without_piece(old, new, piece))
            needers = {sid for sid, _, test in slices if base[sid] and not runner(ref, test)}
            (ref / f).write_text("".join(new))
            for n in order:
                if n in needers and n not in owners:
                    found.append(Finding(classify(owners, n, needers, order), n, f, f"{f}:{piece[2] + 1}-{piece[3]}",
                                         "".join(new[piece[2]:piece[3]]).strip().replace("\n", " ⏎ ")[:70], tuple(owners)))
    return found


def item_findings(project: Project, item: Item, runner: Runner = local_runner, final_roots: Callable | None = None) -> list[Finding] | None:
    """The findings for one item as the slicer cuts it (roots: code's, or `final_roots(item, split, start)` -> slice id -> files, D-208's
    recorded answers); None when the item has no proof file."""
    proof = proof_file(project, item)
    if proof is None:
        return None
    with tempfile.TemporaryDirectory(prefix="shared-") as tmp:
        start, ref = Path(tmp) / "start", Path(tmp) / "ref"
        project.make_workspace(item, start)
        project.make_workspace(item, ref)
        shutil.rmtree(ref / "sheet")
        project.build_stage(item.n, ref)
        split = plan_split(start, proof, item.id, item.title, ["sheet"])
        roots = final_roots(item, split, start) if final_roots else {s.id: s.write_roots for s in split.slices}
        for s in split.slices:
            (ref / "tests" / goals_test_name(s.id)).write_text(goals_text(proof, s.goals))
        return find_shared(start, ref, [(s.id, tuple(roots[s.id]), goals_test_name(s.id)) for s in split.slices], runner)


def class_table(findings: dict[str, list[Finding]]) -> dict[str, list[str]]:
    """class -> the items with at least one finding of it, sorted."""
    return {k: sorted({i for i, fs in findings.items() if any(f.kind == k for f in fs)}) for k in KINDS}


def record(findings: dict[str, list[Finding]]) -> dict:
    """The findings as the committed fixture holds them: per item its findings, and the table."""
    return {"table": class_table(findings), "items": {i: [asdict(f) for f in fs] for i, fs in findings.items()}}
