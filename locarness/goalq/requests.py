"""D-217, the request of an item as its document has it: the blockquote under "The request the model reads:" of the item's heading (a slice's heading holds the blockquote itself).

`docs/RUST_PROJECT_ITEMS.md` holds each item as `## L1 — …` (or `### L9a — …`), and under it the request word for word. The fill step takes its request from here
so that the model reads what the item's run read.
"""
from __future__ import annotations

import re

MARK = "**The request the model reads:**"


def request_of(text: str, item: str) -> str:
    """The item's request, its blockquote with the `> ` taken off; ValueError when the item or its request is not in the document."""
    heading = re.search(rf"^#{{2,3}} {re.escape(item)}\b[^\n]*$", text, re.M)
    if not heading:
        raise ValueError(f"no heading for item {item!r}")
    rest = text[heading.end():]
    nxt = re.search(r"^#{2,3} ", rest, re.M)
    section = rest[:nxt.start()] if nxt else rest
    at = section.find(MARK)
    lines = []
    for line in section[at + len(MARK) if at >= 0 else 0:].lstrip("\n").split("\n"):  # a slice's heading holds its blockquote with no marker line
        if not line.startswith(">"):
            if lines:
                break
            continue
        lines.append(line[2:] if line.startswith("> ") else line[1:])
    if not lines:
        raise ValueError(f"item {item!r} has no request (a blockquote under its heading)")
    return "\n".join(lines).strip()


__all__ = ["MARK", "request_of"]
