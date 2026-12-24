"""ONBOARD-1 unit 5, the comment source (D-107, R-062): a source comment that gives a reason is a candidate.

The comment marker follows the file's language; a block of adjacent comment lines is one candidate (D-216: a sentence cut over
two lines was two candidates, one of them half a sentence), kept when any of its lines carries a reason word (a TODO or FIXME
only when it says why). The first COMMENT_CAP are kept and the total reported. Test files are left to the test
source. The reading is line-based and literal: a marker inside a string can produce a false candidate, and candidates
are for the owner to confirm or reject, so a false one costs a glance, not a decision.
"""
from __future__ import annotations

import re
from pathlib import Path

from .shape import Shape
from .src_tests import test_files

MARKERS = {".py": "#", ".rb": "#", ".rs": "//", ".go": "//", ".ts": "//", ".tsx": "//", ".js": "//", ".java": "//",
           ".c": "//", ".cpp": "//", ".cs": "//", ".kt": "//", ".swift": "//", ".lua": "--"}
REASON = re.compile(r"\b(because|so that|instead of|deliberately|intentionally|on purpose|must not|never|do not|don't)\b", re.I)
COMMENT_CAP = 2000


def comment_text(line: str, marker: str) -> str | None:
    """The comment part of a line, or None when the line has no comment (a marker inside a string may fool this)."""
    at = line.find(marker)
    if at < 0:
        return None
    return line[at + len(marker):].lstrip("/!# ").strip()


BLOCK_LINES = 12  # a block keeps at most this many lines' text (the rest of a longer one is not a second candidate)
BLOCK_CHARS = 600


def comment_blocks(path: str, source: str) -> list[tuple[int, int, str]]:
    """D-216: (first line, last line, text) of every block of adjacent comment lines, the lines' text joined by a space so a sentence
    stays whole; a block is kept when any of its lines holds a reason word. A longer block is cut at its bound, never split in two."""
    marker = MARKERS.get(Path(path).suffix)
    if not marker:
        return []
    blocks, run = [], []

    def flush() -> None:
        if run and any(REASON.search(t) for _, t in run):
            joined = " ".join(t for _, t in run[:BLOCK_LINES])
            blocks.append((run[0][0], run[-1][0], joined if len(joined) <= BLOCK_CHARS else joined[:BLOCK_CHARS - 1] + "…"))
        run.clear()
    for n, line in enumerate(source.splitlines(), 1):
        text = comment_text(line, marker)
        if text and line.lstrip().startswith(marker):  # a comment-only line continues the block
            run.append((n, text))
            continue
        flush()
        if text:  # a comment after code is a block of its own: it explains that line, not the comment below it
            run.append((n, text))
            flush()
    flush()
    return blocks


def block_ref(path: str, first: int, last: int) -> str:
    """A block's place: `file:first`, or `file:first-last` when it spans lines (a one-line block keeps today's `file:line`)."""
    return f"{path}:{first}" + (f"-{last}" if last != first else "")


def comment_findings(root: Path, shape: Shape):
    from .inventory import Finding
    skip = set(test_files(shape))
    found, total = [], 0
    for f in shape.files:
        if f in skip or Path(f).suffix not in MARKERS:
            continue
        try:
            source = (root / f).read_text(errors="replace", encoding="utf-8")
        except OSError:
            continue
        for first, last, text in comment_blocks(f, source):
            total += 1
            if len(found) < COMMENT_CAP:
                found.append(Finding("comment", text[:120], text, block_ref(f, first, last), (f,), units=last - first + 1))
    return found, total


__all__ = ["BLOCK_CHARS", "BLOCK_LINES", "COMMENT_CAP", "MARKERS", "REASON", "block_ref", "comment_blocks", "comment_findings", "comment_text"]
