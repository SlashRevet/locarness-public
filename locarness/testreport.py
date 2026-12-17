"""D-083: a check's result as the model sees it, built by code from the raw unittest output.

The model must know *which* tests failed and *why*; a traceback tells it neither, and a head-and-tail cut of
the raw dump hides the verdicts that sit in the middle (pl-regress2-r1: 750+750 characters of a 717k result,
every proof verdict in the cut; read in full on 2026-10-07). So the result is a digest:

    exit 1                                              <- the exit line keeps its shape (the trace tools read it)
    27 tests ran, 3 failed:
    - ERROR test_precedents (tests.test_e08_cycles.TestE08Cycles): AttributeError: 'Sheet' object has no attribute 'precedents'
    - ERROR test_g1_direct_cycle (tests_proof.test_E08.ProveE08) "A cell whose formula depends on itself ...": RecursionError: ...

One line per failing test: status, name, where it lives, its goal sentence when it has one (a proof's
docstring), the exception line, and the test's own line that made the call (D-094): the raise site alone never
showed the input that failed (R-030: `A$1` in 21 E15 losses). Bounded by construction: at most MAX_LISTED
failures per check, each cause cut to CAUSE_CHARS, each call to CALL_CHARS. Output that is not unittest's (a
crash before any test ran) is shown clipped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .sandbox import clip

MAX_LISTED = 12  # failing tests listed per check; the rest is a count
CAUSE_CHARS = 160
CALL_CHARS = 120  # D-094: the test's calling line
_PARSE_ERRORS = ("SyntaxError", "IndentationError", "TabError")  # D-098: the failure names its source line
# a frame line's rest after the number: empty for the place of a parse error, ", in f" for a code frame
_FRAME_LINE = re.compile(r'^[ \t]*File "[^"]+", line \d+([^\n]*)$', re.M)
FALLBACK_CHARS = 1500  # non-unittest output: head and tail, as before D-083

_RAN = re.compile(r"^Ran (\d+) tests?", re.M)
# "FAIL: test_x (pkg.mod.Class.test_x)" + optional subtest params, then an optional docstring line, then the dashes
_HEAD = re.compile(r"^(FAIL|ERROR): (\S+) \(([\w.]+)\)(?P<sub>[^\n]*)\n(?:(?P<doc>(?!-{20})[^\n]*)\n)?-{20,}\n", re.M)
_CAUSE = re.compile(r"^[A-Za-z_][\w.]*(?:Error|Exception|Warning|Exit|Interrupt|Failed|Timeout)\b.*$", re.M)
_END = re.compile(r"^-{20,}\nRan \d+ tests?", re.M)
# a traceback frame: path, line, and the source line under it (4 spaces in; caret lines are deeper); the last one is the site
_FRAME = re.compile(r'^[ \t]*File "(?:/workspace/)?([^"]+)", line (\d+)[^\n]*(?:\n {4}(\S[^\n]*))?', re.M)


@dataclass(frozen=True)
class Failure:
    status: str  # FAIL or ERROR
    name: str  # the test method (or the module, for an import error)
    where: str  # the id without the method: pkg.module.Class
    doc: str  # the docstring's first line, "" if none
    cause: str  # the exception line, cut to CAUSE_CHARS, then where it was raised
    call: str = ""  # D-094: the test's own line that made the call, as the line appends it; "" without one


def failures(output: str) -> list[Failure]:
    """Every failing test of a unittest run, in output order, with its cause."""
    heads = list(_HEAD.finditer(output))
    end = _END.search(output)
    stop = end.start() if end else len(output)
    out: list[Failure] = []
    for i, h in enumerate(heads):
        body_end = heads[i + 1].start() if i + 1 < len(heads) else stop
        body, where = output[h.end():body_end], _where(h.group(3), h.group(2))
        frames = _FRAME.findall(body)
        out.append(Failure(h.group(1), h.group(2) + (h.group("sub") or ""), where,
                           (h.group("doc") or "").strip(), _cause(body, frames), _call(frames, _test_file(where))))
    return out


def digest(code: int, output: str, label: str | None = None, cmd: str | None = None,
           newly: frozenset[str] = frozenset(), since: str = "") -> str:
    """The model-facing result of one check: the exit line, the counts, one line per failing test. D-095 step B: the
    failures in `newly` (failing now, not at the previous check) come first, each marked, under one count line whose
    tail `since` names that check (e.g. "since the check at step 3 (edits at steps 4–8)")."""
    header = f"{label} `{cmd}`: exit {code}" if label else f"exit {code}"
    ran = _RAN.search(output)
    if ran is None:  # not a unittest run (crashed before the runner, or another command): bounded raw view
        text = output.strip()
        return f"{header}\n{clip(text, FALLBACK_CHARS)}" if text else header
    found = failures(output)
    if not found:
        return f"{header}\n{ran.group(1)} tests ran, all passed" if code == 0 else f"{header}\n{ran.group(1)} tests ran, exit {code} without a failing test"
    lines = [header, f"{ran.group(1)} tests ran, {len(found)} failed:"]
    fresh = [f for f in found if _id(f) in newly]
    if fresh:
        lines.append(f"{len(fresh)} newly red {since}".rstrip())
        found = fresh + [f for f in found if _id(f) not in newly]
    lines += [_line(f) + (" (newly red)" if _id(f) in newly else "") for f in found[:MAX_LISTED]]
    if len(found) > MAX_LISTED:
        lines.append(f"- … and {len(found) - MAX_LISTED} more failing tests")
    return "\n".join(lines)


def _id(f: Failure) -> str:
    """A failure's test id, as the check history keeps it (`run_actions._ids`)."""
    return f"{f.where}.{f.name}"


def failure_lines(output: str) -> list[str]:
    """Every failing test's digest line, as the model sees it (D-100: the history keeps them)."""
    return [_line(f) for f in failures(output)]


def _line(f: Failure) -> str:
    doc = f' "{f.doc}"' if f.doc else ""
    return f"- {f.status} {f.name} ({f.where}){doc}: {f.cause}{f.call}"


def _where(test_id: str, name: str) -> str:
    return test_id[: -len(name) - 1] if test_id.endswith("." + name) else test_id


def _cause(body: str, frames: list[tuple[str, str, str]]) -> str:
    """The exception line of a failure block (the last line naming an error, else the last non-empty line), then
    where it was raised: the traceback's last frame as `path:line`. Without it, pl-inv-r1 E13 read "SyntaxError
    ... (detected at line 46)" and searched the test files for line 46; the error was in sheet/tokens.py."""
    lines = [ln for ln in body.strip().splitlines() if ln.strip()]
    named = [ln for ln in lines if _CAUSE.match(ln)]
    pick = (named or lines or ["(no message)"])[-1].strip()
    pick = pick if len(pick) <= CAUSE_CHARS else pick[: CAUSE_CHARS - 1] + "…"
    if not frames:
        return pick
    site = f"{pick} at {frames[-1][0]}:{frames[-1][1]}"
    last = _FRAME_LINE.findall(body)
    if pick.split(":", 1)[0].rsplit(".", 1)[-1] in _PARSE_ERRORS and frames[-1][2] and last and not last[-1].strip():
        return f"{site}: {frames[-1][2][:CALL_CHARS]}"  # D-098: the line itself, as Python prints it (E13's '"":)
    return site


def _test_file(where: str) -> str:
    """The failing test's module file from unittest's id: `tests.test_e15.Class` -> `tests/test_e15.py` (R-041: any test
    directory, `tests_model/` included, with no list to keep). An import error's id names the loader, matching no frame."""
    return where.rsplit(".", 1)[0].replace(".", "/") + ".py" if "." in where else ""


def _call(frames: list[tuple[str, str, str]], test_file: str) -> str:
    """D-094: the innermost frame in the test's own file, with its source line, so the model sees the input that failed
    (`parse("A$1")`), not only the raise site. When the test's line is itself the site (a failed assertion), only the
    source follows the site (R-040). "" when no frame lies in the test's file (an import error): the line is unchanged."""
    mine = [f for f in frames if f[0] == test_file and f[2]]
    if not mine:
        return ""
    path, line, src = mine[-1]
    src = src if len(src) <= CALL_CHARS else src[: CALL_CHARS - 1] + "…"
    return f": {src}" if (path, line) == frames[-1][:2] else f" · called from {path}:{line}: {src}"


__all__ = ["CALL_CHARS", "CAUSE_CHARS", "FALLBACK_CHARS", "MAX_LISTED", "Failure", "digest", "failure_lines", "failures"]
