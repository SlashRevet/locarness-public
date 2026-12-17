#@ file-since E07
"""Sheet: cells holding numbers, text, or formulas."""
from __future__ import annotations

#@ when since E10
import csv
import io
#@ end
import re
from decimal import Decimal

#@ when since E08
from . import errors
#@ end
#@ when range E08 E16
#|from .ast import refs_in
#@ end
#@ when since E16
from .ast import BinOp, Call, ErrorLit, Neg, Num, Range, Ref, Str, refs_in
#@ end
from .evaluate import evaluate
#@ when since E10
from .format import format_value
#@ end
from .parser import parse
#@ when until E08
#|from .refs import parse_ref
#@ end
#@ when since E08
from .refs import parse_ref, ref_name
#@ end

_NUMBER = re.compile(r"\s*[+-]?(\d+(\.\d*)?|\.\d+)\s*")


class Sheet:
    def __init__(self) -> None:
        self._raw: dict[tuple[int, int], str] = {}
        self._formula: dict[tuple[int, int], object] = {}
#@ when since E08
        self._evaluating: set[tuple[int, int]] = set()
#@ end
#@ when since E18
        self._undo: list[tuple[tuple[int, int], str]] = []
        self._redo: list[tuple[tuple[int, int], str]] = []
#@ end

    def set(self, ref: str, raw: str) -> None:
        """Set a cell's input. '=...' is a formula, a number literal is a number, else text.

        An empty string clears the cell. A formula with a syntax error raises SheetSyntaxError
        and leaves the cell unchanged.
        """
        key = parse_ref(ref)
#@ when since E18
        old_raw = self._raw.get(key, "")
#@ end
        if raw == "":
            self._raw.pop(key, None)
            self._formula.pop(key, None)
#@ when since E18
            self._record(key, old_raw)
#@ end
            return
        if raw.startswith("="):
            self._formula[key] = parse(raw[1:])
        else:
            self._formula.pop(key, None)
        self._raw[key] = raw
#@ when since E18
        self._record(key, old_raw)
#@ end

    def raw(self, ref: str) -> str:
        return self._raw.get(parse_ref(ref), "")

    def get(self, ref: str):
        value = self._value(parse_ref(ref))
        return Decimal(0) if value is None else value
#@ when since E08

    def precedents(self, ref: str) -> set[str]:
        """Names of the cells the cell's formula refers to directly."""
        tree = self._formula.get(parse_ref(ref))
        if tree is None:
            return set()
        return {ref_name(col, row) for col, row in refs_in(tree)}
#@ end
#@ when since E16

    def copy(self, src: str, dst: str) -> None:
        """Copy a cell's input to another cell, shifting relative references by dst - src.

        Absolute parts ('$') of a reference stay. A reference that would move before column A or
        row 1 becomes the literal '#REF!' in the copied formula text. Copying an empty cell clears
        the destination; a non-formula input is copied unchanged.
        """
        src_key = parse_ref(src)
        dst_key = parse_ref(dst)
        raw = self._raw.get(src_key)
        if raw is None:
            self.set(dst, "")
            return
        if src_key not in self._formula:
            self.set(dst, raw)
            return
        dcol = dst_key[0] - src_key[0]
        drow = dst_key[1] - src_key[1]
        self.set(dst, "=" + _unparse(self._formula[src_key], dcol, drow))
#@ end
#@ when range E10 E20
#|
#|    def to_csv(self) -> str:
#|        """Computed values of the rectangle from A1 to the last used cell, formatted for display."""
#|        if not self._raw:
#|            return ""
#|        max_col = max(col for col, _ in self._raw)
#|        max_row = max(row for _, row in self._raw)
#|        buf = io.StringIO()
#|        writer = csv.writer(buf, lineterminator="\n")
#|        for row in range(max_row + 1):
#|            writer.writerow(
#|                [
#|                    format_value(self.get(ref_name(col, row))) if (col, row) in self._raw else ""
#|                    for col in range(max_col + 1)
#|                ]
#|            )
#|        return buf.getvalue()
#|
#|    @classmethod
#|    def from_csv(cls, text: str) -> Sheet:
#|        """Load each non-empty field as cell input (so '=...' fields become formulas)."""
#|        sheet = cls()
#|        for row, fields in enumerate(csv.reader(io.StringIO(text))):
#|            for col, field in enumerate(fields):
#|                if field != "":
#|                    sheet.set(ref_name(col, row), field)
#|        return sheet
#@ end
#@ when since E20

    def to_csv(self, delimiter: str = ",", decimal: str = ".") -> str:
        """Computed values of the rectangle from A1 to the last used cell, formatted for display.

        With `decimal` other than '.', a numeric value is written with that decimal separator
        (text and error codes are written unchanged). Fields containing `delimiter` are quoted.
        """
        if not self._raw:
            return ""
        max_col = max(col for col, _ in self._raw)
        max_row = max(row for _, row in self._raw)
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
        for row in range(max_row + 1):
            writer.writerow([_field(self, col, row, decimal) for col in range(max_col + 1)])
        return buf.getvalue()

    @classmethod
    def from_csv(cls, text: str, delimiter: str = ",", decimal: str = ".") -> Sheet:
        """Load each non-empty field as cell input (so '=...' fields become formulas).

        With `decimal` other than '.', a field that is a number once `decimal` is read as the
        decimal point is loaded as that number; everything else (including formulas) is unchanged.
        """
        sheet = cls()
        for row, fields in enumerate(csv.reader(io.StringIO(text), delimiter=delimiter)):
            for col, field in enumerate(fields):
                if field == "":
                    continue
                if decimal != "." and not field.startswith("="):
                    converted = field.replace(decimal, ".")
                    if _NUMBER.fullmatch(converted):
                        field = converted
                sheet.set(ref_name(col, row), field)
        return sheet
#@ end
#@ when since E18

    def undo(self) -> bool:
        """Revert the last set (including a clear) or copy. False if there is nothing to undo."""
        if not self._undo:
            return False
        key, old_raw = self._undo.pop()
        self._redo.append((key, self._raw.get(key, "")))
        self._apply(key, old_raw)
        return True

    def redo(self) -> bool:
        """Re-apply the last undone change. False if there is nothing to redo."""
        if not self._redo:
            return False
        key, new_raw = self._redo.pop()
        self._undo.append((key, self._raw.get(key, "")))
        self._apply(key, new_raw)
        return True

    def _record(self, key: tuple[int, int], old_raw: str) -> None:
        self._undo.append((key, old_raw))
        self._redo.clear()

    def _apply(self, key: tuple[int, int], raw: str) -> None:
        """Set a cell's raw input directly, bypassing undo/redo recording."""
        if raw == "":
            self._raw.pop(key, None)
            self._formula.pop(key, None)
            return
        if raw.startswith("="):
            self._formula[key] = parse(raw[1:])
        else:
            self._formula.pop(key, None)
        self._raw[key] = raw
#@ end
#@ when since E19

    def dependents(self, ref: str) -> set[str]:
        """Names of the cells whose formula refers to `ref` directly (ranges included)."""
        target = parse_ref(ref)
        return {ref_name(*key) for key, tree in self._formula.items() if target in refs_in(tree)}

    def recalc_order(self) -> list[str]:
        """Formula cells, each placed after every formula cell it depends on.

        Cells on a cycle, and cells that depend (directly or transitively) on one, are left out.
        Ties -- cells with no ordering constraint between them -- are broken by row, then column.
        """
        keys = sorted(self._formula, key=lambda k: (k[1], k[0]))
        deps = {
            key: sorted(
                {p for p in refs_in(self._formula[key]) if p in self._formula},
                key=lambda p: (p[1], p[0]),
            )
            for key in keys
        }
        state: dict[tuple[int, int], str] = {}
        order: list[tuple[int, int]] = []

        def visit(key: tuple[int, int]) -> bool:
            """True if `key` is on a cycle or depends on one."""
            st = state.get(key)
            if st == "done":
                return False
            if st == "bad":
                return True
            if st == "visiting":
                state[key] = "bad"
                return True
            state[key] = "visiting"
            bad = False
            for p in deps[key]:
                if visit(p):
                    bad = True
            state[key] = "bad" if bad else "done"
            if not bad:
                order.append(key)
            return bad

        for key in keys:
            visit(key)
        return [ref_name(*k) for k in order]
#@ end

    def _value(self, key: tuple[int, int]):
        """A cell's value, or None if the cell is empty."""
        raw = self._raw.get(key)
        if raw is None:
            return None
        if key in self._formula:
#@ when until E08
#|            return evaluate(self._formula[key], self._resolve)
#@ end
#@ when since E08
            if key in self._evaluating:
                return errors.CYCLE
            self._evaluating.add(key)
            try:
                return evaluate(self._formula[key], self._resolve)
            finally:
                self._evaluating.discard(key)
#@ end
        if _NUMBER.fullmatch(raw):
            return Decimal(raw.strip())
        return raw

    def _resolve(self, col: int, row: int):
        return self._value((col, row))
#@ when since E16


def _shift_ref(ref: Ref, dcol: int, drow: int) -> Ref | None:
    """Shift a Ref's relative parts by (dcol, drow); absolute parts stay. None if out of bounds."""
    col = ref.col if ref.col_abs else ref.col + dcol
    row = ref.row if ref.row_abs else ref.row + drow
    if col < 0 or row < 0:
        return None
    return Ref(col, row, ref.col_abs, ref.row_abs)


def _ref_text(ref: Ref) -> str:
    name = ref_name(ref.col, ref.row)
    letters = name.rstrip("0123456789")
    digits = name[len(letters):]
    col_dollar = "$" if ref.col_abs else ""
    row_dollar = "$" if ref.row_abs else ""
    return f"{col_dollar}{letters}{row_dollar}{digits}"


def _unparse(node, dcol: int, drow: int) -> str:
    """Formula text for `node` after shifting its relative references by (dcol, drow).

    Every operator application is fully parenthesized, so the result always re-parses to a tree
    with the same shape, regardless of operator precedence.
    """
    if isinstance(node, Num):
        return format(node.value, "f")
    if isinstance(node, Str):
        return '"' + node.value.replace('"', '""') + '"'
    if isinstance(node, ErrorLit):
        return node.code
    if isinstance(node, Neg):
        return "-(" + _unparse(node.operand, dcol, drow) + ")"
    if isinstance(node, BinOp):
        return "(" + _unparse(node.left, dcol, drow) + node.op + _unparse(node.right, dcol, drow) + ")"
    if isinstance(node, Ref):
        shifted = _shift_ref(node, dcol, drow)
        return "#REF!" if shifted is None else _ref_text(shifted)
    if isinstance(node, Range):
        # A range has no syntax for "one end is #REF!": an out-of-bounds endpoint turns the
        # WHOLE range into the literal #REF! (it then re-parses as an ErrorLit, not a Range).
        start = _shift_ref(node.start, dcol, drow)
        end = _shift_ref(node.end, dcol, drow)
        if start is None or end is None:
            return "#REF!"
        return f"{_ref_text(start)}:{_ref_text(end)}"
    if isinstance(node, Call):
        args = ",".join(_unparse(a, dcol, drow) for a in node.args)
        return f"{node.name}({args})"
    raise TypeError(f"cannot copy node: {node!r}")
#@ end
#@ when since E20


def _field(sheet: Sheet, col: int, row: int, decimal: str) -> str:
    """A to_csv field for (col, row): "" if unused, else its computed value, decimal-converted."""
    if (col, row) not in sheet._raw:
        return ""
    value = sheet.get(ref_name(col, row))
    text = format_value(value)
    if decimal != "." and isinstance(value, Decimal):
        text = text.replace(".", decimal)
    return text
#@ end
