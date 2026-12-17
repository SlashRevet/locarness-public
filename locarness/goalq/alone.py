"""D-217, red per goal: each goal alone on the start state, where the whole file is red only by missing names (R-876 fix 5).

A file that does not compile is red as a whole, and that hides a goal that would pass alone (L8's goals on `extract` pass on the start state; only the
import of `issue_from_line` fails the file). So each goal is rendered alone, with the `uses` and the `[[value]]`s it names (an import of a missing symbol
a goal does not use would fail it for nothing) and run through the same check command: one extra call per goal, the caller's command unchanged.
"""
from __future__ import annotations

import re
from dataclasses import replace

from .kinds import KINDS
from .question import Question, QuestionFile


def _words(text: str) -> set[str]:
    return set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))


def _goal_text(q: Question) -> str:
    return " ".join([*q.steps, q.call, *(f"{e.actual} {e.equals} {e.msg}" for e in q.expect)])


def _used_values(qf: QuestionFile, q: Question) -> tuple:
    """The shared values the goal names, and the values those name in turn."""
    used, words, grew = [], _words(_goal_text(q)), True
    while grew:
        grew = False
        for v in qf.values:
            if v not in used and v.name in words:
                used.append(v)
                words |= _words(f"{v.type} {v.expr}")
                grew = True
    return tuple(v for v in qf.values if v in used)


def _prune_use(entry: str, words: set[str]) -> str | None:
    """A `use` entry cut to the names the goal uses: `a::{X, Y}` with only `Y` used is `a::{Y}`, Python's `from m import X, Y` likewise `from m import Y`; None when none is.
    A Python line of another shape (`import m`, a parenthesised list) stays whole."""
    if entry.startswith("from ") and " import " in entry and "(" not in entry:
        head, _, names = entry.partition(" import ")
        items = [i.strip() for i in names.split(",") if i.strip()]
        kept = [i for i in items if i == "*" or i.split(" as ")[-1].strip() in words]
        return None if not kept else entry if len(kept) == len(items) else f"{head} import {', '.join(kept)}"
    if entry.startswith(("import ", "from ")):
        return entry if (_words(entry) - {"import", "from", "as"}) & words else None
    if "{" not in entry:
        name = (entry.split(" as ")[-1]).rsplit("::", 1)[-1].strip()
        return entry if name in words or name == "*" else None
    head, _, rest = entry.partition("{")
    items = [i.strip() for i in rest.rsplit("}", 1)[0].split(",") if i.strip()]
    kept = [i for i in items if i == "self" or i.split(" as ")[-1].rsplit("::", 1)[-1].strip() in words]
    return None if not kept else entry if len(kept) == len(items) else f"{head}{{{', '.join(kept)}}}"


def alone_file(qf: QuestionFile, q: Question) -> QuestionFile:
    """The file of one goal: its own record, the values it names, the `use` entries (cut to the names) that the goal or those values use."""
    values = _used_values(qf, q)
    words = _words(_goal_text(q)) | _words(" ".join(f"{v.type} {v.expr}" for v in values))
    uses = tuple(u for entry in qf.uses if (u := _prune_use(entry, words)))
    return replace(qf, uses=uses, values=values, questions=(q,))


def alone_problems(qf: QuestionFile, run, explain) -> list[str]:
    """Run each goal alone through `run(alone_qf) -> (CheckResult, Rendered)`; the problems: an error of the file alone (`explain(errors, rendered, alone_qf)`
    gives its lines), and a goal that passes alone though its kind must be red on the start state."""
    out = []
    for q in qf.questions:
        one = alone_file(qf, q)
        res, rendered = run(one)
        if res.errors:
            out += explain(res.errors, rendered, one)
        elif KINDS[q.kind].red_on_start and q.test_name in res.passed:
            out.append(f"goal {q.id}: the test passes on the start state, so it proves nothing: a goal must fail where the change is missing")
    return out


__all__ = ["alone_file", "alone_problems"]
