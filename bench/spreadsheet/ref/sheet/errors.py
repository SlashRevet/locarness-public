#@ file-since E01
"""Errors: syntax errors are exceptions; evaluation errors are values."""
#@ when since E04
from dataclasses import dataclass
#@ end


class SheetSyntaxError(ValueError):
    """Raised by the tokenizer and the parser for malformed input."""
#@ when since E04


@dataclass(frozen=True)
class ErrorValue:
    """An evaluation error carried as a value, like a spreadsheet's #DIV/0!."""

    code: str

    def __str__(self) -> str:
        return self.code


DIV0 = ErrorValue("#DIV/0!")
NUM = ErrorValue("#NUM!")
VALUE = ErrorValue("#VALUE!")
NAME = ErrorValue("#NAME?")
REF = ErrorValue("#REF!")
CYCLE = ErrorValue("#CYCLE!")
#@ end
