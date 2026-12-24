"""D-217 (R-890), where the measurement's files are: one folder, one place for each, so that a phase finds what an earlier one wrote and a person finds both.

    fill/<item>/...        what `spikes.goalq_fill` writes (replies, checks, filled.toml, result.json; the item's goals against the accepted change are in its result.json)
    fill.json              per item: did the fill end good, in how many turns            (shown in the table)
    reference.json         per item and goal: green or red on the accepted change         (step 3, kept apart: the confirm sheet never reads it)
    confirm-sheet.md       what the one who confirms reads
    confirm.json           his answers
    confirmed/<item>.toml  the record without the struck goals;  confirmed/<item>.rs  its goals file
    apply.json             per item: counts of the answers, the reference per confirmed goal, the verdict so far
    hand/goals_<item>.rs   the hand-written goals file, taken out of the workspace
    ws-<item>/             the clone the run is made in
    after/<item>.json      the run's facts, the hand-written goals on the result, the whole suite, and whether the item counts
    report.md              the table of every item and the count against the criterion
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Layout:
    root: Path

    @property
    def fill(self) -> Path:
        return self.root / "fill"

    @property
    def fill_json(self) -> Path:
        return self.root / "fill.json"

    @property
    def reference(self) -> Path:
        return self.root / "reference.json"

    @property
    def sheet(self) -> Path:
        return self.root / "confirm-sheet.md"

    @property
    def confirm(self) -> Path:
        return self.root / "confirm.json"

    @property
    def apply_json(self) -> Path:
        return self.root / "apply.json"

    @property
    def report(self) -> Path:
        return self.root / "report.md"

    def filled(self, item: str) -> Path:
        return self.fill / item / "filled.toml"

    def confirmed(self, item: str) -> Path:
        return self.root / "confirmed" / f"{item}.toml"

    def confirmed_rs(self, item: str) -> Path:
        return self.root / "confirmed" / f"{item}.rs"

    def hand_dir(self) -> Path:
        return self.root / "hand"

    def hand(self, item: str) -> Path:
        return self.hand_dir() / f"goals_{item}.rs"

    def ws(self, item: str) -> Path:
        return self.root / f"ws-{item}"

    def after(self, item: str) -> Path:
        return self.root / "after" / f"{item}.json"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def update_json(path: Path, key: str, value: object) -> None:
    """Set one key of a JSON object file (created when missing): the phases of one item do not overwrite the others'."""
    data = read_json(path) if path.exists() else {}
    data[key] = value
    write_json(path, data)


__all__ = ["Layout", "read_json", "update_json", "write_json"]
