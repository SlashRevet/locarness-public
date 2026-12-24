"""ONBOARD-1 unit 5, the user source (D-107, R-061, R-267): decisions the owner wrote by hand, confirmed by being written.

The file and its head pattern come from `.locarness/config.toml` (`[decisions] file`, `head`); the default is this
repository's shape (`**D-083** · 2026-10-08 · *title*`). A head pattern names its `id` group and may name `title`; the
title otherwise is the `*…*` span that closes the head line, else the head's remainder. An entry runs to the next head.
Entry-like lines the pattern does not read are counted and listed, never guessed (a foreign shape, GameCodebase's
`- **D-913 · [Area] · DECISION · …**`, is read by setting `head`).
"""
from __future__ import annotations

import re
from pathlib import Path

from .shape import Shape

DEFAULT_FILE = "docs/DECISIONS.md"
DEFAULT_HEAD = r"^\*\*(?P<id>D-\d{3})\*\* · (?P<date>\d{4}-\d{2}-\d{2})(?P<rest>.*)$"
GAME_CODEBASE_HEAD = r"^- \*\*(?P<id>D-\d+) · (?P<title>.*?)\*\*\s*$"  # `- **D-913 · [Area] · DECISION · …**`
KNOWN_HEADS = {"locarness": DEFAULT_HEAD, "game_codebase": GAME_CODEBASE_HEAD}  # D-128 (R-596): the shapes onboarding can choose among
_ENTRY_LIKE = re.compile(r"^\s*(?:- )?\*\*D-\d+\b")  # what a head looks like in the shapes we know
_TITLE = re.compile(r"\*([^*\n]+)\*\s*$")


def parse_entries(text: str, head: str) -> tuple[list[tuple[str, str, str, int]], list[int]]:
    """((id, title, body, line) per entry, the line numbers of entry-like lines the head did not read)."""
    pattern = re.compile(head)
    if "id" not in pattern.groupindex:
        raise ValueError("the decisions head pattern must name an (?P<id>…) group")
    entries, unparsed, current = [], [], None
    for n, line in enumerate(text.splitlines(), 1):
        m = pattern.match(line)
        if m:
            if current:
                entries.append(_close(current))
            current = [m.group("id"), _title(m, line), [line], n]
        elif _ENTRY_LIKE.match(line):
            unparsed.append(n)  # ONBOARD-1 unit 5: unparsed lines are counted, never guessed
            if current:
                current[2].append(line)
        elif current:
            current[2].append(line)
    if current:
        entries.append(_close(current))
    return entries, unparsed


def _title(m: re.Match, line: str) -> str:
    if "title" in m.groupdict() and m.group("title"):
        return m.group("title").strip(" *")
    t = _TITLE.search(line)
    rest = m.groupdict().get("rest") or line[m.end():]
    return (t.group(1) if t else rest).strip(" ·*") or m.group("id")


def _close(current: list) -> tuple[str, str, str, int]:
    return current[0], current[1], "\n".join(current[2]).strip(), current[3]


def choose_head(text: str) -> tuple[str, str]:
    """(name, pattern) of the known head shape that reads the most entries of the file (D-128, R-596); ties go to the first."""
    return max(KNOWN_HEADS.items(), key=lambda kv: len(parse_entries(text, kv[1])[0]))  # HEAD-choice: the shape that reads the most


def user_findings(root: Path, shape: Shape, decisions_file: str, head: str):
    """(the user's findings, the unparsed count, the file read or None, the head used). An empty `head` (nothing set in the
    config) chooses among the known shapes; a configured one wins (R-596). Imported late to keep `Finding` in one place."""
    from .inventory import Finding
    path = decisions_file if decisions_file in shape.files else next(iter(shape.decision_files), None)
    if not path:
        return [], 0, None, ""
    text = (root / path).read_text(errors="replace", encoding="utf-8")
    name, head = (choose_head(text) if not head else ("configured", head))
    entries, unparsed = parse_entries(text, head)
    found = [Finding("user", title, body, f"{path}:{line}", (path,), confirmed=True, foreign_id=fid) for fid, title, body, line in entries]
    return found, len(unparsed), path, name


__all__ = ["DEFAULT_FILE", "DEFAULT_HEAD", "KNOWN_HEADS", "GAME_CODEBASE_HEAD", "choose_head", "parse_entries", "user_findings"]
