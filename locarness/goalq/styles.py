"""D-217 part 2, the languages: one unit per language that writes a rendered question as a test file (`lang.Language.test_style`).

A style knows its imports, its constants, its test function, its assertions and how a goal's sentence sits above or inside the test, so that
`proofs.goals_of` reads the file back as the same goals: Rust writes `/// sentence` above `#[test] fn`, Python a docstring in a unittest method.

Two groups of fields (R-880: a slot's rule is carried by the renderer, never by prose alone): the code of the language (`uses`, `steps`, `call`, `actual`,
`equals`) is written as it is; the words (`given`, `say`, `msg`) are text for a person, and the style writes `msg` as a string literal that no brace or
quote in the words can break. Every line of a test is tagged with the goal and the field it came from (`lines`), so a compiler's error on a line can go back
to the field the model wrote (`explain.py`).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .question import Expect, Question, QuestionFile


@dataclass(frozen=True)
class Tag:
    """The field a rendered line came from: `steps[2]`, `call`, `expect[1]`, `uses[0]`; '' for a line the template wrote. `parts` splits an assertion line by
    column into `actual`, `equals` and `msg`."""
    goal: str
    field: str
    parts: tuple[tuple[int, int, str], ...] = ()


class TestStyle(Protocol):
    __test__ = False  # not a test class, whatever pytest thinks of the name
    name: str
    suffix: str
    col_shift: int

    def file(self, qf: QuestionFile, tests: list[str]) -> str: ...
    def test(self, q: Question, sentence: str) -> str: ...
    def lines(self, q: Question, sentence: str) -> list[tuple[Tag, str]]: ...
    def use_line(self, entry: str) -> str: ...


def statement(code: str, end: str = ";") -> str:
    """The statement with its terminator: a Rust `let` always ends with `;` (a struct literal ends with `}`), a block statement (`for`, `if`) does not
    need one. Python statements take none (`end` is empty)."""
    code = code.rstrip()
    if not end or code.endswith(";"):
        return code
    return code + end if code.endswith("}") is False or code.lstrip().startswith("let ") else code


def indent(lines: list[str], by: str = "    ") -> str:
    return "\n".join(by + l if l.strip() else l for text in lines for l in text.split("\n"))


def rust_literal(words: str) -> str:
    """Words as a Rust string literal: backslash, quote and the line breaks escaped, any other control character dropped."""
    out = words.strip().replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    return '"' + "".join(c for c in out if c >= " ") + '"'


def python_literal(words: str) -> str:
    """Words as a Python string literal (JSON's escapes are Python's for these characters)."""
    import json
    return json.dumps(words.strip(), ensure_ascii=False)


def _tagged(goal: str, field: str, text: str, parts: tuple = ()) -> list[tuple[Tag, str]]:
    return [(Tag(goal, field, parts if "\n" not in text else ()), line) for line in text.split("\n")]


class RustStyle:
    name, suffix = "rust", ".rs"
    col_shift = 0  # columns the file adds before a test's own (Python's class body)

    def use_line(self, entry: str) -> str:
        return f"use {entry};"

    def file(self, qf: QuestionFile, tests: list[str]) -> str:
        head = [self.use_line(u) for u in qf.uses] + [""] if qf.uses else []
        consts = [f"const {v.name}: {v.type} = {v.expr.strip()};" for v in qf.values] + [""] if qf.values else []
        return "\n".join([*head, *consts, *("\n\n".join(tests).split("\n")), ""])

    def test(self, q: Question, sentence: str) -> str:
        return "\n".join(text for _tag, text in self.lines(q, sentence))

    def lines(self, q: Question, sentence: str) -> list[tuple[Tag, str]]:
        """Every line of the test with the field it came from; the lines of `test` joined are the test."""
        ours = Tag(q.id, "")
        body = [(f"steps[{i}]", statement(s)) for i, s in enumerate(q.steps)] + ([("call", f"let result = {q.call.strip()};")] if q.call.strip() else [])
        body += [(f"expect[{i}]", self.assertion(e)) for i, e in enumerate(q.expect)]
        out = [(ours, f"/// {sentence}"), (ours, "#[test]"), (ours, f"fn {q.test_name}() {{")]
        for field, text in body:
            parts = self.assertion_parts(q.expect[int(field[7:-1])]) if field.startswith("expect") else ()
            out += [(t, "    " + l if l.strip() else l) for t, l in _tagged(q.id, field, text, tuple((a + 4, b + 4, n) for a, b, n in parts))]
        return out + [(ours, "}")]

    @staticmethod
    def assertion(e: Expect) -> str:
        msg = f', "{{}}", {rust_literal(e.msg)}' if e.msg.strip() else ""
        return f"assert_eq!({e.actual.strip()}, {e.equals.strip()}{msg});"

    @staticmethod
    def assertion_parts(e: Expect) -> tuple[tuple[int, int, str], ...]:
        """(first column, end column, field) of `actual`, `equals` and `msg` in the assertion line (before its indent)."""
        a0 = len("assert_eq!(")
        a1 = a0 + len(e.actual.strip())
        b0 = a1 + 2
        b1 = b0 + len(e.equals.strip())
        parts = [(a0, a1, "actual"), (b0, b1, "equals")]
        if e.msg.strip():
            parts.append((b1 + len(', "{}", '), b1 + len(', "{}", ') + len(rust_literal(e.msg)), "msg"))
        return tuple(parts)


class PythonStyle:
    name, suffix = "python", ".py"
    col_shift = 4  # the tests sit in a class body

    def use_line(self, entry: str) -> str:
        return entry

    def file(self, qf: QuestionFile, tests: list[str]) -> str:
        head = ["import unittest", *qf.uses, ""]
        consts = [f"{v.name} = {v.expr.strip()}" for v in qf.values] + [""] if qf.values else []
        return "\n".join([*head, *consts, "", "class Goals(unittest.TestCase):", *indent(["\n\n".join(tests)]).split("\n"), ""])

    def test(self, q: Question, sentence: str) -> str:
        return "\n".join(text for _tag, text in self.lines(q, sentence))

    def lines(self, q: Question, sentence: str) -> list[tuple[Tag, str]]:
        """Every line of the test as the file has it (the whole class body is indented by four more, `file`), with the field it came from."""
        ours = Tag(q.id, "")
        doc = '"""' + sentence.replace('"""', "'''").replace("\\", "\\\\") + '"""'
        body = [(f"steps[{i}]", statement(s, "")) for i, s in enumerate(q.steps)] + ([("call", f"result = {q.call.strip()}")] if q.call.strip() else [])
        body += [(f"expect[{i}]", self.assertion(e)) for i, e in enumerate(q.expect)]
        out = [(ours, f"def test_{q.test_name}(self):"), (ours, "    " + doc)]
        for field, text in body:
            parts = self.assertion_parts(q.expect[int(field[7:-1])]) if field.startswith("expect") else ()
            out += [(t, "    " + l if l.strip() else l) for t, l in _tagged(q.id, field, text, tuple((a + 4, b + 4, n) for a, b, n in parts))]
        return out

    @staticmethod
    def assertion(e: Expect) -> str:
        msg = f", msg={python_literal(e.msg)}" if e.msg.strip() else ""
        return f"self.assertEqual({e.actual.strip()}, {e.equals.strip()}{msg})"

    @staticmethod
    def assertion_parts(e: Expect) -> tuple[tuple[int, int, str], ...]:
        a0 = len("self.assertEqual(")
        a1 = a0 + len(e.actual.strip())
        b0 = a1 + 2
        b1 = b0 + len(e.equals.strip())
        parts = [(a0, a1, "actual"), (b0, b1, "equals")]
        if e.msg.strip():
            parts.append((b1 + len(", msg="), b1 + len(", msg=") + len(python_literal(e.msg)), "msg"))
        return tuple(parts)


RUST_STYLE, PYTHON_STYLE = RustStyle(), PythonStyle()
STYLES = {s.name: s for s in (RUST_STYLE, PYTHON_STYLE)}

__all__ = ["PYTHON_STYLE", "RUST_STYLE", "STYLES", "Tag", "TestStyle", "python_literal", "rust_literal"]
