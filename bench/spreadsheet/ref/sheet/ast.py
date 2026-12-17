#@ file-since E02
"""Syntax tree nodes. Nodes are immutable and compare by value."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
#@ when since E08
from typing import Iterator
#@ end


@dataclass(frozen=True)
class Num:
    value: Decimal


@dataclass(frozen=True)
class Neg:
    operand: Node


@dataclass(frozen=True)
class BinOp:
    op: str  # one of + - * / ^
    left: Node
    right: Node
#@ when since E06


@dataclass(frozen=True)
class Ref:
    col: int  # 0-based: column A = 0
    row: int  # 0-based: row 1 = 0
#@ end
#@ when since E15
    col_abs: bool = False  # True for a '$' before the column letters
    row_abs: bool = False  # True for a '$' before the row number
#@ end
#@ when since E09


@dataclass(frozen=True)
class Range:
    start: Ref
    end: Ref


@dataclass(frozen=True)
class Call:
    name: str  # upper case
    args: tuple
#@ end
#@ when since E13


@dataclass(frozen=True)
class Str:
    value: str
#@ end
#@ when since E16


@dataclass(frozen=True)
class ErrorLit:
    code: str  # currently only "#REF!"
#@ end


#@ when until E06
#|Node = Num | Neg | BinOp
#@ end
#@ when range E06 E09
#|Node = Num | Neg | BinOp | Ref
#@ end
#@ when range E09 E13
#|Node = Num | Neg | BinOp | Ref | Range | Call
#@ end
#@ when range E13 E16
#|Node = Num | Neg | BinOp | Ref | Range | Call | Str
#@ end
#@ when since E16
Node = Num | Neg | BinOp | Ref | Range | Call | Str | ErrorLit
#@ end
#@ when since E09


def cells_in(rng: Range) -> Iterator[tuple[int, int]]:
    """All (col, row) cells of a range, row by row; the corners may be given in any order."""
    c0, c1 = sorted((rng.start.col, rng.end.col))
    r0, r1 = sorted((rng.start.row, rng.end.row))
    for row in range(r0, r1 + 1):
        for col in range(c0, c1 + 1):
            yield col, row
#@ end
#@ when since E08


def refs_in(node: Node) -> Iterator[tuple[int, int]]:
    """Every (col, row) a formula refers to directly."""
    if isinstance(node, Ref):
        yield node.col, node.row
    elif isinstance(node, BinOp):
        yield from refs_in(node.left)
        yield from refs_in(node.right)
    elif isinstance(node, Neg):
        yield from refs_in(node.operand)
#@ end
#@ when since E09
    elif isinstance(node, Range):
        yield from cells_in(node)
    elif isinstance(node, Call):
        for arg in node.args:
            yield from refs_in(arg)
#@ end
