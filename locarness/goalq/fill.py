"""D-217, the fill step (dark): the model fills the values of goals whose kind and subject code has named, and code checks what comes back.

One call asks for the rest of each record. Code reads the reply into a `QuestionFile` (the stubs' own fields from the stubs, never from the reply) and
checks it in this order: the record's `check`, the render, then the caller's check command (does the rendered file compile or import; is each test that
must be red red on the start state). What fails goes back once as a repair turn carrying the exact message; a second failure ends the fill as failed with
its reason. The model is the loop's `ChatModel`, the reply the loop's constrained JSON (`response_format`), the check command a callable: Rust in the
sandbox and Python in a folder are callers, not branches here.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Callable

from .checks import CheckResult, clip
from .kinds import KINDS
from .alone import alone_problems
from .explain import explain, python_errors_of, rust_errors_of
from .names import known, name_problems
from .prompt import FillContext, estimate_tokens, fill_messages
from .question import QuestionFile, check
from .render import Rendered, render
from .reply import SCHEMA_NAME, Stub, read_reply, reply_schema
from .styles import TestStyle

CheckCommand = Callable[[Rendered, QuestionFile], CheckResult]
STAGES = ("reply", "record", "render", "run")


@dataclass(frozen=True)
class FillConfig:
    max_output: int = 4096
    temperature: float = 0.3
    context: int = 16384  # the window the fill plans with (D-034 fast-16k): a call whose conversation and output reserve would not fit is not made
    repairs: int = 3  # R-880: up to three repair turns (the compiler shows one layer a turn); a reply unchanged after whitespace ends the fill at once


@dataclass(frozen=True)
class Turn:
    """One call of the fill: what came back, what it cost, and where it failed (stage "" and no problems when it did not)."""
    kind: str  # fill | repair
    reply: str
    prompt_tokens: int
    completion_tokens: int
    seconds: float
    finish_reason: str
    stage: str = ""
    problems: tuple[str, ...] = ()


@dataclass
class FillResult:
    ok: bool
    reason: str = ""
    file: QuestionFile | None = None
    rendered: Rendered | None = None
    check: CheckResult | None = None
    turns: list[Turn] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)  # the conversation as the last call saw it
    defects: list[str] = field(default_factory=list)  # errors on a line the template wrote (the harness's, to report)


@dataclass(frozen=True)
class Task:
    """What a fill is about: its stubs, the request, what the prompt and the checks read of the project, the language's style, the check command, the item."""
    stubs: list[Stub]
    request: str
    ctx: FillContext
    style: TestStyle
    command: CheckCommand
    item: str = ""
    defects: list[str] = field(default_factory=list)  # errors on a line the template wrote: the harness's own defects, to report


def assess(c, task: Task) -> tuple[str, tuple[str, ...], QuestionFile | None, Rendered | None, CheckResult | None]:
    """(stage, problems, file, rendered, check) of one reply: the first stage that fails ends it; no problems means the reply is good."""
    if c.data is None:
        cap = "; it ended at the output limit, keep the values shorter" if c.finish_reason == "length" else ""
        return "reply", (f"the reply is not valid JSON ({c.parse_error or 'empty'}){cap}",), None, None, None
    qf, shape = read_reply(task.stubs, c.data, task.item)
    if shape or qf is None:
        return "reply", tuple(shape), qf, None, None
    stage, problems, rendered, result = assess_checked(qf, task)
    return stage, problems, qf, rendered, result


def assess_record(qf: QuestionFile, task: Task) -> tuple[str, tuple[str, ...], Rendered | None, CheckResult | None]:
    """`assess_checked` for a record a person wrote: its stubs are its own (`reply.stubs_of`), so a subject the writer names is checked against the request and the
    project first (`subject_problems`), where the fill trusts the stubs code gave."""
    if qf.questions and (problems := subject_problems(task)):
        return "record", tuple(problems), None, None
    return assess_checked(qf, task)


def assess_checked(qf: QuestionFile, task: Task) -> tuple[str, tuple[str, ...], Rendered | None, CheckResult | None]:
    """(stage, problems, rendered, check) of one record, whoever wrote it: the record's `check`, the render, then the start-state check of `run_problems`. The
    first stage that fails ends it; no problems means the record is good."""
    if not qf.questions:
        return "record", ("the record has no goal",), None, None
    if problems := check(qf):
        return "record", tuple(problems), None, None
    try:
        rendered = render(qf, task.style)
    except ValueError as e:
        return "render", (str(e),), None, None
    result = task.command(rendered, qf)
    if problems := run_problems(result, qf, task, rendered):
        return "run", tuple(problems), rendered, result
    return "", (), rendered, result


def subject_problems(task: Task) -> list[str]:
    """A subject or consumer the project does not have must be one the request names (what the change adds). The fill's stubs come from code and are trusted;
    a record's come from its writer, and a name he invented would otherwise pass as "what the change adds"."""
    out = []
    for s in task.stubs:
        for role, path in (("subject", s.subject), ("consumer", s.consumer)):
            leaf = re.split(r"::|\.", path.strip())[-1] if path.strip() else ""
            if leaf and not task.ctx.definitions.exists(path) and not known(leaf, task.request, []):
                out.append(f"goal {s.id}, `{role}`: `{path}` is not in the project and its name `{leaf}` is not in the request")
    return out


def explained(errors: str, rendered: Rendered, qf: QuestionFile, task: Task) -> list[str]:
    """The compiler's or interpreter's errors as problems a model can act on (`explain`): by goal and field, with the field's own text. Output that holds no error
    block goes back as it is, clipped, saying so."""
    parsed = (python_errors_of if task.style.name == "python" else rust_errors_of)(errors)
    if not parsed:
        return [clip(errors)]  # FILL-compile: whatever the command returned goes back clipped, saying so
    problems, defects = explain(parsed, rendered, qf)
    task.defects.extend(d for d in defects if d not in task.defects)
    return [clip(p) for p in problems]


def run_problems(result: CheckResult, qf: QuestionFile, task: Task, rendered: Rendered) -> list[str]:
    """What the check command found. An error that stops the file ends it. Else, by names: a name that is not what a stub or the request says the change adds
    (invented, at another path of the project, or one the project has). Where the file is red only by missing names, each goal alone (`alone`); where it
    compiles, a goal that passes on the start state though its kind must be red there."""
    if result.errors:
        return explained(result.errors, rendered, qf, task)
    names = name_problems(result.missing, task.request, task.stubs, task.ctx.definitions)
    if result.missing and not result.passed:
        def run(one: QuestionFile):
            r = render(one, task.style)
            return task.command(r, one), r
        return names + alone_problems(qf, run, lambda errors, r, one: explained(errors, r, one, task))
    must_be_red = {q.test_name: q.id for q in qf.questions if KINDS[q.kind].red_on_start}
    return names + [f"goal {gid}: the test passes on the start state, so it proves nothing: a goal must fail where the change is missing" for name, gid in must_be_red.items() if name in result.passed]


def record_message(stage: str, problems: tuple[str, ...]) -> str:
    """What a record's check says, the way a repair message carries it (the stage, then each problem)."""
    return f"The record cannot be used ({stage}):\n" + "\n".join(problems)


def repair_message(stage: str, problems: tuple[str, ...]) -> str:
    return f"The reply cannot be used ({stage}):\n" + "\n".join(problems) + "\nReply again with the whole JSON object, corrected."


def _squeeze(value):
    """A parsed reply with the whitespace of every string collapsed (JSON layout is no part of a reply)."""
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, list):
        return [_squeeze(v) for v in value]
    if isinstance(value, dict):
        return {k: _squeeze(v) for k, v in value.items()}
    return value


def _same(c) -> str:
    """A reply as compared with the one before it: its data with whitespace normalised, else its text with whitespace normalised."""
    return json.dumps(_squeeze(c.data), sort_keys=True) if c.data is not None else " ".join(c.text.split())


def _no_room(n: int, need: int, context: int, stage: str, problems: tuple[str, ...]) -> str:
    """Why a call was not made: before the first one the prompt alone is too large (nothing has failed yet, so nothing is quoted); later the conversation has
    grown past the window, and the reason carries what the last reply failed on."""
    size = f"({need} tokens with the output reserve, context {context})"
    if not problems:
        return f"the prompt would not fit the context {size}: no call was made"
    return f"the conversation would not fit the context after {n} turns {size}: {stage}: {problems[0]}"


def fill(model, stubs: list[Stub], request: str, ctx: FillContext, style: TestStyle, command: CheckCommand, cfg: FillConfig = FillConfig(), sampling=None, item: str = "") -> FillResult:
    """The fill: one call, then up to `cfg.repairs` repair turns, each carrying what the last reply failed on (the compiler shows one layer a turn: syntax, then
    types and constants, then borrows). A reply equal to the one before it after whitespace is normalised ends the fill at once. `model.complete` is the loop's
    call with the reply's schema (goals keyed by their ids)."""
    task = Task(stubs, request, ctx, style, command, item)
    messages = fill_messages(stubs, request, ctx)
    out = FillResult(False, messages=messages, defects=task.defects)
    previous, stage, problems = "", "", ()
    for n in range(1 + cfg.repairs):
        if (need := estimate_tokens(messages) + cfg.max_output) > cfg.context:  # never a call that overflows; said, not clipped
            out.reason = clip(_no_room(n, need, cfg.context, stage, problems), 400)
            return out
        c = model.complete(messages, reply_schema(stubs), schema_name=SCHEMA_NAME, max_tokens=cfg.max_output, temperature=cfg.temperature, sampling=sampling)
        stage, problems, qf, rendered, result = assess(c, task)
        out.turns.append(Turn("fill" if n == 0 else "repair", c.text, c.prompt_tokens, c.completion_tokens, c.seconds, c.finish_reason, stage, problems))
        if not problems:
            return FillResult(True, "", qf, rendered, result, out.turns, messages, task.defects)
        text = _same(c)
        if n > 0 and text == previous:
            out.reason = clip(f"no change after the repair message (after {n + 1} turns): {stage}: {problems[0]}", 400)
            return out
        previous = text
        messages = [*messages, {"role": "assistant", "content": c.text or json.dumps(c.data)}, {"role": "user", "content": repair_message(stage, problems)}]
        out.messages = messages
    out.reason = clip(f"{stage}: {problems[0]}" if problems else "failed", 400)
    return out


__all__ = ["CheckCommand", "FillConfig", "FillResult", "STAGES", "Task", "Turn", "assess", "assess_record", "explained", "fill", "record_message", "repair_message", "run_problems", "subject_problems"]
