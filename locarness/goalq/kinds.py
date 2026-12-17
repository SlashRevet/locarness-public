"""D-217 part 2, the kinds (R-529): one unit per kind behind one interface (`Kind`), none a flag.

answer  a return value: call the subject, assert what it gives            (L2, L3)
does    a state after a call: set up, act, assert the state                (L1, L5)
reach   a value arriving at a consumer: feed the subject, call the consumer, assert its output carries it   (L7, L8)
keeps   an existing behaviour unchanged: exempt from the red-on-start check, never a goal on its own (R-529, R-535)

A kind says what a record of it must hold (`needs`), the sentence a person confirms (`sentence`: `frame` with the kind's lead) and whether a rendered test must be red on the
start state (`red_on_start`). The test itself is the same shape for every kind (steps, `let result = call`, assertions); the style of the
language (`styles.py`) writes it.
"""
from __future__ import annotations

import re
from typing import Protocol

from .question import Expect, Question


class Kind(Protocol):
    name: str
    red_on_start: bool

    def needs(self, q: Question) -> list[str]: ...
    def sentence(self, q: Question) -> str: ...


def leaf(path: str) -> str:
    """The last segment of a path: `a::b::group` and `pkg.mod.group` are `group`."""
    return re.split(r"::|\.", path.strip())[-1]


def one_line(text: str) -> str:
    return " ".join(text.split())


def expression_text(e: Expect) -> str:
    """An expectation said from its expressions, whole: the condition alone when it is expected true, else `actual == equals` (never cut: a long sentence
    is honest, a cut one is not)."""
    return e.actual.strip() if e.equals.strip().lower() == "true" else f"{e.actual.strip()} == {e.equals.strip()}"


def frame(lead: str, q: Question) -> str:
    """The sentence a person confirms (D-217, R-873): the kind's fixed words and the subject stand apart from the phrases, so no frame depends on the
    grammar of `given` or `say` and no frame word can double a phrase's word. A lead naming the subject and its kind, then the situation, then each
    expectation as its own numbered part. A goal without phrases takes its steps, its call and its expressions as they are."""
    situation = q.given.strip() or "; ".join(q.steps) or q.call
    parts = [e.say.strip() or expression_text(e) for e in q.expect]
    expected = parts[0] if len(parts) == 1 else " ".join(f"({i}) {p}" for i, p in enumerate(parts, 1))
    return one_line(f"{lead} — situation: {situation} — expected: {expected}")


class Answer:
    name, red_on_start = "answer", True

    def needs(self, q: Question) -> list[str]:
        return [] if q.call.strip() else ["`call` is empty: an answer is the value of a call"]

    def sentence(self, q: Question) -> str:
        return frame(f"`{leaf(q.subject)}` (answer)", q)


class Does:
    name, red_on_start = "does", True

    def needs(self, q: Question) -> list[str]:
        return [] if q.steps else ["`steps` is empty: a behaviour is a state after a call"]

    def sentence(self, q: Question) -> str:
        return frame(f"`{leaf(q.subject)}` (does)", q)


class Reach:
    name, red_on_start = "reach", True

    def needs(self, q: Question) -> list[str]:
        return ([] if q.consumer.strip() else ["`consumer` is empty: a reach names its consumer"]) + ([] if q.call.strip() else ["`call` is empty: a reach calls the consumer"])

    def sentence(self, q: Question) -> str:
        return frame(f"`{leaf(q.subject)}` (reach: `{leaf(q.consumer)}`)", q)


class Keeps:
    name, red_on_start = "keeps", False

    def needs(self, q: Question) -> list[str]:
        return [] if (q.call.strip() or q.steps) else ["a keeps names the behaviour: `call` and `steps` are both empty"]

    def sentence(self, q: Question) -> str:
        return frame(f"`{leaf(q.subject)}` (keeps)", q)


KINDS: dict[str, Kind] = {k.name: k for k in (Answer(), Does(), Reach(), Keeps())}

__all__ = ["KINDS", "Kind", "leaf"]
