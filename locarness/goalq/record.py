"""D-217, D-219: a goal record as a person or a delegating session hands it in, and what the check says of it.

`read_record_text` reads the TOML question-file text (a field the format does not know is an error, as in `question.parse`); `Assessment` is the answer of every record
check, in the shape a repair message carries it: the stage that failed (empty when the record is good) and one problem per line, with the record, its rendered file and the
start-state result when the stages got that far. The measurement's scripts and the product path (`workcheck.check_record`) share both.
"""
from __future__ import annotations

from dataclasses import dataclass

from .checks import CheckResult
from .fill import record_message
from .question import QuestionFile, parse
from .render import Rendered


@dataclass(frozen=True)
class Assessment:
    stage: str  # "" when the record is good
    problems: tuple[str, ...]
    qf: QuestionFile | None = None
    rendered: Rendered | None = None
    result: CheckResult | None = None
    head: str = ""  # the workspace's head the check ran on (a product-path check); the install refuses when it has moved

    @property
    def good(self) -> bool:
        return not self.problems

    def message(self) -> str:
        return record_message(self.stage, self.problems)

    def sentences(self) -> dict[str, str]:
        """Goal id -> the sentence a person confirms, for a good record; empty otherwise."""
        if not (self.good and self.qf and self.rendered):
            return {}
        return {q.id: self.rendered.sentences[q.test_name] for q in self.qf.questions}


def read_record_text(text: str, item: str = "") -> tuple[QuestionFile | None, tuple[str, ...]]:
    """The record as a `QuestionFile`; (None, the problem) when the text is not TOML, holds a field the format does not know, or names another item than `item` (a record
    handed in with a new item names none, `item` empty)."""
    try:
        qf = parse(text, item)
    except ValueError as e:
        return None, (f"the record cannot be read: {e}",)
    if item and qf.item != item:
        return None, (f"`item` is {qf.item!r}; this record is for {item}",)
    return qf, ()


__all__ = ["Assessment", "read_record_text"]
