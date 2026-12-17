"""D-217, the fill step's prompt: what the model must interpret and nothing else (PRIN-13).

The request as the item has it; per goal the stub's own words (id, kind, subject, for a reach its consumer) and the subject's signature on the start
state, or that it does not exist yet; the definitions of the types the signatures name; the project's test conventions; the four kinds in a line each;
the rules a goal's test follows (PROVE-2's second amendment, point 4). No path, no hash, no id of ours beyond the stub's own.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..run_prompt import CHARS_PER_TOKEN
from .definitions import SubjectInfo
from .reply import Stub

SYSTEM = ("You write the values of test goals for a coding task. For each goal you are given, its kind and its subject are fixed; you reply with one JSON object "
          "that fills the rest: `uses`, and under `goals`, one entry per goal id, its `given`, `steps`, `call` and `expect`. Some fields are code of the project's "
          "language and some are words; the conventions below say which.")
KINDS = (
    "answer: a return value: call the subject, assert what it gives.",
    "does: a state after a call: set up, act on the subject in `steps`, assert the state.",
    "reach: a value arriving at a consumer: feed the subject in `steps`, call the consumer in `call`, assert what its output carries.",
    "keeps: a behaviour that exists and must stay: call it, assert what it gives today.",
)
RULES = (
    "One behaviour per goal.",
    "Only what the request states: nothing the request does not say, no behaviour you assume.",
    "A test that would also hold on a wrong solution is not a goal: expect concrete values the request fixes, not 'something happens'.",
    "No value that only a special case could pass: no input-specific branch, no expected value that restates the input.",
    "Write `given` as a short phrase for the situation, `say` as a short phrase for each expectation and `msg` as the words a failure means; a person reads them, not the code.",
)


class Definitions(Protocol):
    def describe(self, subject: str, request: str) -> SubjectInfo: ...
    def related(self, names: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[str, ...]]: ...
    def paths_of(self, name: str) -> list[str]: ...
    def type_definition(self, name: str) -> str: ...


@dataclass(frozen=True)
class FillContext:
    conventions: str  # how a test of this project imports and is shaped, in the item's language
    definitions: Definitions


def stub_text(stub: Stub, info: SubjectInfo, same_as: str = "") -> str:
    """One goal's lines; a subject already shown for an earlier goal is pointed at, not repeated."""
    head = f"- {stub.id} ({stub.kind}) — subject `{stub.subject}`" + (f", consumer `{stub.consumer}`" if stub.consumer else "")
    if same_as:
        return head + f"\n  the same subject as {same_as} (shown there)."
    where = f"\n  signature on the start state:\n{_indent(info.signature)}" if info.signature else "\n  it does not exist yet: [the owner's words, not published]; its shape is in the request."
    return head + where


def _and(ids: list[str]) -> str:
    return ids[0] if len(ids) == 1 else f"{', '.join(ids[:-1])} and {ids[-1]}"


def goal_lines(stubs: list[Stub], infos: list[SubjectInfo]) -> str:
    """The goals, a subject shown once; and, said once in words, which goals share a subject (kind and subject do not tell such goals apart: each is a
    different behaviour the request names, R-876)."""
    first: dict[str, str] = {}
    shared: dict[str, list[str]] = {}
    out = []
    for stub, info in zip(stubs, infos):
        out.append(stub_text(stub, info, first.get(stub.subject, "")))
        first.setdefault(stub.subject, stub.id)
        shared.setdefault(stub.subject, []).append(stub.id)
    notes = [f"Goals {_and(ids)} have the same subject; each states a different behaviour the request names, none repeats another." for ids in shared.values() if len(ids) > 1]
    return "\n".join(out + notes)


def _indent(text: str) -> str:
    return "\n".join("    " + l for l in text.splitlines())


def fill_messages(stubs: list[Stub], request: str, ctx: FillContext) -> list[dict]:
    infos = [ctx.definitions.describe(s.subject, request) for s in stubs]
    names, left_out = ctx.definitions.related(tuple(dict.fromkeys(t for i in infos for t in i.types)))
    defs = "\n\n".join(ctx.definitions.type_definition(n) for n in names)
    defs += f"\n\n(Types not shown, too many: {', '.join(left_out)}.)" if defs and left_out else ""
    user = "\n\n".join(filter(None, [
        f"The task:\n{request.strip()}",
        "The goals to fill (kind and subject are fixed):\n" + goal_lines(stubs, infos),
        f"The types they use, as they are now (a type's derive line, its definition, its public functions):\n{defs}" if defs else "",
        f"How tests of this project are written:\n{ctx.conventions.strip()}",
        "The kinds:\n" + "\n".join(f"- {k}" for k in KINDS),
        "Rules:\n" + "\n".join(f"- {r}" for r in RULES),
        "Reply with the JSON object only.",
    ]))
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def estimate_tokens(messages: list[dict]) -> int:
    """The repository's own estimate (`run_prompt.CHARS_PER_TOKEN`): characters over three."""
    return int(sum(len(m["content"]) for m in messages) / CHARS_PER_TOKEN)


__all__ = ["FillContext", "KINDS", "RULES", "SYSTEM", "estimate_tokens", "fill_messages", "goal_lines", "stub_text"]
