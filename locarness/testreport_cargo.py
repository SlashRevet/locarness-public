"""D-108: the model-facing digest of a `cargo test` run, the same shape as `testreport.digest` gives a unittest run (D-083):

    exit 101
    43 tests ran, 2 failed:
    - FAIL g1_counts_add (tests/goals_L1.rs) "Two issues with the same signature …": assertion `left == right` failed, left: 3, right: 5 · at tests/goals_L1.rs:14
    - ERROR tests/goals_L2.rs: error[E0599]: no method named `facet_counts` found for struct `IssueTable` · at tests/goals_L2.rs:7

One line per failing test from libtest's `failures:` section (the panic's message and place), one line per file that did not
compile (rustc's first `error[...]` for it, its place, and since D-121 the code at that place and rustc's label under it:
`· at app/src/x.rs:168: out.push("|---|"); (expected `char`, found `&str`)`, as D-094 gives the Python digest the code at a
failing place): on Rust the compiler is the first check, and a goals file that does not compile fails every test in it. The goal's sentence comes from the test's `///` line (`proofs.goals_rs`) when the caller
passes the goals, as the unittest digest takes it from the docstring. Counts sum over every test binary cargo ran.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .sandbox import clip
from .testreport import CALL_CHARS, CAUSE_CHARS, FALLBACK_CHARS, MAX_LISTED

_RESULT = re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored", re.M)
_STATUS = re.compile(r"^test (\S+) \.\.\. (ok|FAILED|ignored)$", re.M)
_FAIL_HEAD = re.compile(r"^---- (\S+) stdout ----$", re.M)
_PANIC = re.compile(r"^thread '[^']*'(?: \(\d+\))? panicked at ([^:\n]+):(\d+):(\d+):\n([^\n]*)", re.M)  # the thread id in parens since rust 1.90 (recorded 2026-10-12)
_RUNNING = re.compile(r"^\s+Running (?:tests/|unittests )?(\S+)", re.M)
_COMPILE_ERROR = re.compile(r"^(error(?:\[E\d+\])?: [^\n]+)\n\s+--> ([^:\n]+):(\d+):(\d+)", re.M)
_SOURCE_LINE = re.compile(r"^\s*(\d+) \|(.*)$")  # rustc's span: `168 |         out.push("|---|");`
_LABEL = re.compile(r"^\s*\|[\s|\-]*\^+\s*(.*)$")  # the primary label under it: `|  ---- ^^^^^^^ expected ...`
_COULD_NOT_COMPILE = re.compile(r"^error: could not compile `([^`]+)`(?: \(([^)]+)\))?", re.M)


@dataclass(frozen=True)
class CargoFailure:
    status: str  # FAIL (a test panicked) or ERROR (a file did not compile)
    name: str  # the test's name, or the file for a compile error
    where: str  # the test file (tests/goals_L1.rs) or the crate target
    doc: str  # the goal's sentence when known
    cause: str  # the panic message or the compiler's first error line, cut to CAUSE_CHARS
    place: str  # file:line
    code: str = ""  # D-121: a compile error's source line at its place, stripped, cut to CALL_CHARS
    label: str = ""  # D-121: rustc's primary label under that line, cut to CAUSE_CHARS


def failures(output: str, sentences: dict[str, str] | None = None) -> list[CargoFailure]:
    """Every failed test (with its panic) and every file that failed to compile, in output order."""
    out: list[CargoFailure] = []
    seen_files: set[str] = set()
    for m in _COMPILE_ERROR.finditer(output):
        path = m.group(2)
        if path in seen_files:
            continue
        seen_files.add(path)
        code, label = _code_and_label(output[m.end():], m.group(3))
        out.append(CargoFailure("ERROR", path, path, "", clip(m.group(1), CAUSE_CHARS), f"{path}:{m.group(3)}", code, label))
    heads = list(_FAIL_HEAD.finditer(output))
    for i, h in enumerate(heads):
        body = output[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(output)]
        p = _PANIC.search(body)
        name = h.group(1)
        if p:
            cause = p.group(4).strip() or "panicked"
            tail = body[p.end():].strip().splitlines()[:2]  # assertion details: left/right
            if cause.startswith("assertion") and tail:
                cause += ", " + ", ".join(t.strip() for t in tail)
            out.append(CargoFailure("FAIL", name, p.group(1), (sentences or {}).get(name, ""), clip(cause, CAUSE_CHARS), f"{p.group(1)}:{p.group(2)}"))
        else:
            out.append(CargoFailure("FAIL", name, "", (sentences or {}).get(name, ""), clip(body.strip().splitlines()[0] if body.strip() else "failed", CAUSE_CHARS), ""))
    return out


def _code_and_label(block: str, line: str) -> tuple[str, str]:
    """D-121: from the lines after an error's `-->` place up to its first blank line, the source line numbered `line` and the
    first caret label after it; ("", "") when rustc printed none (a note-only block keeps today's line)."""
    code, label = "", ""
    for raw in block.split("\n\n", 1)[0].splitlines()[1:]:
        if not code:
            s = _SOURCE_LINE.match(raw)
            if s and s.group(1) == line:
                code = clip(s.group(2).strip(), CALL_CHARS)
            continue
        if lab := _LABEL.match(raw):
            label = clip(lab.group(1).strip(), CAUSE_CHARS)
            break
    return code, label


def counts(output: str) -> tuple[int, int] | None:
    """(ran, failed) summed over every `test result:` line; None when cargo ran no test binary."""
    results = _RESULT.findall(output)
    if not results:
        return None
    return sum(int(p) + int(f) for _, p, f, _ in results), sum(int(f) for _, _, f, _ in results)


def parse_statuses(output: str) -> dict[str, str]:
    """test name -> "ok" / "FAILED" / "ignored" from the `test … ... ok` lines (the prove hook's statuses on Rust)."""
    return {name: ("ok" if status == "ok" else status) for name, status in _STATUS.findall(output)}


def _id(f: CargoFailure) -> str:
    return f"{f.where}.{f.name}" if f.where and f.status == "FAIL" else f.name


def failure_ids(output: str) -> list[str]:
    return [_id(f) for f in failures(output)]


def _line(f: CargoFailure) -> str:
    where = f" ({f.where})" if f.status == "FAIL" and f.where else ""
    doc = f' "{f.doc}"' if f.doc else ""
    at = f" · at {f.place}" if f.place else ""
    if f.code:  # D-121: the code at a compile error's place, and rustc's label under it
        at += f": {f.code}" + (f" ({f.label})" if f.label else "")
    return f"- {f.status} {f.name}{where}{doc}: {f.cause}{at}"


def failure_lines(output: str, sentences: dict[str, str] | None = None) -> list[str]:
    return [_line(f) for f in failures(output, sentences)]


def digest(code: int, output: str, label: str | None = None, cmd: str | None = None,
           newly: frozenset[str] = frozenset(), since: str = "", sentences: dict[str, str] | None = None) -> str:
    """The exit line, the counts, one line per failure; newly red failures first (D-095 step B), as the unittest digest."""
    header = f"{label} `{cmd}`: exit {code}" if label else f"exit {code}"
    found = failures(output, sentences)
    c = counts(output)
    if c is None and not found:  # not a test run at all (cargo itself failed before any binary, or another command)
        text = output.strip()
        return f"{header}\n{clip(text, FALLBACK_CHARS)}" if text else header
    ran, failed = c or (0, 0)
    compile_errors = sum(1 for f in found if f.status == "ERROR")
    if not found:
        return f"{header}\n{ran} tests ran, all passed" if code == 0 else f"{header}\n{ran} tests ran, exit {code} without a failing test"
    if c is None:  # cargo stops at a compile error: no test binary ran (recorded on the RustProject copy, 2026-10-12)
        count_line = f"the build failed, no test ran; {compile_errors} file(s) did not compile:"
    else:
        count_line = f"{ran} tests ran, {failed} failed" + (f", {compile_errors} file(s) did not compile" if compile_errors else "") + ":"
    lines = [header, count_line]
    fresh = [f for f in found if _id(f) in newly]
    if fresh:
        lines.append(f"{len(fresh)} newly red {since}".rstrip())
        found = fresh + [f for f in found if _id(f) not in newly]
    lines += [_line(f) + (" (newly red)" if _id(f) in newly else "") for f in found[:MAX_LISTED]]
    if len(found) > MAX_LISTED:
        lines.append(f"- … and {len(found) - MAX_LISTED} more failing tests")
    return "\n".join(lines)


__all__ = ["CargoFailure", "counts", "digest", "failure_ids", "failure_lines", "failures", "parse_statuses"]
