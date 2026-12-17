"""D-217, the fill step's reply: a JSON schema built from the record's dataclasses, and the reader that turns a reply into a `QuestionFile`.

The model fills what the stubs leave open: `uses`, and per goal its `given`, `steps`, `call` and `expect` entries. The schema is derived from `Question`,
`Expect` and `QuestionFile` by their fields and types, so a field added to a record is in the schema and in the reader at once and the two cannot drift (a
test pins it). **A slot's rule is carried by the shape, never by prose alone (R-880):** `goals` is an object with one required property per stub id, so a reply
cannot come back short and a goal cannot be keyed wrong; the record's shared `values` are not in the reply (a hand writer knows what a constant may hold, the
model's goals hold what they need in their own `steps`). A stub's own fields are taken from the stub and never from the reply: a reply that says another
kind or subject is overruled.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass, replace
from typing import Any, get_args, get_origin, get_type_hints

from .question import Question, QuestionFile

STUB_FIELDS = ("name", "kind", "subject", "consumer")  # a stub's fields besides `id`: code's, never the reply's
GOAL_SKIP = ("id", *STUB_FIELDS)  # the id is the key of the goal in the reply
SCHEMA_NAME = "goal_questions"
NOT_FILLED = ("item", "values")  # `item` is the caller's; the shared `values` are the record's, not the model's


@dataclass(frozen=True)
class Stub:
    """What code gives for one goal: its id and name, its kind, its subject, for a reach its consumer."""
    id: str
    name: str
    kind: str
    subject: str
    consumer: str = ""


def stubs_of(qf: QuestionFile) -> list[Stub]:
    """The stubs of a record file (a hand-written one stands in for the planner that will name them): code's fields of each goal."""
    return [Stub(q.id, q.name, q.kind, q.subject, q.consumer) for q in qf.questions]


def _type_schema(tp: Any, skip: tuple[str, ...] = ()) -> dict:
    if tp is str:
        return {"type": "string"}
    if get_origin(tp) is tuple:
        return {"type": "array", "items": _type_schema(get_args(tp)[0], skip)}
    if is_dataclass(tp):
        return object_schema(tp, skip if tp is Question else ())
    raise TypeError(f"no schema for {tp!r}")


def object_schema(cls: type, skip: tuple[str, ...] = ()) -> dict:
    """The JSON schema of a dataclass: every field required, no other key allowed (the strict form the loop's constrained reply uses)."""
    hints = get_type_hints(cls)
    props = {f.name: _type_schema(hints[f.name], skip) for f in fields(cls) if f.name not in skip}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def reply_schema(stubs: list[Stub]) -> dict:
    """The schema of the whole reply, derived from `QuestionFile`: its filled fields, and `goals` an object with one required entry per stub id, each the goal's
    fields without the stub's (a reply cannot come back with one goal of five)."""
    hints = get_type_hints(QuestionFile)
    props = {}
    for f in fields(QuestionFile):
        if f.name in NOT_FILLED:
            continue
        if f.name == "questions":
            goal = _type_schema(get_args(hints[f.name])[0], GOAL_SKIP)
            ids = [s.id for s in stubs]
            props["goals"] = {"type": "object", "properties": {i: goal for i in ids}, "required": ids, "additionalProperties": False}
        else:
            props[f.name] = _type_schema(hints[f.name])
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _build(cls: type, data: dict, skip: tuple[str, ...] = ()) -> Any:
    """A dataclass from a reply's object, by its fields and their types; a field the reply does not give, or code keeps (`skip`), is empty."""
    hints = get_type_hints(cls)
    kwargs = {}
    for f in fields(cls):
        tp, value = hints[f.name], (data.get(f.name) if f.name not in skip else None)
        if get_origin(tp) is tuple:
            inner = get_args(tp)[0]
            kwargs[f.name] = tuple(_build(inner, x) if is_dataclass(inner) and isinstance(x, dict) else str(x) for x in (value or ()))
        else:
            kwargs[f.name] = str(value if value is not None else "")
    return cls(**kwargs)


def read_reply(stubs: list[Stub], data: Any, item: str = "") -> tuple[QuestionFile | None, list[str]]:
    """The reply as a `QuestionFile` of `item` (stubs' fields from the stubs) and the problems of its shape: `goals` not an object keyed by the goal ids (a list is
    the old shape, said so, never converted), a goal of a stub missing, a goal that is no stub's, shared `values` (the reply has none)."""
    ids = ", ".join(s.id for s in stubs)
    if not isinstance(data, dict):
        return None, ["the reply, `goals`: not one JSON object with the key `goals`"]
    goals = data.get("goals")
    if not isinstance(goals, dict):
        return None, [f"the reply, `goals`: an object with one entry per goal id ({ids}), not {'a list' if isinstance(goals, list) else 'missing'}"]
    problems = [f"goal {s.id}, `goals`: the reply has no entry with this id" for s in stubs if not isinstance(goals.get(s.id), dict)]
    problems += [f"goal {i!r}, `id`: no goal was asked with this id (the goals are {ids})" for i in goals if i not in {s.id for s in stubs}]
    if data.get("values"):
        problems.append("the reply, `values`: there are no shared values; what a goal needs goes in its own `steps`")
    base = _build(QuestionFile, {"uses": data.get("uses")}, skip=("questions", "values"))
    questions = tuple(replace(_build(Question, goals[s.id], skip=GOAL_SKIP), id=s.id, name=s.name, kind=s.kind, subject=s.subject, consumer=s.consumer)
                      for s in stubs if isinstance(goals.get(s.id), dict))
    return replace(base, item=item, questions=questions), problems


__all__ = ["GOAL_SKIP", "NOT_FILLED", "SCHEMA_NAME", "STUB_FIELDS", "Stub", "object_schema", "read_reply", "reply_schema", "stubs_of"]
