"""D-217, a question file as TOML text: the form `question.parse` reads, so a filled record can be kept, read by a person and loaded again.

Every string is written as a TOML basic string (JSON's escapes are TOML's), a list of steps as an array, a goal's expectations as `[[goal.expect]]` tables;
a field that is empty is left out (the reader gives it back as empty).
"""
from __future__ import annotations

import json
from dataclasses import fields

from .question import Expect, Question, QuestionFile, Value


def _s(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def _list(items: tuple[str, ...]) -> str:
    return "[\n" + "".join(f"  {_s(i)},\n" for i in items) + "]"


def _table(header: str, obj: object, skip: tuple[str, ...] = ()) -> list[str]:
    lines = [header]
    for f in fields(obj):
        value = getattr(obj, f.name)
        if f.name in skip or value in ("", ()):
            continue
        lines.append(f"{f.name} = {_list(value) if isinstance(value, tuple) else _s(value)}")
    return lines


def dumps(qf: QuestionFile) -> str:
    """The file as TOML: `item`, `uses`, then each `[[value]]` and each `[[goal]]` with its `[[goal.expect]]` tables."""
    out = [f"item = {_s(qf.item)}", f"uses = {_list(qf.uses)}"]
    for v in qf.values:
        out += ["", *_table("[[value]]", v)]
    for q in qf.questions:
        out += ["", *_table("[[goal]]", q, skip=("expect",))]
        for e in q.expect:
            out += _table("[[goal.expect]]", e)
    return "\n".join(out) + "\n"


__all__ = ["dumps"]
