"""D-119 (R-366, R-367): where the thing an edit that did not land refers to is, as located facts.

The record (EXPERIMENTS.md 2026-10-12, "Why the edits do not land"): in both lost first attempts of `pl-think2-e15` the
note named the change (`_REF.fullmatch(src[i:])`) and the `replace` anchored on constants 40-50 lines above it; the
answers were true and placeless. This model acts on located facts (the failing test line, D-083, D-094), not on advice
(D-029). Two answers, facts only (R-128):

- a no-op (`new == old`): the names the note gives, each with its line, inside or outside the `old` it sent;
- a missed `old` (it occurs 0 times): the closest place in the file and the one thing that differs.

Text search only, so it works for any language (Python, Rust). Each answer carries a code for counting (R-083), never
shown. No answer when nothing is found: the caller keeps its own.
"""
from __future__ import annotations

import re

from .editcheck import Finding

NOTE_NAMES = "EDIT-PLACE-NOTE"
MISS = "EDIT-PLACE-MISS"
MAX_NAMES = 3
LINE_CHARS = 90

_BACKTICK = re.compile(r"`([^`\n]{2,60})`")
_CODE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+|\b[A-Za-z]*_\w+\b|\b[A-Za-z_]\w*(?=\()")
_WORD = re.compile(r"\b[A-Za-z_]\w{2,}\b")
_GUTTER = re.compile(r"^\s*(\d+)│ ?")  # D-121: a numbered `read_part` line's gutter (fileview.GUTTER), copied into an `old`


def _code_in(text: str, word: str) -> bool:
    """`word` is used as code in `text`: an attribute, a call, or a definition (a plain word of a note counts only then)."""
    w = re.escape(word)
    return re.search(rf"\.{w}\b|\b{w}\s*\(|\b(?:def|class|fn|struct|enum|let|const)\s+{w}\b|^\s*{w}\s*=", text, re.M) is not None


def note_names(note: str, text: str = "") -> list[str]:
    """Code-like names in a note, in order: backticked words, dotted names, names with `_`, names called with `(`; then
    plain words the file uses as code (r1's note says "use match instead of fullmatch", no backticks)."""
    found = [m.group(1).strip() for m in _BACKTICK.finditer(note)] + [m.group(0) for m in _CODE.finditer(note)]
    found += [m.group(0) for m in _WORD.finditer(note) if text and _code_in(text, m.group(0))]
    out: list[str] = []
    for name in found:
        name = name.split("(")[0].strip()
        if len(name) >= 3 and name not in out:
            out.append(name)
    return out


def _line(text: str, n: int) -> str:
    line = text.splitlines()[n - 1].strip()
    return line[:LINE_CHARS] + ("…" if len(line) > LINE_CHARS else "")


def _span(text: str, old: str) -> tuple[int, int] | None:
    """The 1-based first and last line of `old` in `text`, when it occurs exactly once."""
    if not old or text.count(old) != 1:
        return None
    first = text[:text.index(old)].count("\n") + 1
    return first, first + old.rstrip("\n").count("\n")


def _lines_with(text: str, name: str) -> list[int]:
    """The lines using `name` as a whole word, code lines before comment lines."""
    pat = re.compile(rf"(?<![\w.]){re.escape(name)}(?!\w)" if "." in name else rf"\b{re.escape(name)}\b")
    hits = [i for i, ln in enumerate(text.splitlines(), 1) if pat.search(ln)]
    code = [i for i in hits if not text.splitlines()[i - 1].lstrip().startswith(("#", "//"))]
    hits = code or hits
    if not hits and "." in name:  # `_REF.fullmatch` named, `m = _REF.fullmatch(...)` or `.fullmatch(` in the file
        return _lines_with(text, name.rsplit(".", 1)[1])
    return hits


def named_places(text: str, old: str, note: str, path: str) -> Finding | None:
    """A no-op's answer line: where the names of the note are, against the lines of `old` (None if none is found)."""
    span = _span(text, old)
    where = f"lines {span[0]}–{span[1]}" if span and span[0] != span[1] else (f"line {span[0]}" if span else "")
    parts = []
    for name in note_names(note, text):
        hits = _lines_with(text, name)
        if not hits:
            continue
        outside = [n for n in hits if not span or not span[0] <= n <= span[1]]
        n = (outside or hits)[0]
        rel = ("outside" if outside else "inside") + (f" your `old` ({where})" if where else " your `old`")
        parts.append(f"`{name}`: line {n} of {path} (`{_line(text, n)}`), {rel}")
        if len(parts) == MAX_NAMES:
            break
    return Finding(NOTE_NAMES, "Your note names " + "; ".join(parts) + ".") if parts else None


def closest_place(text: str, old: str, path: str) -> Finding | None:
    """A missed `old`'s answer line: the one place it nearly matches and what differs (None if no place is found)."""
    tl, ol = text.splitlines(), old.splitlines()
    if (found := _gutter_place(text, old, path)) is not None:
        return found
    if "\\n" in old and "\n" not in old and text.count(old.replace("\\n", "\n")) == 1:
        n = text[:text.index(old.replace("\\n", "\n"))].count("\n") + 1
        return Finding(MISS, f"Your `old` has the two characters `\\n` where a line break is meant; with line breaks it "
                             f"matches {path} from line {n}.")
    for norm, what in ((str.rstrip, "only by spaces at the ends of lines"), (str.strip, "only by indentation")):
        hits = _matches(tl, ol, norm)
        if len(hits) == 1:
            return Finding(MISS, f"Your `old` differs from lines {hits[0] + 1}–{hits[0] + len(ol)} of {path} {what}.{_snippet(tl, hits[0], hits[0] + len(ol))}")
    skipped = [(k, j) for k in range(len(tl) - len(ol)) for j in range(1, len(ol))
               if tl[k:k + j] + tl[k + j + 1:k + len(ol) + 1] == ol]
    if len(skipped) == 1:
        k, j = skipped[0]
        return Finding(MISS, f"Lines {k + 1}–{k + len(ol) + 1} of {path} match your `old` except line {k + j + 1} "
                             f"(`{_line(text, k + j + 1)}`), which your `old` leaves out.{_snippet(tl, k, k + len(ol) + 1)}")
    return _first_difference(text, tl, ol, path)


def short_file_hint(text: str, path: str, max_lines: int = 40) -> Finding | None:
    """When `closest_place` finds no match on a short file, inline the whole file so the model stops guessing."""
    tl = text.splitlines()
    return Finding(MISS, f"No line in {path} matched your `old`. Full file ({len(tl)} lines):\n" + "\n".join(tl)) if 0 < len(tl) <= max_lines else None


def _snippet(tl: list[str], start: int, end: int) -> str:
    hi = min(len(tl), start + min(20, max(1, end - start)))
    body = "\n".join(tl[max(0, start):hi])
    return f"\nActual lines {start + 1}–{hi}:\n{body}" if body else ""


def _gutter_place(text: str, old: str, path: str) -> Finding | None:
    """D-121: an `old` whose lines start with a numbered `read_part` answer's gutter (`168│ `); where its text is without them."""
    lines = [x for x in old.splitlines() if x.strip()]
    if not lines or not all(_GUTTER.match(x) for x in lines):
        return None
    bare = "\n".join(_GUTTER.sub("", x, count=1) for x in old.splitlines())
    first = _GUTTER.match(lines[0]).group(1)
    where = (f"; without them it matches {path} from line {text[:text.index(bare)].count(chr(10)) + 1}"
             if text.count(bare) == 1 else "")
    return Finding(MISS, f"Your `old` starts its lines with the numbers of a `read_part` answer (`{first}│ `); "
                         f"the file's lines have no numbers{where}.")


def _matches(tl: list[str], ol: list[str], norm) -> list[int]:
    want = [norm(x) for x in ol]
    return [k for k in range(len(tl) - len(ol) + 1) if [norm(x) for x in tl[k:k + len(ol)]] == want] if ol else []


def _first_difference(text: str, tl: list[str], ol: list[str], path: str) -> Finding | None:
    """The first line of `old` found once in the file (by its stripped text) and the first line after it that differs."""
    first = next((i for i, x in enumerate(ol) if x.strip()), None)
    if first is None:
        return None
    starts = [k for k, x in enumerate(tl) if x.strip() == ol[first].strip()]
    if len(starts) != 1:
        return None
    k = starts[0] - first
    if k < 0:
        return None
    for i, want in enumerate(ol):
        at = k + i
        if at >= len(tl) or tl[at].strip() != want.strip():
            got = f"`{_line(text, at + 1)}`" if 0 <= at < len(tl) else "the end of the file"
            return Finding(MISS, f"Your `old` matches {path} from line {k + 1} up to line {at}; at line {at + 1} the file has "
                                 f"{got}, your `old` has `{want.strip()[:LINE_CHARS]}`.{_snippet(tl, k, max(at + 2, k + len(ol)))}")
    return None


__all__ = ["MISS", "NOTE_NAMES", "closest_place", "named_places", "note_names", "short_file_hint"]
