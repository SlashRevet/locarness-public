#@ file-since E03
"""calc: evaluate formula text without a sheet."""
from .evaluate import evaluate
from .parser import parse


def calc(src: str):
    """Evaluate formula text (without a leading '=')."""
    return evaluate(parse(src))
