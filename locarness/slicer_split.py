"""D-203: a split as the TOML `bench/slices.py::load_slices` and `spikes/p0/split.py::load_split` read, written and read back.

The generated file carries R-706's limit in a header comment: code writes no slice acceptance test, so each `visible` is a
name taken from the hand cut (or the parent's own test). D-209: an item without a hand cut gets, per slice, a `visible` named
`test_<slice id>_goals.py`, a file the runner writes (`bench/slices.py`) from the slice's share of the item's goals; the header
then says so, and a comment above each `[[sub]]` says which kind its test is. Library only: text in, text out.
"""
from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass

from .slicer import SliceSpec, Split

LIMIT = """# THE FIRST FORM'S LIMIT (R-706): code writes no slice acceptance test. Each `visible` below is the hand cut's name for the
# slice sharing the most goals (else the most files), or the parent's own test when none shares any. `spikes.p0.split
# --check` runs each slice's visible test red on the start state and green on the reference; it says nothing about the cut (R-708).
"""

HEADER = """# {parent} cut by code (D-203, first form; R-706, R-707): locarness/slicer.py from the proof file's goals and the start
# state, no model call. The hand cut it is compared with is splits/{parent}.toml (never edited).
""" + LIMIT + """parent = "{parent}"
"""

LIMIT_GOALS = """# THE ACCEPTANCE TESTS (D-209; R-706's limit for the part no hand wrote): code writes no test from nothing. A `visible` named
# test_<slice id>_goals.py is not a file of the repository: the runner writes it as the slice's own share of the item's proof
# file, its goals, and the LAST slice also gets the item's own test. A `visible` naming a file under splits/tests/ is hand-written.
# The comment above each [[sub]] says which kind its test is. Neither kind says anything about the cut (R-708).
"""

HEADER_GOALS = """# {parent} cut by code (D-203; D-209): locarness/slicer.py from the proof file's goals and the start state, no model call
# and no hand cut.
""" + LIMIT_GOALS + """parent = "{parent}"
"""


def goals_test_name(slice_id: str) -> str:
    """D-209: the file a slice's goals test is written to under tests/, and the `visible` that names it."""
    return f"test_{slice_id.lower()}_goals.py"


def uses_goals_tests(visible: dict[str, str]) -> bool:
    """Whether any slice's `visible` (slice id -> name) is the name of its goals test."""
    return any(name == goals_test_name(i) for i, name in visible.items())


def limit_text(visible: dict[str, str]) -> str:
    """The header's limit sentence for these `visible` names: R-706's when a hand cut or the parent's test named them, D-209's when a
    slice's goals are its test."""
    return LIMIT_GOALS if uses_goals_tests(visible) else LIMIT


def split_notes(visible: dict[str, str]) -> dict[str, str] | None:
    """The comment line above each `[[sub]]` saying which kind its test is; None for a split with no goals test (its file is as
    it was before D-209). The last slice also gets the item's own test."""
    if not uses_goals_tests(visible):
        return None
    last = list(visible)[-1]
    return {i: (f"# {i}: its test is the slice's goals, tests/{name}, written by the runner"
                + (", and the item's own test beside it (the last slice)" if i == last else "") if name == goals_test_name(i)
                else f"# {i}: its test is the named file {name}, hand-written under splits/tests/ or the item's own")
            for i, name in visible.items()}


@dataclass(frozen=True)
class Record:
    """One `[[sub]]` of a split file, as either reader sees it."""
    id: str
    title: str
    visible: str
    request: str
    write_roots: tuple[str, ...]
    goals: tuple[str, ...]
    background: str


def request_text(s: SliceSpec) -> str:
    """The write roots, then the goals' own sentences (the proof methods' docstrings): nothing is written by a model."""
    return "\n".join([head_line(s.write_roots), *(f"- {x}" for x in s.sentences if x)])


def head_line(write_roots: tuple[str, ...]) -> str:
    names = [f"`{r}`" for r in write_roots]
    if not names:
        return "The goals of this slice reach no file of the start state."
    if len(names) == 1:
        return f"Change only {names[0]}."
    return "Change " + ", ".join(names[:-1]) + f" and {names[-1]}."


def background_text(s: SliceSpec) -> str:
    parts = []
    if s.kept:
        parts.append("Kept contracts (defined outside this slice's write roots, called from inside them):\n" + "\n".join(k.line for k in s.kept))
    if s.paths:
        parts.append("Where the goals' checked values are made (code facts):\n" + "\n".join(f"- {p}" for p in s.paths))
    return "\n".join(parts)


def render(split: Split, visible: dict[str, str]) -> str:
    """The split as TOML text; `visible` maps a slice id to its test name (in the slices' order)."""
    header = (HEADER_GOALS if uses_goals_tests(visible) else HEADER).format(parent=split.parent)
    return render_records(header, [
        Record(s.id, s.title, visible[s.id], request_text(s), s.write_roots, s.goals, background_text(s)) for s in split.slices],
        split_notes({s.id: visible[s.id] for s in split.slices}))


def render_records(header: str, records: list[Record], notes: dict[str, str] | None = None) -> str:
    """A split file: `header` (comments and the `parent = ...` line), then one `[[sub]]` per record, a comment line above it when
    `notes` has one for the record. A record's `background` is left out when empty."""
    out = [header]
    for r in records:
        out += ([notes[r.id]] if notes and r.id in notes else []) + ["[[sub]]", f"id = {json.dumps(r.id)}", f"title = {json.dumps(r.title)}", f"visible = {json.dumps(r.visible)}",
                f"write_roots = {json.dumps(list(r.write_roots))}", f"goals = {json.dumps(list(r.goals))}",
                f"request = {_block(r.request)}"]
        if r.background:
            out.append(f"background = {_block(r.background)}")
        out.append("")
    return "\n".join(out)


def _block(text: str) -> str:
    return '"""\n' + text.replace("\\", "\\\\").replace('"""', '""\\"') + '\n"""'


def read_records(text: str) -> tuple[str, list[Record]]:
    """The parent id and the slices of a split file; `goals` and `write_roots` are empty where the file has none."""
    data = tomllib.loads(text)
    return data["parent"], [Record(s["id"], s["title"], s["visible"], s["request"].strip(), tuple(s.get("write_roots", ())),
                                   tuple(s.get("goals", ())), s.get("background", "").strip()) for s in data["sub"]]


_NAMED = re.compile(r"^(?:Change only|Change|Create) ((?:`[^`]+`(?:, | and )?)+)")


def request_files(request: str) -> tuple[str, ...]:
    """The files a hand-cut request says it changes or creates: the backticked paths right after its opening verb. How a
    hand cut with no `write_roots` (E09) states its roots; fixed in EXPERIMENTS before the slicer existed."""
    m = _NAMED.match(request.strip())
    return tuple(p for p in re.findall(r"`([^`]+)`", m.group(1)) if re.fullmatch(r"[\w/]+\.py", p)) if m else ()
