"""D-217 (R-894), the writer's kit: what a session that has never seen this repository needs to write the goal records of one item, and nothing from the item's own
hand-written goals or its accepted change.

The kit's four parts are pure text built here from the record's own definitions (`question.py`'s dataclasses, `kinds.py`, `conventions.py`, `prompt.py`'s rules), so the
format document cannot drift from the format. The example record is another item's hand record, never one of the measurement's five. `leaks` is the guard: the lines of
the item's hand-written goals (the file and the record) that a kit holds.
"""
from __future__ import annotations

from dataclasses import fields
from pathlib import Path

from .conventions import conventions
from .kinds import KINDS
from .prompt import KINDS as KIND_LEADS
from .prompt import RULES
from .question import Expect, Question, QuestionFile, Value

MEASURED = ("L1", "L2", "L3", "L4", "L5")  # the measurement's items: their hand-written records are never an example
EXAMPLE = "L7"
FALLBACK_EXAMPLE = "L8"
MIN_LINE = 30  # a line shorter than this (a brace, `[[goal.expect]]`) is the format's or the language's own, not a goal's
SRC_SKIP = (".cursor/",)

# What each field is. `code` is the project's language written exactly as the test has it; `words` are text for a person; `name` an identifier or a path.
FIELD_DOC: dict[type, dict[str, tuple[str, str]]] = {
    QuestionFile: {
        "item": ("name", "the item's id (`L2`); optional here, the command sets it"),
        "uses": ("code", "import paths of the language, without `use` and `;`, one per entry, e.g. `rust_project::domain::issue::{Issue, Severity}`"),
        "values": ("code", "`[[value]]` tables: constants the goals share (see `Value`); Rust renders each as `const NAME: TYPE = EXPR;`, so a `String` or a `Vec` cannot be one: build those in a goal's `steps`"),
        "questions": ("-", "the `[[goal]]` tables, any number, in the order the file renders them"),
    },
    Value: {
        "name": ("name", "the constant's name"),
        "type": ("code", "its type"),
        "expr": ("code", "its expression"),
    },
    Question: {
        "id": ("name", "lower-case letters, digits and `_`, starting with a letter, unique in the file (`g1`)"),
        "name": ("name", "words for the test's name: the test is `<id>_<name>`"),
        "kind": ("name", "`answer`, `does`, `reach` or `keeps` (below)"),
        "subject": ("name", "the function or method under question by its path, e.g. `rust_project::features::issues::issue_grouping::group`; a name the change adds must be one the request names"),
        "consumer": ("name", "`reach` only: the function the change must arrive at"),
        "given": ("words", "a short phrase for the situation; the sentence the one who delegates confirms is built from it"),
        "steps": ("code", "statements that set the situation up or act on it, in order, each without the closing `;` (a `for` or `if` block is written whole), before `call`"),
        "call": ("code", "one expression, bound by the test to `result` (`answer`, `reach`, `keeps`)"),
        "expect": ("-", "`[[goal.expect]]` tables, at least one (see `Expect`)"),
    },
    Expect: {
        "actual": ("code", "the expression asserted; a condition is `actual = <the condition>` with `equals = true`"),
        "equals": ("code", "the value it must equal; rendered as `assert_eq!(actual, equals)`"),
        "say": ("words", "a short phrase for this assertion in the sentence; empty: the expression itself"),
        "msg": ("words", "in words what a failure means; no quotes, braces or format string"),
    },
}
NEEDS_NOTE = {"answer": "`call`", "does": "`steps`", "reach": "`consumer` and `call`", "keeps": "`call` or `steps`"}
START_STATE = {True: "must fail on the start state (the change is missing)", False: "may pass on the start state (it is a behaviour that exists and must stay)"}


def example_item(item: str) -> str:
    """The item whose hand record is the kit's example: never one of the five; for the example's own item, the fallback."""
    ex = FALLBACK_EXAMPLE if item == EXAMPLE else EXAMPLE
    if ex in MEASURED:
        raise ValueError(f"{ex} is one of the measurement's items and cannot be an example")
    return ex


def request_text(item: str, request: str) -> str:
    return f"# {item}: the request\n\nThis is the whole task the change must do. A goal states a behaviour this text states.\n\n{request.strip()}\n"


TOML_KEY = {"values": "value", "questions": "goal"}  # the file's tables are named as the TOML names them, not as the dataclass does


def _table(cls: type, title: str) -> list[str]:
    rows = [f"| `{TOML_KEY.get(f.name, f.name)}` | {FIELD_DOC[cls][f.name][0]} | {FIELD_DOC[cls][f.name][1]} |" for f in fields(cls)]
    return [f"### {title}", "", "| field | is | meaning |", "|---|---|---|", *rows, ""]


def _kinds() -> list[str]:
    out = ["## The four kinds", "", "What a record of each kind must hold, and what its test must be on the start state:", ""]
    for lead, (name, kind) in zip(KIND_LEADS, KINDS.items()):
        out.append(f"- **{lead}** Needs {NEEDS_NOTE[name]}. The test {START_STATE[kind.red_on_start]}.")
    return out + [""]


def format_text(example_record: str, example_item_id: str, project: str) -> str:
    """FORMAT.md: the record's fields, the kinds, what the check does, the rules, the language's conventions and one complete example."""
    head = ["# The goal record format", "",
            "A goal is a *question record*: you choose its kind, its subject and its values; code renders from it a Rust test and one sentence that the one who delegates the task reads to confirm it. "
            "A record file is TOML: `item`, `uses`, optional `[[value]]` tables, and one `[[goal]]` table per goal with its `[[goal.expect]]` tables. A field the format does not know is an error.", "",
            "## Fields", "",
            "`is`: **code** is the project's language written exactly as the test has it; **words** are text for a person (the renderer writes them as text, never as code); **name** is an identifier or a path.", ""]
    fields_doc = [*_table(QuestionFile, "File (`QuestionFile`)"), *_table(Value, "`[[value]]` (`Value`)"), *_table(Question, "`[[goal]]` (`Question`)"), *_table(Expect, "`[[goal.expect]]` (`Expect`)")]
    judge = ["## What the check finds, and what it cannot", "",
             "The check parses the record, renders the test file, compiles it against the start state in the project's sandbox, and runs each goal. It finds: a field that is wrong or missing, a record that repeats another, "
             "a file that does not compile (the compiler's message mapped to the goal and the field), a name that is neither the project's nor the request's, and a goal that passes on the start state though its kind must fail there.", "",
             "It cannot find a goal that is red on the start state and also red on a *correct* change: a wrong expected value, a wrong set-up, a test of something the request does not say. Reason about each value from the request alone.", ""]
    rules = ["## Rules for a goal", "", *(f"- {r}" for r in RULES), ""]
    lang = ["## How tests of this project are written", "", conventions("rust", project).strip(), ""]
    example = [f"## One complete example record (item {example_item_id}, another task: its values mean nothing for yours)", "", "```toml", example_record.rstrip(), "```", ""]
    return "\n".join([*head, *fields_doc, *_kinds(), *judge, *rules, *lang, *example])


def check_text(item: str, repo: Path) -> str:
    """CHECK.md: the one command to run on a record and how to read what it says."""
    return f"""# Checking a record

Write your record to a file, e.g. `record-{item}.toml` in a folder of yours on disk (not under /tmp: it is memory), then run, from `{repo}`:

```
docker ps --format '{{{{.Names}}}}'            # one sandbox container at a time: wait while another is listed
cd {repo} && uv run python -m spikes.goalq_measure check {item} --record /path/to/record-{item}.toml --out /path/to/check-out
```

`--out` is a folder of yours; add `--target DIR` for a cargo target folder you keep between checks (the first compile takes minutes, later ones seconds).

The command prints one of two things and sets its exit code:

- `The record is good (N goals).`, exit 0: the record parses, renders, compiles against the start state, and every goal that must fail there does.
- `The record cannot be used (STAGE):` and one problem per line, exit 1. `STAGE` is `parse` (not TOML or a field the format does not know), `record` (a field or a repeat; or a subject that is neither the project's nor
  the request's), `render`, or `run` (the compiler's errors mapped to the goal and the field, a name the project has under another path, or a goal that passes on the start state though it must fail).
  Fix what a problem names and run the command again; a problem line names the goal (`goal g2`) and the field.

This command is the only feedback you get. It runs nothing on the finished change and reads nothing of what the project's change looks like; whether your values are *right* is for you to decide from the request.
`src/` in this kit is the project as it is before the change (without the tests of this task): read it for signatures, types and the shape of existing tests.
"""


def significant(text: str) -> set[str]:
    """The lines of a text a leak is looked for by: stripped, at least MIN_LINE characters, and not an import (`use ...;`, which the project's own tests share word for word)."""
    return {s for line in text.splitlines() if len(s := line.strip()) >= MIN_LINE and not s.startswith("use ")}


def leaks(kit: Path, hand_texts: list[str]) -> list[str]:
    """What of the item's hand-written goals (the file, the record) a kit holds. In the kit's own documents (every file outside `src/`) any significant line is a leak.
    `src/` is the project's start state, whose files share common lines with any goals file (`let mut t = IssueTable::default();`): there a file is a leak when it holds
    at least half of a hand text's significant lines (a copy of the goals file under another name), never for a line or two."""
    found = []
    for path in sorted(p for p in kit.rglob("*") if p.is_file()):
        lines, rel = significant(path.read_text(errors="replace", encoding="utf-8")), path.relative_to(kit)
        for text in hand_texts:
            secret = significant(text)
            shared = lines & secret
            if rel.parts[0] != "src":
                found += [f"{rel}: {line}" for line in sorted(shared)]
            elif secret and len(shared) >= max(2, len(secret) / 2):
                found.append(f"{rel}: {len(shared)} of {len(secret)} lines of a hand-written text")
    return found


__all__ = ["EXAMPLE", "FALLBACK_EXAMPLE", "FIELD_DOC", "MEASURED", "MIN_LINE", "SRC_SKIP", "check_text", "example_item", "format_text", "leaks", "request_text", "significant"]
