"""READ-1: read failed runs in full (owner 2026-10-05: "CHECK THE RESULTS IN FULL").

Scores say THAT an item failed; the step log says WHY. This prints the whole step trace of every
failed item run, one line per step, so a cause can be read and recorded in the experiment's
"why it failed" table instead of guessed from numbers.

    uv run python -m spikes.p0.trace t1            # every failed item run of t1-r*
    uv run python -m spikes.p0.trace c-smoke4k-r3  # one exact run label
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from spikes.p0.run import RUNS

# Every test-suite verdict in a result, not just the first line's: "exit 1", "tests_model/: exit 1" (spike),
# "model tests `python3 -m unittest …`: exit 1" (product loop hooks).
_EXIT = re.compile(r"^(?:[\w/]+: |[\w ]+ `[^`\n]*`: )?exit -?\d+$", re.M)
# Guard and phase notices the harness appends to a result (LOOP-1/2/3, TEST-1).
_NOTICE = re.compile(r"^(LOOP: .*|You have edited \d+ times.*|Tests after this edit.*|TEST-1: .*)$", re.M)


def run_dirs(prefix: str) -> list[Path]:
    """An exact run label, or all repeated runs `<prefix>-r*`."""
    exact = RUNS / prefix
    if (exact / "summary.json").is_file():
        return [exact]
    return sorted(p.parent for p in RUNS.glob(f"{prefix}-r*/summary.json"))


def failed_runs(prefix: str) -> list[tuple[Path, str, dict]]:
    """(run dir, item, summary entry) for every item run not accepted or with failing hidden tests."""
    out = []
    for run in run_dirs(prefix):
        for item, x in sorted(json.loads((run / "summary.json").read_text())["items"].items()):
            if x["end_reason"] != "accepted" or x["hidden_passed"] < x["hidden_total"]:
                out.append((run, item, x))
    return out


def load_steps(run: Path, item: str) -> list[dict]:
    return [json.loads(line) for line in (run / f"{item}.jsonl").read_text().splitlines() if line.strip()]


def format_step(s: dict) -> str:
    """One line: step, phase, action and its file, the result's first line, then any notices."""
    result = s.get("result", "")
    first = result.split("\n", 1)[0][:90]
    exits = _EXIT.findall(result)
    if len(exits) > 1:
        first = " ; ".join(exits)
    notices = [n[:60] for n in _NOTICE.findall(result) if not first.startswith(n[:60])]
    path = s.get("args", {}).get("path", "")
    phase = f"[{s['phase']}] " if s.get("phase") else ""
    flag = "" if s.get("valid", True) else " INVALID"
    what = " ".join(x for x in (s.get("action") or "-", path) if x)
    line = f"{s.get('n', '?'):>3} {phase}{what}{flag} | {first}"
    return line + ("".join(f"\n      ! {n}" for n in notices) if notices else "")


def format_trace(run: Path, item: str, x: dict) -> str:
    head = (f"=== {run.name} {item}: {x['end_reason']}, hidden {x['hidden_passed']}/{x['hidden_total']}, "
            f"{x.get('steps', '?')} steps, {x.get('seconds', '?')} s")
    return "\n".join([head] + [format_step(s) for s in load_steps(run, item)])


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    failed = failed_runs(sys.argv[1])
    for run, item, x in failed:
        print(format_trace(run, item, x) + "\n")
    print(f"{len(failed)} failed item runs")


if __name__ == "__main__":
    main()
