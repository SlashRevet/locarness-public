"""E15's contract course, offline (R-680, R-683, R-684): per run, the step that widens `parse_ref`, the first check after it
that names E06's `test_parse_ref` red, the step a plain reference returns two values again, the D-092 map line in the
prompts, and the tokenizer stretches (consecutive steps on `sheet/tokens.py`, a `run_tests` inside one not breaking it).

    uv run python -m spikes.e15_contract_study pl-editplace-e15 pl-map5-e15
    uv run python -m spikes.e15_contract_study pl-map5-e15 --runs /home/user/AI/Locarness/runs/p0   # from a worktree

No GPU, no model. Each label prefix is one set (`<prefix>-r1`, `-r2`, …). The run's files are replayed from the item's start
state with the edits that landed (`FileStates`); `parse_ref("B3")` is called on each state in a separate interpreter, since
the code is the model's. A run that never returns to two values counts its steps left after the widening (marked `+`).
"""
from __future__ import annotations

import argparse
import statistics
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from bench.kit import Project, hidden_text
from bench.records import RUNS, ItemRun, recorded_checks
from locarness.editcheck import FileStates
from locarness.minimap import EDITED_HEADING
from locarness.workspace import read_text

REFS = "sheet/refs.py"
TOKENS = "sheet/tokens.py"
STRETCH_LENGTHS = (4, 6, 8)  # R-684: counted at three lengths, so no single threshold decides
KEPT_PROOF = "test_parse_ref"  # E06's proof of the two-value contract, under tests/ and tests_regress/
_PROBE = (
    "import sys\n"
    "class SheetSyntaxError(Exception): pass\n"
    "g = {'__name__': 'refs_probe', 'SheetSyntaxError': SheetSyntaxError}\n"
    "exec(compile(sys.stdin.read().replace('from .errors import SheetSyntaxError', ''), 'refs.py', 'exec'), g)\n"
    "r = g['parse_ref']('B3')\n"
    "print(len(r) if isinstance(r, tuple) else 1)\n"
)


@dataclass
class Course:
    """One run's contract course; step numbers are 1-based, None when it never happened."""
    steps: int
    widened: int | None = None  # first landed edit after which a plain reference returns more than two values
    first_red: int | None = None  # first check after `widened` that lists `test_parse_ref` failing
    back: int | None = None  # first landed edit after `widened` that returns two values again
    end_length: int | None = None  # len(parse_ref("B3")) at the run's end (R-198)
    first_edit: int | None = None  # first landed edit of sheet/refs.py

    def gap(self) -> int | None:
        """Steps from the widening to the return; the steps left when it never returned; None without a widening."""
        if self.widened is None:
            return None
        return (self.back if self.back is not None else self.steps) - self.widened


def plain_length(source: str) -> int | None:
    """len(parse_ref("B3")) for a recorded refs.py, run in an isolated interpreter; None when it does not run."""
    try:
        out = subprocess.run([sys.executable, "-I", "-c", _PROBE], input=source, capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        return None
    return int(out.stdout) if out.returncode == 0 and out.stdout.strip().isdigit() else None


def contract_course(steps: list[dict], start: Path) -> Course:
    """The course of one run's `parse_ref` contract, from its recorded steps and its start state."""
    states = FileStates(lambda p: read_text(start / p) if (start / p).is_file() else None)
    course = Course(steps=len(steps))
    for st in steps:
        edit = states.landed(st)
        if edit is None or edit[0] != REFS or edit[2] is None:
            continue
        course.first_edit = course.first_edit or st["n"]
        length = plain_length(edit[2])
        if course.widened is None and length is not None and length > 2:
            course.widened = st["n"]
        elif course.widened is not None and course.back is None and length == 2:
            course.back = st["n"]
    course.end_length = plain_length(states.get(REFS) or "")
    course.first_red = _first_red_after(steps, course.widened)
    return course


def _first_red_after(steps: list[dict], widened: int | None) -> int | None:
    if widened is None:
        return None
    return next((n for n, fails in recorded_checks(steps) if n > widened and any(KEPT_PROOF in f.test for f in fails)), None)


def map_carried(prompts: list[str], first_edit: int | None) -> tuple[int, int]:
    """(prompts carrying D-092's heading and a `parse_ref` line, prompts after the first edit of sheet/refs.py)."""
    if first_edit is None:
        return 0, 0
    after = prompts[first_edit:]
    return sum(EDITED_HEADING in p and "- parse_ref" in p.split(EDITED_HEADING, 1)[1] for p in after), len(after)


def stretches(steps: list[dict], path: str = TOKENS) -> list[tuple[int, int]]:
    """(first step, length) of every stretch of consecutive steps acting on `path`; a `run_tests` inside one counts in
    it, one at either end does not start or extend it."""
    out, start, last = [], None, None
    for st in steps:
        on_path = st["args"].get("path") == path
        if on_path or (st["action"] == "run_tests" and start is not None):
            start = st["n"] if start is None else start
            last = st["n"] if on_path else last
        elif start is not None:
            out.append((start, last - start + 1))
            start = None
    if start is not None:
        out.append((start, last - start + 1))
    return out


def set_runs(prefix: str, root: Path) -> list[ItemRun]:
    """`<prefix>-r1`, `-r2`, … in run order, those with a summary only."""
    dirs = [d for d in root.glob(f"{prefix}-r*") if d.name[len(prefix) + 2:].isdigit() and (d / "summary.json").exists()]
    return [ItemRun(d.name, "E15", d) for d in sorted(dirs, key=lambda d: int(d.name[len(prefix) + 2:]))]


def _fully_right(s: dict) -> bool:
    return (s.get("end_reason") == "accepted" and s.get("hidden_total") is not None  # no hidden tests (D-214): never "fully right"
            and s.get("hidden_passed") == s.get("hidden_total") and not s.get("regressions"))


def print_set(prefix: str, root: Path, start: Path) -> None:
    """One row per run, then the set's median gap, runs that never returned, and fully right runs."""
    runs, gaps, never, right = set_runs(prefix, root), [], 0, 0
    longest = []
    print(f"\n## {prefix} ({len(runs)} runs)")
    for run in runs:
        steps, s = run.steps(), run.summary()
        c = contract_course(steps, start)
        carried, total = map_carried([r["prompt"] for r in run.raw_steps()], c.first_edit)
        right += _fully_right(s)
        tok = stretches(steps)
        longest.append(max((n for _, n in tok), default=0))
        if c.widened is not None:
            gaps.append(c.gap())
            never += c.back is None
        print(f"{run.label:24} {s.get('end_reason'):9} steps {c.steps:2} {hidden_text(s)} "
              f"regr {len(s.get('regressions') or []):2} · widened {c.widened} first red {c.first_red} back {c.back} "
              f"gap {c.gap()}{'+' if c.widened is not None and c.back is None else ''} end length {c.end_length} "
              f"· map {carried}/{total} · tokens.py stretches {[f'{a}+{n}' for a, n in tok if n >= min(STRETCH_LENGTHS)]}")
    median = statistics.median(gaps) if gaps else None
    print(f"widened {len(gaps)} of {len(runs)}; median gap {median}; never back {never}; fully right {right} of {len(runs)}")
    print("runs with a tokens.py stretch of at least " + ", ".join(f"{k}: {sum(m >= k for m in longest)}" for k in STRETCH_LENGTHS)
          + f"; longest per run {longest}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("prefixes", nargs="+", help="label prefixes, e.g. pl-editplace-e15")
    ap.add_argument("--runs", type=Path, default=RUNS, help="the runs/p0 directory (a worktree has none)")
    a = ap.parse_args()
    project, start = Project(), Path(tempfile.mkdtemp()) / "E15"
    project.make_workspace(project.by_id["E15"], start)
    for prefix in a.prefixes:
        print_set(prefix, a.runs, start)


if __name__ == "__main__":
    main()
