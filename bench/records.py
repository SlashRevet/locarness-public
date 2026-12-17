"""The recorded benchmark runs, read back (R-115): which labels exist in what order, and each item run's steps.

The runner's layout (`bench/runner.py`): runs/p0/<label>/summary.json, <item>.jsonl (the steps as the harness saw them),
<item>-work/store.db (the same steps with the model's raw `output` and the `prompt` it saw). Offline studies read runs
through here instead of each walking the directories itself. `noop_episodes` is R-099's unit: from a "nothing changed"
answer (NOOP-1, D-054) to the next edit that landed. `read_loops` is R-067's unit (three or more identical reads in a row);
`edit_place_episodes` is R-133's (one failing test red at the same raise site over consecutive checks while the edits landed
elsewhere), both read from the recorded `<item>.jsonl` steps (R-193).
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from locarness.editcheck import LANDED
from locarness.noop import PREFIX as NOOP
from locarness.run_types import EDITS
from locarness.store import stored_step

RUNS = Path(__file__).resolve().parent.parent / "runs" / "p0"
READS = ("read_file", "read_part")
_RAN_LINE = re.compile(r"^\d+ tests? ran", re.M)  # a check's digest (`testreport.digest`), in run_tests or LOOP-2b's result
# a digest failure line: status, name (a subtest's params included), the test's dotted id without the method
_FAIL_LINE = re.compile(r"^- (FAIL|ERROR) (.*?) \(([\w.]+)\)")
_SITE = re.compile(r" at ([\w./-]+\.py):\d+")  # the raise site `testreport._cause` appends


@dataclass(frozen=True)
class ItemRun:
    label: str
    item: str
    dir: Path  # runs/p0/<label>

    def steps(self) -> list[dict]:
        """The `<item>.jsonl` steps: n, action, args, result (what the harness recorded)."""
        text = (self.dir / f"{self.item}.jsonl").read_text()
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def raw_steps(self) -> list[sqlite3.Row]:
        """The store's steps in order: the model's raw `output` (note and call), the `prompt`, the `result`."""
        db = sqlite3.connect(self.dir / f"{self.item}-work" / "store.db")
        db.row_factory = sqlite3.Row
        try:
            return db.execute("SELECT * FROM steps ORDER BY rowid").fetchall()
        finally:
            db.close()

    def summary(self) -> dict:
        return json.loads((self.dir / "summary.json").read_text())["items"].get(self.item, {})


@dataclass
class NoopEpisode:
    """From the first "nothing changed" to the next edit that landed (or the run's end)."""
    start: int  # step number (1-based) of the first no-op
    noops: list[int] = field(default_factory=list)  # every no-op step in the episode
    resends: int = 0  # no-op steps whose call equals the previous no-op's call exactly
    between: list[str] = field(default_factory=list)  # the other actions inside the episode, in order
    broken_by: tuple[int, str] | None = None  # (step, action) of the edit that landed, None if the run ended first


def step_call(row) -> tuple[str, dict]:
    """The model's (note, call) of a stored step (D-201: either reply form, `store.stored_step`); ("", {}) when it holds none."""
    data = stored_step(row) or {}
    return str(data.get("note", "")), data.get("call", {}) or {}


def noop_episodes(rows: list) -> list[NoopEpisode]:
    """R-099: the no-op episodes of one run's raw steps (`ItemRun.raw_steps()`), in order."""
    out: list[NoopEpisode] = []
    open_: NoopEpisode | None = None
    last_call = None
    for n, row in enumerate(rows, start=1):
        result, call = row["result"] or "", step_call(row)[1]
        if result.startswith(NOOP):
            if open_ is None:
                open_, last_call = NoopEpisode(n), None
                out.append(open_)
            open_.resends += call == last_call
            open_.noops.append(n)
            last_call = call
        elif open_ is not None and result.startswith(LANDED):
            open_.broken_by, open_ = (n, row["action"]), None
        elif open_ is not None:
            open_.between.append(row["action"])
    return out


@dataclass(frozen=True)
class ReadLoop:
    """R-067: `length` consecutive steps reading the same thing, from step `start` (1-based, as `n`)."""
    start: int
    length: int
    action: str
    args: dict


def read_loops(steps: list[dict], min_len: int = 3) -> list[ReadLoop]:
    """R-067's read loops of one run's recorded steps (`ItemRun.steps()`): `min_len` or more `read_file`/`read_part` steps
    in a row with identical arguments. Any other step between two reads ends the run of reads."""
    out, run = [], []
    for st in steps + [{"n": None, "action": None, "args": None}]:
        if run and st["action"] == run[0]["action"] and st["args"] == run[0]["args"]:
            run.append(st)
            continue
        if len(run) >= min_len:
            out.append(ReadLoop(run[0]["n"], len(run), run[0]["action"], run[0]["args"]))
        run = [st] if st["action"] in READS else []
    return out


@dataclass(frozen=True)
class RecordedFailure:
    """One failing test as a recorded digest line shows it."""
    test: str  # the dotted id with the method (and a subtest's params)
    site: str  # the raise site's path, "" when the line has none (an import error)
    assertion: bool  # the site is the test's own file: the test's assertion failed, nothing was raised in the code


def recorded_checks(steps: list[dict]) -> list[tuple[int, list[RecordedFailure]]]:
    """(step, failures) for every step whose recorded result holds a check's digest, in order. Only the listed lines are
    seen: the digest lists at most `testreport.MAX_LISTED` failures."""
    out = []
    for st in steps:
        result = str(st.get("result", ""))
        if (ran := _RAN_LINE.search(result)) is None:
            continue
        out.append((st["n"], [_failure(m, line) for line in result[ran.end():].splitlines() if (m := _FAIL_LINE.match(line))]))
    return out


def _failure(m: re.Match, line: str) -> RecordedFailure:
    head = line.split(" · called from ", 1)[0]
    sites = _SITE.findall(head)
    test_file = m.group(3).rsplit(".", 1)[0].replace(".", "/") + ".py"
    return RecordedFailure(f"{m.group(3)}.{m.group(2)}", sites[-1] if sites else "", bool(sites) and sites[-1] == test_file)


@dataclass
class EditPlaceEpisode:
    """R-133: a failing test red at one raise site over consecutive checks while every edit between them landed elsewhere."""
    test: str
    site: str
    assertion: bool
    checks: list[int] = field(default_factory=list)  # the check steps, the first one included
    landed_in: list[str] = field(default_factory=list)  # the paths the landed edits in between touched, first touch order


def edit_place_episodes(steps: list[dict]) -> list[EditPlaceEpisode]:
    """R-133's episodes of one run's recorded steps: between two consecutive checks at least one edit landed, none of them
    in the file where a test failing at both checks was raised; consecutive such pairs for the same test and site are one
    episode. An edit step whose result carries LOOP-2b's check landed before that check."""
    checks, out, open_ = recorded_checks(steps), [], {}
    for (prev, before), (now, after) in zip(checks, checks[1:]):
        edited = list(dict.fromkeys(st["args"].get("path", "") for st in steps if prev < st["n"] <= now
                                    and st["action"] in EDITS and str(st.get("result", "")).startswith(LANDED)))
        was = {(f.test, f.site) for f in before if f.site}
        still = {}
        for f in after:
            key = (f.test, f.site)
            if key in was and edited and f.site not in edited:
                ep = open_.get(key) or EditPlaceEpisode(f.test, f.site, f.assertion, [prev])
                if key not in open_:
                    out.append(ep)
                ep.checks.append(now)
                ep.landed_in += [p for p in edited if p not in ep.landed_in]
                still[key] = ep
        open_ = still
    return out


def labels_since(since: str, until: str | None = None, root: Path = RUNS) -> list[Path]:
    """Product-loop labels in the order they finished (summary.json written), from `since` through `until`."""
    done = sorted((d for d in root.iterdir() if (d / "summary.json").exists()), key=lambda d: (d / "summary.json").stat().st_mtime)
    names = [d.name for d in done]
    span = done[names.index(since): names.index(until) + 1 if until else None]
    return [d for d in span if json.loads((d / "summary.json").read_text()).get("config", {}).get("loop") == "product"]


def item_runs(labels: list[Path], attempts: bool = False) -> Iterator[ItemRun]:
    """Every item run of the labels, in label order, items sorted. An earlier attempt of a restarted item (D-105:
    `<item>-a<n>.jsonl`, `<item>-a<n>-work/`) is left out unless `attempts`: no study mixes two attempts' steps."""
    for d in labels:
        for jl in sorted(d.glob("E*.jsonl")):
            if attempts or "-a" not in jl.stem:
                yield ItemRun(d.name, jl.stem, d)


__all__ = ["NOOP", "READS", "step_call", "RUNS", "ItemRun", "NoopEpisode", "ReadLoop", "RecordedFailure", "EditPlaceEpisode",
           "item_runs", "labels_since", "noop_episodes", "read_loops", "recorded_checks", "edit_place_episodes"]
