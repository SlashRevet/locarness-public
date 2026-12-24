"""The owner's rulings as records (ASK-4, D-093): `docs/RULINGS.md`, one `R-###` per answer, and the rule they serve.

The owner decides; Claude drafts (CLAUDE.md, R-001). A decision is the owner's only when it cites the ruling it came
from, so from `FIRST_RULED` on every decision names an `R-###` in its head line or carries `*State:* draft`. Q numbers
restart every session; R-ids do not, so they are what decisions, the handover and `ask_check` cite.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .decision_graph import Entry

FIRST_RULED = 93  # D-093 is the first decision written under the rule (R-001..R-016, 2026-10-08); earlier ones keep `(owner: Q1 a)`
# the forms the log holds (R-381): one or more Q numbers, a dash for none, or nothing; a title may contain `*`
_HEAD = re.compile(r"^\*\*(R-\d{3})\*\* · (\d{4}-\d{2}-\d{2}) · (?:(Q\d+(?:, Q\d+)*|[—–]) · )?\*(.+)\*\s*$", re.M)  # RULINGS-heads
_HEAD_LIKE = re.compile(r"^\*\*R-\d{3}\*\*.*$", re.M)
_FIELD = re.compile(r"^\*(Asked|Answer|Became):\*\s*(.*)$", re.M)
_RREF = re.compile(r"\bR-\d{3}\b")
_DRAFT = re.compile(r"^\*State:\*\s*draft\b", re.I | re.M)  # the marker line, never a sentence that mentions it (D-093 does)


@dataclass(frozen=True)
class Ruling:
    id: str  # "R-001"
    date: str
    question: str  # "Q1" as asked in chat, "" when it had no number
    title: str
    asked: str
    answer: str  # "a — \"...\"", or "open"
    became: str

    @property
    def open(self) -> bool:
        return self.answer.strip().lower().startswith("open")


class RulingsLog:
    """docs/RULINGS.md: `**R-###** · date · Q<n> · *title*`, then `*Asked:*`, `*Answer:*`, `*Became:*` lines."""

    def __init__(self, path: Path):
        self.path = path

    def rulings(self) -> list[Ruling]:
        text = self.path.read_text(encoding="utf-8") if self.path.is_file() else ""
        heads = list(_HEAD.finditer(text))
        out = []
        for i, h in enumerate(heads):
            body = text[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
            fields = {k: v.strip() for k, v in _FIELD.findall(body)}
            question = h.group(3) if h.group(3) and h.group(3).startswith("Q") else ""
            out.append(Ruling(h.group(1), h.group(2), question, h.group(4).strip(),
                              fields.get("Asked", ""), fields.get("Answer", ""), fields.get("Became", "")))
        return out


def unparsed_heads(text: str) -> list[str]:
    """Lines that open a ruling (`**R-###**`) but do not parse as one: such a ruling is invisible to every reader."""
    return [m.group(0) for m in _HEAD_LIKE.finditer(text) if not _HEAD.fullmatch(m.group(0))]


def unruled(entries: list[Entry], first: int = FIRST_RULED) -> list[str]:
    """Decisions from `first` on whose head line cites no ruling and which are not marked `*State:* draft`."""
    return [e.id for e in entries if int(e.id[2:]) >= first
            and not _RREF.search(e.body.splitlines()[0]) and not _DRAFT.search(e.body)]


def dangling(entries: list[Entry], known: set[str]) -> dict[str, list[str]]:
    """Decision -> the R-ids it cites that do not exist in the rulings log."""
    out = {}
    for e in entries:
        missing = sorted(set(_RREF.findall(e.body)) - known)
        if missing:
            out[e.id] = missing
    return out


__all__ = ["FIRST_RULED", "Ruling", "RulingsLog", "dangling", "unparsed_heads", "unruled"]
