# domain: loop  (MAP-2: beside locarness/reply_forms.py, the other per-run unit of a step's call)
"""D-215 part 1 (R-811): how many calls a step may take, as a unit (D-047 a), chosen per run by `RunConfig.step_turns`.

- `single` (the default, today's behaviour byte for byte): a step is one call.
- `continue` (dark): a reply that ends at the cap with no answer text and with reasoning is continued once inside the same step: the
  same messages, then the reasoning as the assistant's content, then one fixed user line asking for the step. A model that plans in
  its reasoning (gpt-oss-20b) loses the plan when the cap falls inside it; over LM Studio's API the content field is the one place
  it can be handed back (R-806, measured 3 of 3 against 0 of 3 for the official field names).

The unit only decides and builds (`wants`, `messages`); `ask_step` makes the calls, so the loop holds no branch for a variant.
The order with D-201's repair turn: continue first (it is how the step's reply is obtained), then the repair turn on what came
back, on the follow-up conversation. A follow-up that is cut too, does not fit the context or fails is the step of today: its
first reply, cut off. MOD-5 stays: the reasoning enters a prompt only here, inside the one follow-up call, and is stored with
the step like any reasoning.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

from .llm import Completion

REASONING_MARK = "\n\n--- continue turn: the follow-up call's reasoning ---\n\n"  # between the two calls' reasoning in the step's record
SLACK = 100  # tokens kept free beside the conversation, as the repair turn does
MIN_ROOM = 256  # a follow-up with less room than this is not made, as the repair turn


class StepTurns(Protocol):
    name: str

    def wants(self, first: Completion, data: object) -> bool: ...
    def messages(self, base: list[dict], first: Completion, line: str) -> list[dict]: ...


class SingleTurn:
    """Today's step: one call, whatever it returns."""

    name = "single"

    def wants(self, first: Completion, data: object) -> bool:
        return False

    def messages(self, base: list[dict], first: Completion, line: str) -> list[dict]:
        return base


class ContinueTurn:
    """The follow-up for a reply cut at the cap with no answer and with reasoning (D-215 part 1)."""

    name = "continue"

    def wants(self, first: Completion, data: object) -> bool:
        return first.finish_reason == "length" and data is None and not first.text.strip() and bool(first.reasoning.strip())

    def messages(self, base: list[dict], first: Completion, line: str) -> list[dict]:
        """`line` is the run's reply form's continue line: the form owns its wording (`ReplyForm.continue_line`)."""
        return [*base, {"role": "assistant", "content": first.reasoning}, {"role": "user", "content": line}]


class ContinueAllTurn(ContinueTurn):
    """Follow-up for ANY length cutoff with reasoning and unparseable/empty JSON (rescues mid-JSON cutoffs too)."""

    name = "continue_all"

    def wants(self, first: Completion, data: object) -> bool:
        return first.finish_reason == "length" and data is None and bool(first.reasoning.strip())


STEP_TURNS: dict[str, StepTurns] = {"single": SingleTurn(), "continue": ContinueTurn(), "continue_all": ContinueAllTurn()}


def step_turns(name: str) -> StepTurns:
    """The unit a run names; an unknown name fails loud, before any call."""
    if name not in STEP_TURNS:
        raise ValueError(f"unknown step_turns {name!r}: {', '.join(STEP_TURNS)}")
    return STEP_TURNS[name]


@dataclass
class Asked:
    """A step's reply: what was sent last, the completion the step is judged by, the read data and error, and the follow-up's
    story. `first` is the first call when a follow-up was made (`c` is then the two merged); `note` says why a wanted follow-up
    was not made or failed."""

    sent: list[dict]
    c: Completion
    data: object
    err: str | None
    first: Completion | None = None
    note: str = ""


def merge(first: Completion, second: Completion) -> Completion:
    """One step's completion from its two calls: the follow-up's answer, both calls' reasoning in order, the work of both
    (completion tokens and seconds summed); the prompt tokens are the follow-up's, the conversation stored as the step's prompt
    (the first call's are kept beside it as a metric, `first_call_prompt_tokens`)."""
    return Completion(
        text=second.text, data=second.data, reasoning=first.reasoning + (REASONING_MARK + second.reasoning if second.reasoning else ""),
        prompt_tokens=second.prompt_tokens, completion_tokens=first.completion_tokens + second.completion_tokens,
        seconds=first.seconds + second.seconds, finish_reason=second.finish_reason, parse_error=second.parse_error)


Complete = Callable[[list[dict], int], "tuple[Completion, object, str | None]"]


def ask_step(turns: StepTurns, complete: Complete, messages: list[dict], free: int, max_out: int, line: str) -> Asked:
    """The step's call and, when the run's unit wants one, its follow-up. `free` is the context left after the prompt, `line` the
    reply form's continue line. A failure of the first call propagates (the loop records it); a failure of the follow-up leaves
    the first reply as the step."""
    c, data, err = complete(messages, max_out)
    if not turns.wants(c, data):
        return Asked(messages, c, data, err)
    room = free - c.completion_tokens - SLACK  # the conversation the follow-up carries: the prompt and the reasoning
    if room < MIN_ROOM:
        return Asked(messages, c, data, err, note="no continue turn: it would not fit the context")
    sent = turns.messages(messages, c, line)
    try:
        c2, data2, err2 = complete(sent, min(max_out, room))
    except Exception as e:  # the step stays the first reply, cut off
        return Asked(messages, c, data, err, note=f"the continue call failed: {e}")
    return Asked(sent, merge(c, c2), data2, err2, first=c)


__all__ = ["Asked", "ContinueTurn", "SingleTurn", "StepTurns", "STEP_TURNS", "ask_step", "merge", "step_turns"]
