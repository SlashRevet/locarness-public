"""D-217 part 1: the question as data. One record per goal; a check that needs no run.

A file (TOML, the format the benchmark's items and splits already use) holds, for one item: `uses` (the imports the values need), `[[value]]`
tables (named expressions the goals share: a constant, each an expression of the project's language) and `[[goal]]` tables:

    id, name        the test's name is `<id>_<name>`
    kind            answer | does | reach | keeps (R-529)
    subject         the function under question, by its path (`rust_project::features::issues::issue_grouping::group`)
    consumer        reach only: the function the change must arrive at
    given           a short phrase for the sentence (what the situation is); optional
    steps           statements that set the situation up or act on it, in the project's language
    call            an expression, bound to `result` (answer, reach, keeps)
    [[goal.expect]] one per assertion, one form: `actual` and `equals` (a condition is `actual = <the condition>`, `equals = true`); `say` is its phrase for the
                    sentence; `msg` its failure message

Every value is a string the project's language reads; code never evaluates one. `check` finds what is wrong with a record from the record alone.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

_ID = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class Expect:
    actual: str = ""
    equals: str = ""
    say: str = ""  # the phrase the sentence uses for this assertion; empty: the expression itself
    msg: str = ""


@dataclass(frozen=True)
class Value:
    name: str
    type: str
    expr: str


@dataclass(frozen=True)
class Question:
    id: str
    name: str
    kind: str
    subject: str
    consumer: str = ""
    given: str = ""
    steps: tuple[str, ...] = ()
    call: str = ""
    expect: tuple[Expect, ...] = ()

    @property
    def test_name(self) -> str:
        return f"{self.id}_{self.name}" if self.name else self.id


@dataclass(frozen=True)
class QuestionFile:
    item: str
    uses: tuple[str, ...] = ()
    values: tuple[Value, ...] = ()
    questions: tuple[Question, ...] = field(default_factory=tuple)


def parse(text: str, item: str = "") -> QuestionFile:
    """A question file from its TOML text; a field the record does not know is an error (a typo is not a silent empty slot)."""
    data = tomllib.loads(text)
    unknown = sorted(set(data) - {"item", "uses", "value", "goal"})
    if unknown:
        raise ValueError(f"unknown key(s) in the question file: {unknown}")
    return QuestionFile(data.get("item", item), tuple(data.get("uses", ())), tuple(_value(v) for v in data.get("value", ())),
                        tuple(_question(g) for g in data.get("goal", ())))


def load(path: Path) -> QuestionFile:
    return parse(Path(path).read_text(encoding="utf-8"), Path(path).stem)


def _value(v: dict) -> Value:
    _only(v, {"name", "type", "expr"}, "value")
    return Value(str(v.get("name", "")), str(v.get("type", "")), str(v.get("expr", "")))


def _question(g: dict) -> Question:
    _only(g, {"id", "name", "kind", "subject", "consumer", "given", "steps", "call", "expect"}, f"goal {g.get('id', '?')}")
    exp = tuple(_expect(e, g.get("id", "?")) for e in g.get("expect", ()))
    return Question(str(g.get("id", "")), str(g.get("name", "")), str(g.get("kind", "")), str(g.get("subject", "")), str(g.get("consumer", "")),
                    str(g.get("given", "")), tuple(str(s) for s in g.get("steps", ())), str(g.get("call", "")), exp)


def _expect(e: dict, gid: str) -> Expect:
    _only(e, {"actual", "equals", "say", "msg"}, f"goal {gid} expect")
    return Expect(*(str(e.get(k, "")) for k in ("actual", "equals", "say", "msg")))


def _only(table: dict, allowed: set[str], where: str) -> None:
    if bad := sorted(set(table) - allowed):
        raise ValueError(f"{where}: unknown field(s) {bad}")


def check(qf: QuestionFile) -> list[str]:
    """What is wrong with the file, from the file alone (nothing is run): an unknown kind, a missing subject, an expectation without a value, a
    kind's own requirements, a repeated id, a goal that repeats an earlier one. Every line names the goal (or the value), the field and what was found
    ("goal g3, expectation 1: `equals` is empty"), so a repair turn can say what to change. Empty means every record can be rendered."""
    problems = [p for v in qf.values for p in _value_problems(v)]
    seen: set[str] = set()
    for q in qf.questions:
        problems += _goal_problems(q, q.id in seen)
        seen.add(q.id)
    return problems + _repeats(qf)


def _value_problems(v: Value) -> list[str]:
    return [f"value {v.name or '?'}, `{field}`: empty (a value needs a name, a type and an expression)" for field in ("name", "type", "expr") if not getattr(v, field).strip()]


def _goal_problems(q: Question, repeated_id: bool) -> list[str]:
    from .kinds import KINDS
    where, out = f"goal {q.id or '?'}", []
    if not _ID.match(q.id):
        out.append(f"{where}, `id`: must be lower-case letters, digits and `_`, starting with a letter")
    if repeated_id:
        out.append(f"{where}, `id`: used twice")
    if q.kind not in KINDS:
        out.append(f"{where}, `kind`: unknown kind {q.kind!r} (known: {', '.join(KINDS)})")
    if not q.subject.strip():
        out.append(f"{where}, `subject`: empty (the function under question, by its path)")
    if not q.expect:
        out.append(f"{where}, `expect`: nothing is expected")
    out += [f"{where}, expectation {i}: {m}" for i, e in enumerate(q.expect, 1) if (m := _missing_in(e))]
    return out + ([f"{where}, {p}" for p in KINDS[q.kind].needs(q)] if q.kind in KINDS else [])


def _missing_in(e: Expect) -> str:
    """What an expectation lacks: its one form is `actual` and `equals` (a condition is `actual` with `equals` true)."""
    empty = [f for f in ("actual", "equals") if not getattr(e, f).strip()]
    return "" if not empty else f"{' and '.join(f'`{f}`' for f in empty)} {'is' if len(empty) == 1 else 'are'} empty (an expectation is `actual` and `equals`; a condition is `actual` with `equals` true)"


def _same_text(q: Question) -> tuple:
    norm = lambda t: " ".join(t.split())
    return tuple(norm(x) for x in q.steps), norm(q.call), tuple((norm(e.actual), norm(e.equals)) for e in q.expect)


def _repeats(qf: QuestionFile) -> list[str]:
    """A goal whose steps, call and expectations are an earlier goal's, whitespace aside, adds no behaviour: it goes back as a repeat."""
    first: dict[tuple, str] = {}
    out = []
    for q in qf.questions:
        key = _same_text(q)
        if key in first and q.expect:
            out.append(f"goal {q.id}, `steps`, `call` and `expect`: the same as goal {first[key]}'s, a repeat (each goal states a different behaviour)")
        first.setdefault(key, q.id)
    return out


__all__ = ["Expect", "Question", "QuestionFile", "Value", "check", "load", "parse"]
