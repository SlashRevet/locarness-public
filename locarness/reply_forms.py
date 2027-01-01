# domain: loop  (MAP-2: beside locarness/actions.py, whose schema and validate it wraps)
"""D-201 (R-658): the reply form of a step: how the prompt asks for a step, what the request forces, how a reply is read.

A form is a unit (D-047 a), chosen per run by `RunConfig.reply_form`:
- `json` (the default, today's behaviour byte for byte): the JSON reply line, `response_format` with the action schema
  (D-013), the reply parsed as JSON.
- `template` (MOD-6's amendment, R-601…R-603, measured R-642…R-656): the owner's labelled form for a server without
  constrained decoding (FreeToken): `NOTE:`, `ACTION:`, then one `<<<`/`>>>` block per argument; no `response_format`;
  labels read in any case but only for known names (R-656), so code after a `>>>` line never ends a block. D-210 (R-775): the step
  reader also takes three marker slips that have one reading (`read_step_block`): a block without its `<<<`, a block closed with
  `<<<`, and a block with no marker ended by the next label in capitals; none of them is `clean`, and a block that is never closed
  stays unreadable. The briefs' reader (`brief_writer.py`) keeps the strict `read_block`.

`read` gives the loop's step object `{"note", "call": {"action", "args"}}` or an error; `actions.validate` checks it
as before. `repair` is the message of D-201's repair turn.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Protocol

from .actions import Action, action_schema
from .llm import parse_json

JSON_RULE = ('Reply with exactly ONE JSON object: {"note": "<what you do and why, one or two sentences>", '
             '"call": {"action": "<name>", "args": {...}}}')

TEMPLATE_RULE = """Reply in exactly this form and nothing else:
NOTE: <what you do and why, one or two sentences>
ACTION: <name>
then one block for each argument of that action: the argument's name in capitals with a colon, then its value \
between a line `<<<` and a line `>>>`. Example for replace:
NOTE: The parser ignores the flag; pass it on.
ACTION: replace
PATH:
<<<
sheet/parser.py
>>>
OLD:
<<<
    return Ref(col, row)
>>>
NEW:
<<<
    return Ref(col, row, col_abs, row_abs)
>>>
An action without arguments has no blocks. A block's text is taken exactly as written: no quotes, no escaping."""

JSON_CLOSING = "Return the next action as one JSON object."  # the user message's last line, unchanged (R-668)
TEMPLATE_CLOSING = "Return the next step in the form above."
JSON_CONTINUE = "Continue: return the next step as one JSON object, as asked."  # D-215: the line the probes sent (runs/r803), R-807
TEMPLATE_CONTINUE = "Continue: return the next step in the form above, as asked."

REPAIR = ("Your reply could not be read as one step: {error}. Reply again with the whole step in the form: NOTE:, then "
          "ACTION:, then every argument of that action as its name in capitals with a colon, a line `<<<`, the value, "
          "and a line `>>>`.")

_FENCE = re.compile(r"^```[\w-]*\n(.*)\n```$", re.S)
_CAPS_LABEL = re.compile(r"^([A-Z][A-Z_]*):(.*)$")

Label = Callable[[str], "tuple[str, str] | None"]  # a line -> (LABEL in capitals, the text after the colon), or None


class ReplyForm(Protocol):
    name: str
    unreadable: str  # how the loop names a reply that does not read (the history shows it to the model)

    def rule(self) -> str: ...
    def closing(self) -> str: ...  # R-668: the user message's last line names the same form as the system message
    def continue_line(self) -> str: ...  # D-215: the user line of a continue turn (step_turns.py)
    def schema(self, actions: list[Action], *, note_max_length: int = 350) -> dict | None: ...
    def read(self, text: str, actions: list[Action]) -> tuple[Any | None, str | None]: ...
    def repair(self, error: str) -> str: ...


class JsonForm:
    """Today's step: constrained JSON (D-013)."""

    name = "json"
    unreadable = "invalid JSON"  # today's wording, unchanged

    def rule(self) -> str:
        return JSON_RULE

    def closing(self) -> str:
        return JSON_CLOSING

    def continue_line(self) -> str:
        return JSON_CONTINUE

    def schema(self, actions: list[Action], *, note_max_length: int = 350) -> dict | None:
        return action_schema(actions, note_max_length=note_max_length)

    def read(self, text: str, actions: list[Action]) -> tuple[Any | None, str | None]:
        return parse_json(text)

    def repair(self, error: str) -> str:
        return f"Your reply could not be read as one step: {error}. Reply again with exactly one JSON object as asked."


class TemplateForm:
    """The owner's labelled form without `response_format` (R-602, R-656)."""

    name = "template"
    unreadable = "unreadable reply"

    def rule(self) -> str:
        return TEMPLATE_RULE

    def closing(self) -> str:
        return TEMPLATE_CLOSING

    def continue_line(self) -> str:
        return TEMPLATE_CONTINUE

    def schema(self, actions: list[Action], *, note_max_length: int = 350) -> dict | None:
        return None

    def read(self, text: str, actions: list[Action]) -> tuple[Any | None, str | None]:
        data, _clean = read_labelled(text, actions, known_label(actions))
        return (data, None) if data is not None else (None, "no ACTION: line")

    def repair(self, error: str) -> str:
        return REPAIR.format(error=error)


FORMS: dict[str, ReplyForm] = {f.name: f for f in (JsonForm(), TemplateForm())}


def reply_form(name: str) -> ReplyForm:
    """The form a run names; an unknown name fails before any call (D-201)."""
    if name not in FORMS:
        raise ValueError(f"unknown reply_form {name!r}: {', '.join(FORMS)}")
    return FORMS[name]


# -- the labelled form's reader (measured in spikes/freetoken_parse.py, R-643…R-656) ------------------------------------
def caps_label(line: str) -> tuple[str, str] | None:
    """The strict reading: a capital name and a colon at the start of the line."""
    m = _CAPS_LABEL.match(line)
    return (m.group(1), m.group(2)) if m else None


def known_label(actions: list[Action]) -> Label:
    """R-656: NOTE, ACTION or an offered argument's name, in any case; nothing else is a label."""
    names = {"NOTE", "ACTION"} | {k.upper() for a in actions for k in a.args}
    pattern = re.compile(r"^(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r"):(.*)$", re.I)

    def label(line: str) -> tuple[str, str] | None:
        m = pattern.match(line)
        return (m.group(1).upper(), m.group(2)) if m else None
    return label


def unfence(text: str) -> tuple[str, bool]:
    """The reply without one code fence around all of it; True when nothing had to be removed."""
    t = text.strip()
    m = _FENCE.match(t)
    return (m.group(1), False) if m else (t, True)


def read_block(lines: list[str], i: int, label: Label) -> tuple[str, int] | None:
    """The block opening at `lines[i]` (`<<<`): its text and the index after its closing `>>>`.

    A `>>>` line closes the block only when the next non-empty line is a label or the reply ends, so a `>>>` inside
    code (a doctest) stays text."""
    if i >= len(lines) or lines[i].strip() != "<<<":
        return None
    for j in range(i + 1, len(lines)):
        if lines[j].rstrip() != ">>>":
            continue
        rest = [x for x in lines[j + 1:] if x.strip()]
        if not rest or label(rest[0]):
            return "\n".join(lines[i + 1:j]), j + 1
    return None


def _capital_label(line: str, label: Label) -> bool:
    """A label in capitals and nothing else on its line (`NEW:`): the one thing that ends a block that has no marker (D-210 T3)."""
    found = label(line)
    return found is not None and not found[1].strip() and line.startswith(found[0] + ":")


def read_step_block(lines: list[str], i: int, label: Label) -> tuple[str, int, bool] | None:
    """The block of a step's argument after its label (nothing behind the colon): (its text, the index after it, whether a slip had
    to be taken). The strict form is `<<<`, text, `>>>`, the `>>>` closing only before a label or the reply's end (R-656). D-210:
    T1, no `<<<`: the first line that is no label starts the text, unless a `<<<` that closes nothing
    follows in it (a misplaced opener: R-777); T2, a `<<<` line after the first line closes like `>>>` under the
    same condition; T3, a block with no `<<<` that has met no closer ends at a line that is a label in capitals alone. A block that
    is opened or started and never closed is None: a reply that broke off is not read."""
    if i >= len(lines):
        return None
    opener = lines[i].strip() == "<<<"
    if not opener and label(lines[i]):
        return None
    start = i + 1 if opener else i
    for j in range(start, len(lines)):
        if not opener and j > start and _capital_label(lines[j], label):
            return "\n".join(lines[start:j]), j, True
        closer = lines[j].rstrip()
        if closer == ">>>" or (closer == "<<<" and j > start):
            rest = [x for x in lines[j + 1:] if x.strip()]
            if not rest or label(rest[0]):
                return "\n".join(lines[start:j]), j + 1, not opener or closer == "<<<"
            if closer == "<<<" and not opener:
                return None  # a block that was never opened meets an opening marker that closes nothing: a misplaced marker, not read (R-777)
    return None


def read_labelled(text: str, actions: list[Action], label: Label = caps_label) -> tuple[dict | None, bool]:
    """The labelled reply as the loop's step object, and whether it was the form and nothing else (`clean`; a reply read through any
    of D-210's tolerances is not)."""
    body, clean = unfence(text)
    lines = body.split("\n")
    fields: dict[str, str] = {}
    i = 0
    while i < len(lines):
        found = label(lines[i])
        if not found:
            clean = clean and not lines[i].strip()
            i += 1
            continue
        name, inline = found[0], found[1].strip()
        if name == "ACTION" and "ACTION" in fields:
            return _step(fields, actions), False  # one action per step: the first is read, the rest is extra text
        block = None if inline else read_step_block(lines, i + 1, label)
        if block is not None:
            fields[name], i, slip = block
            clean = clean and not slip
        elif inline:
            clean = clean and name in ("NOTE", "ACTION")  # an argument's value belongs in a block
            fields[name], i = inline, i + 1
        else:
            clean, i = False, i + 1  # a label with neither a value nor a block gives nothing, never an empty string
    step = _step(fields, actions)
    return step, clean and step is not None


def _step(fields: dict[str, str], actions: list[Action]) -> dict | None:
    """The read labels as the loop's step object; None without an ACTION."""
    fields = dict(fields)
    if "ACTION" not in fields:
        return None
    name = fields.pop("ACTION")
    note = fields.pop("NOTE", "")
    spec = next((a.args for a in actions if a.name == name), {})
    args = {k: _typed(fields[k.upper()], spec[k]) for k in spec if k.upper() in fields}
    return {"note": note, "call": {"action": name, "args": args}}


def _typed(value: str, kind: str) -> object:
    """A block's text as the argument's declared type; text that does not convert stays text (validate reports it)."""
    if kind == "integer" and value.strip().lstrip("-").isdigit():
        return int(value)
    if kind == "boolean" and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    return value


__all__ = ["FORMS", "JSON_CLOSING", "JSON_RULE", "TEMPLATE_CLOSING", "REPAIR", "TEMPLATE_RULE", "JsonForm", "ReplyForm", "TemplateForm", "caps_label",
           "known_label", "read_block", "read_labelled", "read_step_block", "reply_form", "unfence"]
