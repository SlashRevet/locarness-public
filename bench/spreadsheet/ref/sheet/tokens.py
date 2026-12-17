#@ file-since E01
"""Tokenizer: formula text -> tokens."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .errors import SheetSyntaxError


@dataclass(frozen=True)
class Token:
    kind: str  # NUMBER, OP, LPAREN, RPAREN (+ REF from E06; NAME, COMMA, COLON from E09)
    text: str
    pos: int


_NUMBER = re.compile(r"\d+(?:\.\d*)?|\.\d+")
#@ when since E06
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")
_REF = re.compile(r"[A-Za-z]{1,3}[1-9]\d*")
#@ end
#@ when since E15
_ABS_REF = re.compile(r"\$?[A-Za-z]{1,3}\$?[1-9]\d*")
#@ end
_SINGLE = {"+": "OP", "-": "OP", "*": "OP", "/": "OP", "^": "OP", "(": "LPAREN", ")": "RPAREN"}
#@ when since E09
_SINGLE.update({",": "COMMA", ":": "COLON"})
#@ end
#@ when since E11
_SINGLE.update({"=": "OP", "<": "OP", ">": "OP"})
_TWO_CHAR_OPS = ("<=", ">=", "<>")
#@ end
#@ when since E13
_SINGLE.update({"&": "OP"})
#@ end
#@ when since E13


def _read_string(src: str, start: int) -> tuple[Token, int]:
    """Read a '"..."'-quoted string literal starting at `start` (the opening quote). A doubled
    quote `""` inside the literal is one literal quote character."""
    chars: list[str] = []
    j = start + 1
    while True:
        if j >= len(src):
            raise SheetSyntaxError(f"unterminated string literal at position {start}")
        if src[j] == '"':
            if j + 1 < len(src) and src[j + 1] == '"':
                chars.append('"')
                j += 2
                continue
            return Token("STRING", "".join(chars), start), j + 1
        chars.append(src[j])
        j += 1
#@ end


def tokenize(src: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    while i < len(src):
        ch = src[i]
        if ch.isspace():
            i += 1
            continue
#@ when since E13
        if ch == '"':
            tok, i = _read_string(src, i)
            tokens.append(tok)
            continue
#@ end
#@ when since E16
        if ch == "#" and src[i : i + 5] == "#REF!":
            tokens.append(Token("ERROR", "#REF!", i))
            i += 5
            continue
#@ end
        m = _NUMBER.match(src, i)
        if m:
            tokens.append(Token("NUMBER", m.group(), i))
            i = m.end()
            continue
#@ when since E15
        if ch == "$" or ch.isalpha():
            m2 = _ABS_REF.match(src, i)
            if m2 and "$" in m2.group():
                tokens.append(Token("REF", m2.group().upper(), i))
                i = m2.end()
                continue
#@ end
#@ when since E06
        m = _WORD.match(src, i)
        if m:
            word = m.group()
#@ end
#@ when since E09
            if src[m.end():].lstrip().startswith("("):
                tokens.append(Token("NAME", word.upper(), i))
                i = m.end()
                continue
#@ end
#@ when since E06
            if _REF.fullmatch(word):
                tokens.append(Token("REF", word.upper(), i))
                i = m.end()
                continue
            raise SheetSyntaxError(f"unknown name {word!r} at position {i}")
#@ end
#@ when since E11
        if src[i : i + 2] in _TWO_CHAR_OPS:
            tokens.append(Token("OP", src[i : i + 2], i))
            i += 2
            continue
#@ end
        kind = _SINGLE.get(ch)
        if kind is None:
            raise SheetSyntaxError(f"unexpected character {ch!r} at position {i}")
        tokens.append(Token(kind, ch, i))
        i += 1
    return tokens
