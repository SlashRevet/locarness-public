"""D-217, the check command's result and its readers: what running a rendered file on the start state says.

The check command is the caller's (Rust in the sandbox, Python in a folder); it returns a `CheckResult`. These are the pure readers of its output:
a compile or import error is a problem to repair unless every error is of the kind a start state that lacks the change gives (a name that is not there
yet): then every test is red, which is what a goal on a missing symbol must be (RUST_PROJECT_ITEMS: L2, L3, L5, L7, L8, L9a are red by compile error).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..proofs import parse_statuses

ERR_CHARS = 1500
MISSING = {"E0425", "E0432", "E0433", "E0412", "E0599", "E0609", "E0560", "E0423", "E0422", "E0531", "E0574", "E0603", "E0616"}  # rustc: a name is not there


@dataclass(frozen=True)
class CheckResult:
    errors: str = ""  # what stops the file from compiling or importing, whole (`fill` maps and clips it); empty when it does (or when only a missing name does)
    passed: tuple[str, ...] = ()  # tests that pass on the start state
    red: tuple[str, ...] = ()  # tests that fail there (every test, when only a missing name stops the file)
    missing: tuple["Missing", ...] = ()  # the names the compiler or interpreter reported as not there (the invented-name check reads them)


def clip(text: str, limit: int = ERR_CHARS) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + f"\n[cut: {len(text) - limit} more characters]"


_ERROR = re.compile(r"^error(\[E\d+\])?:")
_NEXT = re.compile(r"^(warning|error)\b")


def rust_errors(output: str) -> tuple[list[str], str]:
    """(the error codes, the text of every error block) of a cargo build's output. A block starts at an `error` line and runs to the next blank line or the
    next top-level `warning` or `error` line: rustc glues an error to the warning summary before it with no blank line between, and warnings are not the
    model's to read."""
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in output.splitlines():
        if _ERROR.match(line) and "could not compile" not in line:
            current = [line]
            blocks.append(current)
        elif current is not None and line.strip() and not _NEXT.match(line):
            current.append(line)
        else:
            current = None
    return re.findall(r"^error\[(E\d+)\]", output, re.M), "\n\n".join("\n".join(b) for b in blocks)


_SPAN = re.compile(r"`([^`]+)`")
_MESSAGE = re.compile(r"^error\[(E\d+)\]: (.*)$")
_NO_CHECK = {"E0423", "E0574"}  # a wrong kind of item: the name exists, it is not a missing one
_PRIVATE = {"E0603", "E0616"}  # a private item: the project has it, a test cannot reach it
_LAST_SPAN = {"E0560"}  # "struct `S` has no field named `f`": the field is the last span
_NEEDS_NO = {"E0599", "E0609"}  # "no method named `m` found" is a missing name; "the method `m` exists but its trait bounds ..." is not
_MEMBER = {"E0599", "E0609", "E0560"}  # a method or a field of a type that exists: no path of its own


@dataclass(frozen=True)
class Missing:
    """A name the compiler or interpreter reports as not there: its last segment, the whole path where the message or its source line gives one
    (`rust_project::domain::parser::ParserKind`), and whether it is a member (a method or a field) rather than an item of a module."""
    name: str
    path: str = ""
    member: bool = False
    private: bool = False  # the project has it and a test cannot reach it (E0603, E0616)


def _path_in_source(lines: list[str], name: str, parent: str) -> str:
    """The path through `parent::name` as the error's source line spells it (rustc's E0433 says `cannot find `Status` in `issue``; the path is in the snippet)."""
    for line in lines:
        if m := re.search(rf"((?:\w+::)*{re.escape(parent)}::{re.escape(name)})\b", line):
            return m.group(1)
    return ""


def rust_missing(output: str) -> tuple[Missing, ...]:
    """The names rustc reports as not there, from its error lines: the first backticked span of the message (the last for a field), its last path segment;
    where the message (E0432 `unresolved import `a::b::X``) or the error's own source line (E0433) gives the whole path, that too."""
    lines, found = output.splitlines(), []
    for i, line in enumerate(lines):
        m = _MESSAGE.match(line)
        if not m:
            continue
        code, message = m.groups()
        spans = _SPAN.findall(message)
        if code in _NO_CHECK or code not in MISSING or not spans or (code in _NEEDS_NO and not message.startswith("no ")):
            continue
        span = spans[-1 if code in _LAST_SPAN else 0]
        path = span if "::" in span else _path_in_source(lines[i + 1:i + 8], span, spans[1]) if code == "E0433" and len(spans) > 1 else ""
        found.append(Missing(span.rpartition("::")[2], path, code in _MEMBER or code == "E0616", code in _PRIVATE))
    return tuple(dict.fromkeys(found))


_PY_MISSING = ((r"No module named '([^']+)'", False), (r"cannot import name '([^']+)'", False), (r"has no attribute '([^']+)'", True), (r"name '([^']+)' is not defined", False))


def python_missing(output: str) -> tuple[Missing, ...]:
    """The names the interpreter reports as not there (an import, an attribute, a name); a dotted module keeps its whole path."""
    found = [Missing(m.rpartition(".")[2], m if "." in m else "", member) for pattern, member in _PY_MISSING for m in re.findall(pattern, output)]
    return tuple(dict.fromkeys(found))


def rust_result(code: int, output: str, names: tuple[str, ...]) -> CheckResult:
    """`cargo test --test <file>`'s outcome for a rendered file. Tests are the goals' names."""
    if "could not compile" in output or re.search(r"^error\[E\d+\]", output, re.M):
        codes, text = rust_errors(output)
        plain = [b for b in text.split("\n\n") if not re.match(r"\s*error\[E\d+\]", b)]
        if codes and set(codes) <= MISSING and not plain:
            return CheckResult(red=names, missing=rust_missing(output))  # the start state lacks what the change adds: every test is red
        return CheckResult(errors=text or output)  # whole: `fill` maps it to goals and fields, then clips
    ok = re.findall(r"^test (\w+) \.\.\. ok$", output, re.M)
    bad = re.findall(r"^test (\w+) \.\.\. FAILED$", output, re.M)
    return CheckResult(passed=tuple(n for n in names if n in ok), red=tuple(n for n in names if n in bad))


def python_result(code: int, output: str, names: tuple[str, ...]) -> CheckResult:
    """`python -m unittest -v`'s outcome; the tests' names are the goals' (`test_` taken off)."""
    status = {n.removeprefix("test_"): s for n, s in parse_statuses(output).items()}
    if not status and code != 0:
        if re.search(r"ModuleNotFoundError|ImportError|AttributeError: module", output):
            return CheckResult(red=names, missing=python_missing(output))
        return CheckResult(errors=output)
    return CheckResult(passed=tuple(n for n in names if status.get(n) == "ok"), red=tuple(n for n in names if status.get(n) in ("FAIL", "ERROR")),
                       missing=python_missing(output))


__all__ = ["CheckResult", "ERR_CHARS", "MISSING", "Missing", "clip", "python_missing", "python_result", "rust_errors", "rust_missing", "rust_result"]
