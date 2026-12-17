#@ file-since E05
"""Display formatting for cell values."""
from decimal import Decimal

from .errors import ErrorValue


def format_value(value) -> str:
    if isinstance(value, ErrorValue):
        return value.code
    if isinstance(value, str):
        return value
    if isinstance(value, Decimal):
        d = value.normalize()
        if d == 0:
            return "0"
        return format(d, "f")
    raise TypeError(f"cannot format {value!r}")
