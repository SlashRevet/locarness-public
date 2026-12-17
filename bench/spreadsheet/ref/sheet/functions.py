#@ file-since E09
"""Built-in functions. Each receives the flattened argument values (Decimal or ErrorValue)."""
from __future__ import annotations

from decimal import Decimal

from . import errors

FUNCTIONS = {"SUM", "MIN", "MAX", "AVERAGE", "COUNT"}


def apply_function(name: str, values: list):
    if name not in FUNCTIONS:
        return errors.NAME
    for v in values:
        if isinstance(v, errors.ErrorValue):
            return v
    if name == "SUM":
        return sum(values, Decimal(0))
    if name == "COUNT":
        return Decimal(len(values))
    if name == "MIN":
        return min(values) if values else Decimal(0)
    if name == "MAX":
        return max(values) if values else Decimal(0)
    # AVERAGE
    if not values:
        return errors.DIV0
    return sum(values, Decimal(0)) / len(values)
