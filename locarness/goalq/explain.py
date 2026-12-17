"""D-217, a compiler's error back to what the model wrote (R-880).

The model writes JSON; the compiler reads a rendered file whose line numbers the model has never seen (L2's one misplaced parenthesis came back unchanged
because the repair message pointed at line 98 of a file it did not write). Code knows which rendered line came from which goal and field (`Rendered.tags`),
so an error goes back as: the goal's id, the field (`steps[2]`, `call`, `expect[1].equals`, `uses[0]`), that field's own text as the model wrote it, the
compiler's message without the file's line numbers and gutters, and the exact text the compiler underlined. Grouped by goal, at most the first two errors of a
goal. An error on a line the template wrote goes back as it is, marked as ours: that is a defect of the harness, returned beside the problems to be reported.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .question import Question, QuestionFile
from .render import Rendered

MAX_PER_GOAL = 2
FIELD_CHARS = 500  # a field's own text is shown whole up to this; a longer one is cut and says so

_ERROR = re.compile(r"^error(?:\[(E\d+)\])?: (.*)$")
_AT = re.compile(r"^\s*--> (.+?):(\d+):(\d+)\s*$")
_CARETS = re.compile(r"^\s+\|[^\^\d]*(\^+)\s?(.*)$")  # a gutter line (no line number) with a run of carets
_DASHES = re.compile(r"^\s+\|[^\-\^\d]*(-+)\s(\S.*)$")  # a secondary label: a run of dashes and its text, under the source line before it
_SOURCE = re.compile(r"^\s*(\d+) \|")


@dataclass(frozen=True)
class Error:
    """One error of the compiler: its message, the line and column it points at in a file, the width of what it underlines and its label and help lines."""
    code: str
    message: str
    file: str = ""
    line: int = 0
    col: int = 0
    width: int = 0
    label: str = ""
    help: tuple[str, ...] = ()
    lines: tuple[int, ...] = ()  # the source lines of the file the error's snippet shows
    notes: tuple[tuple[int, str], ...] = ()  # (source line, label) of the secondary labels ("missing open `(` for this delimiter")


def rust_errors_of(output: str) -> list[Error]:
    """The error blocks of a cargo build's output (a block runs from its `error` line to the blank line or the next top-level `warning` or `error`)."""
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in output.splitlines():
        if (m := _ERROR.match(line)) and "could not compile" not in line:
            current = [line]
            blocks.append(current)
        elif current is not None and line.strip() and not re.match(r"^(warning|error)\b", line):
            current.append(line)
        else:
            current = None
    return [e for b in blocks if (e := _rust_error(b))]


def _rust_error(block: list[str]) -> Error | None:
    head = _ERROR.match(block[0])
    if not head:
        return None
    loc = next((m for l in block if (m := _AT.match(l))), None)
    caret = next((m for l in block[1:] if (m := _CARETS.match(l))), None)
    helps = tuple(l.split("help:", 1)[1].strip() for l in block if "help:" in l)[:2]
    shown, notes, at = [], [], 0
    for l in block:
        if m := _SOURCE.match(l):
            at = int(m.group(1))
            shown.append(at)
        elif at and (m := _DASHES.match(l)):
            notes.append((at, m.group(2).strip()))
    return Error(head.group(1) or "", head.group(2), loc.group(1) if loc else "", int(loc.group(2)) if loc else 0, int(loc.group(3)) if loc else 0,
                 len(caret.group(1)) if caret else 0, caret.group(2).strip() if caret else "", helps, tuple(shown), tuple(notes))


def python_errors_of(output: str) -> list[Error]:
    """The interpreter's errors that stop a file from loading: the last frame of the file's own (a `test_goals` module) and the error's last line."""
    errors, frame = [], None
    for line in output.splitlines():
        if m := re.match(r'^\s*File "(.+?)", line (\d+)', line):
            if "goals" in m.group(1).rsplit("/", 1)[-1]:
                frame = (m.group(1), int(m.group(2)))
        elif frame and (m := re.match(r"^(\w*(?:Error|Exception)\w*): (.*)$", line)):
            errors.append(Error(m.group(1), m.group(2), frame[0], frame[1], 0, 0, ""))
            frame = None
    return errors


def _field_text(q: Question | None, qf: QuestionFile, field: str, col: int, tag_parts) -> tuple[str, str]:
    """(the field's name as the model knows it, its text as the model wrote it); an expectation is told apart by the column when the compiler gave one."""
    if field.startswith("uses"):
        return field, qf.uses[int(field[5:-1])]
    assert q is not None
    if field == "call":
        return field, q.call
    if field.startswith("steps"):
        return field, q.steps[int(field[6:-1])]
    e = q.expect[int(field[7:-1])]
    part = next((n for a, b, n in tag_parts if a <= col - 1 < b), "") if col else ""
    if part:
        return f"{field}.{part}", getattr(e, part)
    return field, f"actual: {e.actual}  equals: {e.equals}" + (f"  msg: {e.msg}" if e.msg.strip() else "")


def _cut(text: str, limit: int = FIELD_CHARS) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[:limit].rstrip() + f" [cut: {len(text) - limit} more characters]"


def _say(e: Error, span: str, also: list[str], elsewhere: bool) -> str:
    what = e.message + (f": {e.label}" if e.label and e.label not in e.message else "")
    head = f"error{f'[{e.code}]' if e.code and e.code.startswith('E0') else ''}: {what}"
    where = " (the compiler points at this field as the place it means)" if elsewhere else (f" (the compiler underlined `{span}`)" if span else "")
    return head + where + "".join(f"\n      also: {a}" for a in also[:2]) + "".join(f"\n      help: {h}" for h in e.help)


def _also(e: Error, rendered: Rendered, lines: list[str], skip: int) -> list[str]:
    """The compiler's secondary labels that fall on a line of the reply's own fields, with that line's text: `source: Some("").into()),` — missing open `(`."""
    out = []
    for n, label in e.notes:
        tag = rendered.tags[n - 1] if 0 < n <= len(rendered.tags) else None
        if n != skip and tag is not None and tag.field and 0 < n <= len(lines):
            out.append(f"`{lines[n - 1].strip()[:100]}` — {label}")
    return out


def explain(errors: list[Error], rendered: Rendered, qf: QuestionFile) -> tuple[list[str], list[str]]:
    """(the problems, the harness defects): one problem per goal (the `uses` of the reply first), each field with its own text and the compiler's message; an error
    that maps to no field of the reply is returned as it is, marked as ours, and listed as a defect. An error the compiler places on a line the template wrote (a
    stray `)` is found at the test's closing brace) is placed on the first field its snippet shows instead."""
    lines = rendered.text.split("\n")
    tag_at = lambda n: rendered.tags[n - 1] if 0 < n <= len(rendered.tags) else None
    by_goal: dict[str, list[tuple[str, str, Error, str, list[str], bool]]] = {}
    defects: list[str] = []
    others: list[str] = []
    for e in errors:
        if e.file and "goals" not in e.file.rsplit("/", 1)[-1]:  # an error of the project's own file, not of the reply's
            others.append(f"error: {e.message} ({e.file}:{e.line})")
            continue
        tag, line, elsewhere = tag_at(e.line), e.line, False
        if tag is None or not tag.field:
            other = next(((n, t) for n in e.lines if n != e.line and (t := tag_at(n)) is not None and t.field), None)
            if other is None:
                defects.append(f"{e.code}: {e.message} (line {e.line}: {lines[e.line - 1].strip()[:100] if 0 < e.line <= len(lines) else '?'})")
                continue
            (line, tag), elsewhere = other, True
        q = next((x for x in qf.questions if x.id == tag.goal), None)
        col = 0 if elsewhere else e.col
        field, text = _field_text(q, qf, tag.field, col, tag.parts)
        span = lines[line - 1][col - 1:col - 1 + e.width].strip() if col and e.width else ""
        by_goal.setdefault(tag.goal, []).append((field, text, e, span, _also(e, rendered, lines, line), elsewhere))
    problems = [_goal_problem(gid, items) for gid, items in by_goal.items()]
    ours = [f"in the file's own text, not in your reply (a defect of the harness, not yours): error: {d}" for d in defects]
    return problems + ours + others, defects


def _goal_problem(gid: str, items: list) -> str:
    head = f"goal {gid}:" if gid else "the reply's `uses`:"
    shown = items[:MAX_PER_GOAL]
    body = "\n".join(f"  `{field}` is: {_cut(text)}\n    {_say(e, span, also, elsewhere)}" for field, text, e, span, also, elsewhere in shown)
    more = f"\n  ({len(items) - len(shown)} more errors in this goal not shown)" if len(items) > len(shown) else ""
    return f"{head}\n{body}{more}"


__all__ = ["Error", "explain", "python_errors_of", "rust_errors_of"]
