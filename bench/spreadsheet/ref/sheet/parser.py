#@ file-since E02
"""Parser: tokens -> syntax tree, by recursive descent.

Precedence, lowest first:  + -   ·   * /   ·   ^ (right-associative)   ·   unary - +   ·   primary.
Unary minus binds tighter than ^, as in spreadsheets: -2^2 = 4.
"""
from __future__ import annotations

from decimal import Decimal

#@ when until E06
#|from .ast import BinOp, Neg, Num
#@ end
#@ when range E06 E09
#|from .ast import BinOp, Neg, Num, Ref
#@ end
#@ when range E09 E13
#|from .ast import BinOp, Call, Neg, Num, Range, Ref
#@ end
#@ when range E13 E16
#|from .ast import BinOp, Call, Neg, Num, Range, Ref, Str
#@ end
#@ when since E16
from .ast import BinOp, Call, ErrorLit, Neg, Num, Range, Ref, Str
#@ end
from .errors import SheetSyntaxError
#@ when since E06
from .refs import parse_ref
#@ end
from .tokens import Token, tokenize
#@ when since E11

_COMPARE_OPS = ("<=", ">=", "<>", "=", "<", ">")
#@ end


def parse(src: str):
    """Parse formula text (without a leading '=') into a syntax tree."""
    p = _Parser(tokenize(src))
#@ when until E11
#|    node = p.expr()
#@ end
#@ when since E11
    node = p.comparison()
#@ end
    tok = p.peek()
    if tok is not None:
        raise SheetSyntaxError(f"unexpected {tok.text!r} at position {tok.pos}")
    return node
#@ when since E15


def _parse_abs_ref(text: str) -> Ref:
    """Parse a REF token's text, which may carry '$' markers for absolute column/row."""
    col_abs = text.startswith("$")
    if col_abs:
        text = text[1:]
    i = 0
    while text[i].isalpha():
        i += 1
    col_part, rest = text[:i], text[i:]
    row_abs = rest.startswith("$")
    if row_abs:
        rest = rest[1:]
    col, row = parse_ref(col_part + rest)
    return Ref(col, row, col_abs, row_abs)
#@ end


class _Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.i = 0

    def peek(self) -> Token | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self) -> Token:
        tok = self.peek()
        if tok is None:
            raise SheetSyntaxError("unexpected end of formula")
        self.i += 1
        return tok

    def accept(self, kind: str, text: str | None = None) -> Token | None:
        tok = self.peek()
        if tok is not None and tok.kind == kind and (text is None or tok.text == text):
            self.i += 1
            return tok
        return None

    def expect(self, kind: str) -> Token:
        tok = self.take()
        if tok.kind != kind:
            raise SheetSyntaxError(f"expected {kind} but found {tok.text!r} at position {tok.pos}")
        return tok
#@ when since E11

    def comparison(self):
#@ end
#@ when range E11 E13
#|        node = self.expr()
#@ end
#@ when since E13
        node = self.concat()
#@ end
#@ when since E11
        while True:
            tok = self.peek()
            if tok is None or tok.kind != "OP" or tok.text not in _COMPARE_OPS:
                return node
            self.take()
#@ end
#@ when range E11 E13
#|            node = BinOp(tok.text, node, self.expr())
#@ end
#@ when since E13
            node = BinOp(tok.text, node, self.concat())
#@ end
#@ when since E13

    def concat(self):
        node = self.expr()
        while self.accept("OP", "&"):
            node = BinOp("&", node, self.expr())
        return node
#@ end

    def expr(self):
        node = self.term()
        while tok := (self.accept("OP", "+") or self.accept("OP", "-")):
            node = BinOp(tok.text, node, self.term())
        return node

    def term(self):
        node = self.power()
        while tok := (self.accept("OP", "*") or self.accept("OP", "/")):
            node = BinOp(tok.text, node, self.power())
        return node

    def power(self):
        base = self.unary()
        if self.accept("OP", "^"):
            return BinOp("^", base, self.power())
        return base

    def unary(self):
        if self.accept("OP", "-"):
            return Neg(self.unary())
        if self.accept("OP", "+"):
            return self.unary()
        return self.primary()

    def primary(self):
        tok = self.take()
        if tok.kind == "NUMBER":
            return Num(Decimal(tok.text))
#@ when since E13
        if tok.kind == "STRING":
            return Str(tok.text)
#@ end
#@ when since E16
        if tok.kind == "ERROR":
            return ErrorLit(tok.text)
#@ end
        if tok.kind == "LPAREN":
#@ when until E11
#|            node = self.expr()
#@ end
#@ when since E11
            node = self.comparison()
#@ end
            self.expect("RPAREN")
            return node
#@ when since E06
        if tok.kind == "REF":
#@ end
#@ when range E06 E15
#|            ref = Ref(*parse_ref(tok.text))
#@ end
#@ when since E15
            ref = _parse_abs_ref(tok.text)
#@ end
#@ when since E09
            if self.accept("COLON"):
                end = self.expect("REF")
#@ end
#@ when range E09 E15
#|                return Range(ref, Ref(*parse_ref(end.text)))
#@ end
#@ when since E15
                return Range(ref, _parse_abs_ref(end.text))
#@ end
#@ when since E06
            return ref
#@ end
#@ when since E09
        if tok.kind == "NAME":
            self.expect("LPAREN")
            args = []
            if not self.accept("RPAREN"):
#@ end
#@ when range E09 E11
#|                args.append(self.expr())
#|                while self.accept("COMMA"):
#|                    args.append(self.expr())
#@ end
#@ when since E11
                args.append(self.comparison())
                while self.accept("COMMA"):
                    args.append(self.comparison())
#@ end
#@ when since E09
                self.expect("RPAREN")
            return Call(tok.text, tuple(args))
#@ end
        raise SheetSyntaxError(f"unexpected {tok.text!r} at position {tok.pos}")
