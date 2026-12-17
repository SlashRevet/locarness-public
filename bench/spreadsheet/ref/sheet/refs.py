#@ file-since E06
"""Cell references: 'B3' <-> (col, row), both 0-based."""
from __future__ import annotations

import re

from .errors import SheetSyntaxError

_REF = re.compile(r"([A-Za-z]{1,3})([1-9]\d*)")


def parse_ref(name: str) -> tuple[int, int]:
    m = _REF.fullmatch(name)
    if not m:
        raise SheetSyntaxError(f"not a cell reference: {name!r}")
    col = 0
    for ch in m.group(1).upper():
        col = col * 26 + (ord(ch) - ord("A") + 1)
    return col - 1, int(m.group(2)) - 1


def ref_name(col: int, row: int) -> str:
    if col < 0 or row < 0:
        raise ValueError("col and row must be >= 0")
    letters = ""
    n = col + 1
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(ord("A") + rem) + letters
    return f"{letters}{row + 1}"
