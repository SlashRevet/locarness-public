"""D-217 (R-890), the confirm step of the measurement: what the one who delegates sees, what the answers are, what is left of a record after them.

The sheet holds, per item, the request and per goal its id and rendered sentence: no value, no test code, no result of any run. The answers are a JSON
object `{item: {goal id: "confirm" | "strike" | "strike-edit"}}`; `read_answers` refuses a missing, unknown or unfilled one (a template's placeholder is
not an answer). A struck goal leaves the record; its `uses` and shared values stay, so the rest renders as it did.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from .question import QuestionFile

CONFIRM, STRIKE, STRIKE_EDIT = "confirm", "strike", "strike-edit"
ANSWERS = (CONFIRM, STRIKE, STRIKE_EDIT)
PLACEHOLDER = " | ".join(ANSWERS)  # what the template holds until the orchestrator writes an answer; it is refused
RULE = ("A sentence that states a behaviour the request states is `confirm`; one that states what the request does not say, or repeats another goal's, is "
        "`strike`; nothing is edited: a sentence that would need an edit is `strike-edit`.")


class ConfirmError(ValueError):
    """The answers cannot be used; the message names every problem."""


@dataclass(frozen=True)
class Tally:
    filled: int
    confirmed: int
    struck: int  # every struck goal, the `strike-edit` ones included
    struck_edit: int

    @property
    def all_struck(self) -> bool:
        return self.filled > 0 and self.confirmed == 0


def sheet_text(items: dict[str, tuple[str, dict[str, str]]]) -> str:
    """The confirm sheet: per item `(request, {goal id: sentence})` in order; the rule once at the head, then each item's request and its goals."""
    out = ["# Confirm sheet", "", f"For each goal, answer in `confirm.json`: `confirm`, `strike` or `strike-edit`. {RULE}", ""]
    for item, (request, sentences) in items.items():
        out += [f"## {item}", "", "The request:", "", *(f"> {line}" if line else ">" for line in request.splitlines()), "", "Goals:", ""]
        out += [f"- {gid}: {sentence}" for gid, sentence in sentences.items()]
        out.append("")
    return "\n".join(out)


def template(goal_ids: dict[str, list[str]]) -> dict[str, dict[str, str]]:
    """`confirm.json` before it is filled: every goal of every item with the placeholder in place of an answer."""
    return {item: {gid: PLACEHOLDER for gid in ids} for item, ids in goal_ids.items()}


def read_answers(raw: object, goal_ids: dict[str, list[str]]) -> dict[str, dict[str, str]]:
    """The answers for exactly the items and goals of `goal_ids`; ConfirmError lists a missing item, a missing or unknown goal and an answer that is not one of `ANSWERS`."""
    if not isinstance(raw, dict):
        raise ConfirmError("confirm.json must be an object {item: {goal id: answer}}")
    problems = [f"{item}: not in the sheet" for item in raw if item not in goal_ids]
    for item, ids in goal_ids.items():
        given = raw.get(item)
        if not isinstance(given, dict):
            problems.append(f"{item}: no answers")
            continue
        problems += [f"{item}.{gid}: unknown goal" for gid in given if gid not in ids]
        problems += [f"{item}.{gid}: no answer" for gid in ids if gid not in given]
        problems += [f"{item}.{gid}: {given[gid]!r} is not one of {', '.join(ANSWERS)}" for gid in ids if gid in given and given[gid] not in ANSWERS]
    if problems:
        raise ConfirmError("confirm.json cannot be applied: " + "; ".join(problems))
    return {item: dict(raw[item]) for item in goal_ids}


def confirmed_file(qf: QuestionFile, answers: dict[str, str]) -> QuestionFile:
    """The record with the struck goals taken out; `uses`, the shared values and the order of the rest are kept."""
    return replace(qf, questions=tuple(q for q in qf.questions if answers[q.id] == CONFIRM))


def tally(answers: dict[str, str]) -> Tally:
    values = list(answers.values())
    return Tally(len(values), values.count(CONFIRM), values.count(STRIKE) + values.count(STRIKE_EDIT), values.count(STRIKE_EDIT))


__all__ = ["ANSWERS", "CONFIRM", "ConfirmError", "PLACEHOLDER", "RULE", "STRIKE", "STRIKE_EDIT", "Tally", "confirmed_file", "read_answers", "sheet_text", "tally", "template"]
