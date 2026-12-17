"""Split markdown into blocks, the unit that gets an anchor (ANC-1 step 2).

One block per paragraph, per list, per table, per fenced code block. Headings become blocks of kind
'heading', which get no anchor. Code does this, never the model, so coverage is 100% (D-009).
"""
from __future__ import annotations

import re

_LIST_ITEM = re.compile(r"^\s{0,3}([-*+]|\d+[.)])\s+")
_HEADING = re.compile(r"^#{1,6}\s")
_FENCE = re.compile(r"^\s{0,3}(```|~~~)")


def _kind(line: str) -> str:
    if _HEADING.match(line):
        return "heading"
    if _LIST_ITEM.match(line):
        return "list"
    if line.lstrip().startswith("|"):
        return "table"
    return "para"


def split_markdown(text: str) -> list[tuple[str, str]]:
    """Return [(kind, text)] in order; kinds: para, list, table, code, heading."""
    blocks: list[tuple[str, str]] = []
    cur: list[str] = []
    cur_kind = ""

    def flush() -> None:
        nonlocal cur, cur_kind
        body = "\n".join(cur).strip("\n")
        if body.strip():
            blocks.append((cur_kind, body))
        cur, cur_kind = [], ""

    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        fence = _FENCE.match(line)
        if fence:  # a fenced code block runs to its closing fence, blank lines included
            flush()
            code = [line]
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith(fence.group(1)):
                code.append(lines[i])
                i += 1
            if i < len(lines):
                code.append(lines[i])
            blocks.append(("code", "\n".join(code)))
            i += 1
            continue
        if not line.strip():
            # a blank line ends a paragraph or table; a list continues if the next line is an item
            nxt = next((l for l in lines[i + 1:] if l.strip()), "")
            if not (cur_kind == "list" and (_LIST_ITEM.match(nxt) or nxt.startswith(("  ", "\t")))):
                flush()
            i += 1
            continue
        kind = _kind(line)
        if kind == "heading":
            flush()
            blocks.append(("heading", line.strip()))
        elif cur_kind == "list" and (kind == "list" or line.startswith((" ", "\t"))):
            cur.append(line)  # next item or a continuation line
        elif cur_kind == "table" and kind == "table":
            cur.append(line)
        elif cur_kind == "para" and kind == "para":
            cur.append(line)
        else:
            flush()
            cur, cur_kind = [line], kind
        i += 1
    flush()
    return blocks


# -- one-liners (FEED-7, D-037) -------------------------------------------------------------------
# Identifiers a one-liner must not drop: the specific names a later step may need to ask for.
_IDENT = re.compile(
    r"`[^`\n]{1,60}`"                       # anything in backticks
    r"|\b(?:EV|[DSCQAFPT])-\d{3,4}\b"       # record and step ids
    r"|\[?\b[a-z][a-z0-9_]*\.\d+(?:-\d+)?\]?"  # anchors like auth.47
    r"|\b[\w-]+(?:/[\w.-]+)*\.(?:py|toml|md|json|txt|sh|js|ts)\b"  # file paths
    r"|\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+\b"  # dotted names (module.attr)
    r"|\b[a-z]+_[a-z0-9_]+\b"               # snake_case names
    r"|\b[A-Z][a-z]+(?:[A-Z][a-z0-9]*)+\b"  # CamelCase names
    r"|\b[A-Z][A-Z0-9_]{2,}\b"              # CONSTANTS and error kinds
    r"|#[A-Z/0-9]+[!?]"                     # spreadsheet error codes like #DIV/0!
    r"|\b\d+(?:\.\d+)?\b"                   # numbers
)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s|\n")


def identifiers(text: str) -> list[str]:
    """The identifiers in a text, in order, without duplicates."""
    seen: dict[str, None] = {}
    for m in _IDENT.finditer(text):
        seen.setdefault(m.group().strip("`[]"), None)
    return list(seen)


def first_sentence(text: str, limit: int = 120) -> str:
    text = text.strip()
    m = _SENTENCE_END.search(text)
    return (text[: m.start()] if m else text)[:limit].strip()


def one_liner(text: str, limit: int = 200) -> str:
    """First sentence plus the identifiers it would otherwise drop (D-037), within `limit` chars."""
    head = first_sentence(text, limit=min(120, limit))
    extra = [i for i in identifiers(text) if i not in head]
    if not extra:
        return head
    out = head + " · ids:"
    for ident in extra:
        if len(out) + len(ident) + 2 > limit:
            break
        out += f" {ident},"
    return out.rstrip(",")
