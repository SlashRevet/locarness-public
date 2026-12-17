#@ file-since E03
"""Evaluator: syntax tree -> value. All numbers are Decimal."""
from __future__ import annotations

from decimal import Decimal
#@ when since E14
from decimal import ROUND_HALF_UP
#@ end

#@ when since E04
from . import errors
#@ end
#@ when until E06
#|from .ast import BinOp, Neg, Num
#@ end
#@ when range E06 E09
#|from .ast import BinOp, Neg, Num, Ref
#@ end
#@ when range E09 E13
#|from .ast import BinOp, Call, Neg, Num, Range, Ref, cells_in
#|from .functions import apply_function
#@ end
#@ when range E13 E16
#|from .ast import BinOp, Call, Neg, Num, Range, Ref, Str, cells_in
#|from .functions import apply_function
#@ end
#@ when since E16
from .ast import BinOp, Call, ErrorLit, Neg, Num, Range, Ref, Str, cells_in
from .functions import apply_function
#@ end
#@ when since E13
from .format import format_value
#@ end
#@ when since E11
_COMPARE_OPS = ("=", "<>", "<", "<=", ">", ">=")
#@ end


#@ when until E06
#|def evaluate(node):
#@ end
#@ when since E06
def evaluate(node, resolve=None):
    """Evaluate a syntax tree.

    `resolve(col, row)` returns a cell's value (Decimal, str, or ErrorValue), or None for an empty
    cell, which counts as 0. Without a resolver every reference evaluates to #REF!.
    """
#@ end
    if isinstance(node, Num):
        return node.value
#@ when since E13
    if isinstance(node, Str):
        return node.value
#@ end
#@ when since E16
    if isinstance(node, ErrorLit):
        return errors.ErrorValue(node.code)
#@ end
#@ when since E06
    if isinstance(node, Ref):
        if resolve is None:
            return errors.REF
        value = resolve(node.col, node.row)
        return Decimal(0) if value is None else value
#@ end
#@ when since E09
    if isinstance(node, Range):
        return errors.VALUE  # a range is only valid as a function argument
    if isinstance(node, Call):
        return _call(node, resolve)
#@ end
    if isinstance(node, Neg):
#@ when until E06
#|        value = evaluate(node.operand)
#@ end
#@ when since E06
        value = evaluate(node.operand, resolve)
#@ end
#@ when since E04
        bad = _check(value)
        if bad is not None:
            return bad
#@ end
        return -value
    if isinstance(node, BinOp):
#@ when until E06
#|        left = evaluate(node.left)
#|        right = evaluate(node.right)
#@ end
#@ when since E06
        left = evaluate(node.left, resolve)
        right = evaluate(node.right, resolve)
#@ end
#@ when range E04 E13
#|        bad = _check(left, right)
#@ end
#@ when since E13
        bad = _check_bin(node.op, left, right)
#@ end
#@ when since E04
        if bad is not None:
            return bad
#@ end
        return _arith(node.op, left, right)
    raise TypeError(f"not a syntax node: {node!r}")
#@ when since E04


def _check(*values):
    """The leftmost error among the operands; else #VALUE! if any operand is text; else None."""
    for v in values:
        if isinstance(v, errors.ErrorValue):
            return v
#@ end
#@ when since E07
    if any(isinstance(v, str) for v in values):
        return errors.VALUE
#@ end
#@ when since E04
    return None
#@ end
#@ when since E13


def _check_bin(op: str, left, right):
    """Error propagation and type rules for a binary operator (leftmost ErrorValue wins first).

    '&' accepts text on either side; '=' and '<>' accept text when BOTH sides are text (compared
    exactly, case-sensitively); every other operator gives #VALUE! for any text operand, same as
    before string literals existed.
    """
    for v in (left, right):
        if isinstance(v, errors.ErrorValue):
            return v
    if op == "&":
        return None
    if op in ("=", "<>") and isinstance(left, str) and isinstance(right, str):
        return None
    if isinstance(left, str) or isinstance(right, str):
        return errors.VALUE
    return None
#@ end


def _arith(op: str, a: Decimal, b: Decimal):
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
#@ when since E04
        if b == 0:
            return errors.DIV0
#@ end
        return a / b
    if op == "^":
#@ when until E04
#|        return a ** int(b)
#@ end
#@ when since E04
        return _power(a, b)
#@ end
#@ when since E11
    if op in _COMPARE_OPS:
        return _compare(op, a, b)
#@ end
#@ when since E13
    if op == "&":
        return _concat(a, b)
#@ end
    raise ValueError(f"unknown operator {op!r}")
#@ when since E04


def _power(base: Decimal, exp: Decimal):
    if exp != exp.to_integral_value():
        return errors.NUM
    if base == 0 and exp == 0:
        return errors.NUM
    if base == 0 and exp < 0:
        return errors.DIV0
    return base ** int(exp)
#@ end
#@ when since E11


def _compare(op: str, a, b) -> Decimal:
    if op == "=":
        result = a == b
    elif op == "<>":
        result = a != b
    elif op == "<":
        result = a < b
    elif op == "<=":
        result = a <= b
    elif op == ">":
        result = a > b
    else:  # ">="
        result = a >= b
    return Decimal(1) if result else Decimal(0)
#@ end
#@ when since E13


def _concat(a, b) -> str:
    left = a if isinstance(a, str) else format_value(a)
    right = b if isinstance(b, str) else format_value(b)
    return left + right
#@ end
#@ when since E09


def _call(node: Call, resolve):
    """Flatten the arguments: ranges skip empty and text cells; a direct text argument is #VALUE!."""
#@ end
#@ when since E12
    if node.name == "IF":
        return _if(node.args, resolve)
#@ end
#@ when since E14
    if node.name == "ROUND":
        return _round_call(node.args, resolve)
    if node.name == "ABS":
        return _abs_call(node.args, resolve)
#@ end
#@ when since E17
    if node.name in ("LEN", "UPPER", "LOWER"):
        return _text_unary(node.name, node.args, resolve)
    if node.name == "CONCAT":
        return _concat_call(node.args, resolve)
#@ end
#@ when since E09
    values = []
    for arg in node.args:
        if isinstance(arg, Range):
            if resolve is None:
                return errors.REF
            for col, row in cells_in(arg):
                v = resolve(col, row)
                if v is not None and not isinstance(v, str):
                    values.append(v)
        else:
            v = evaluate(arg, resolve)
            if isinstance(v, str):
                return errors.VALUE
            values.append(v)
    return apply_function(node.name, values)
#@ end
#@ when since E12


def _if(args: tuple, resolve):
    """IF(cond, then, else): lazy -- only the chosen branch is evaluated."""
    if len(args) != 3:
        return errors.VALUE
    cond = evaluate(args[0], resolve)
    if isinstance(cond, errors.ErrorValue):
        return cond
    if isinstance(cond, str):
        return errors.VALUE
    return evaluate(args[1] if cond != 0 else args[2], resolve)
#@ end
#@ when since E14


def _round_call(args: tuple, resolve):
    if len(args) != 2:
        return errors.VALUE
    x = evaluate(args[0], resolve)
    n = evaluate(args[1], resolve)
    bad = _check(x, n)
    if bad is not None:
        return bad
    return _round(x, n)


def _abs_call(args: tuple, resolve):
    if len(args) != 1:
        return errors.VALUE
    x = evaluate(args[0], resolve)
    bad = _check(x)
    if bad is not None:
        return bad
    return abs(x)


def _round(x: Decimal, n: Decimal) -> Decimal:
    if n != n.to_integral_value():
        return errors.NUM
    exp = Decimal(1).scaleb(-int(n))
    return x.quantize(exp, rounding=ROUND_HALF_UP)
#@ end
#@ when since E17


def _text_value(value) -> str:
    """A value as text for a text function: text unchanged, a number formatted via format_value."""
    return value if isinstance(value, str) else format_value(value)


def _text_unary(name: str, args: tuple, resolve):
    if len(args) != 1:
        return errors.VALUE
    value = evaluate(args[0], resolve)
    if isinstance(value, errors.ErrorValue):
        return value
    text = _text_value(value)
    if name == "LEN":
        return Decimal(len(text))
    if name == "UPPER":
        return text.upper()
    return text.lower()


def _concat_call(args: tuple, resolve):
    parts = []
    for arg in args:
        if isinstance(arg, Range):
            if resolve is None:
                return errors.REF
            for col, row in cells_in(arg):
                v = resolve(col, row)
                if v is None:
                    continue
                if isinstance(v, errors.ErrorValue):
                    return v
                parts.append(_text_value(v))
        else:
            v = evaluate(arg, resolve)
            if isinstance(v, errors.ErrorValue):
                return v
            parts.append(_text_value(v))
    return "".join(parts)
#@ end
