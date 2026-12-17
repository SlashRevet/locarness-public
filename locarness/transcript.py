"""A Claude Code session transcript, read for the asks it holds (D-093 S3): Claude's Questions blocks and the owner's turns.

The transcript is JSONL: an owner turn is a `user` entry whose content is a string (system-reminder blocks stripped; a
tool result is a list and never an owner turn); Claude's text is a `text` block inside an `assistant` entry. Read only;
nothing here writes. Used by `tools/ask_check.py --hook stop` for "re-ask what was not answered" (N13, R-007) and for a
wrap-up that showed the app's question box (R-619, R-621).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
_QUESTIONS_HEAD = re.compile(r"^\s*\*\*Questions\*\*\s*$", re.M)
_QUESTION = re.compile(r"^\s*[-*]\s*\*\*(Q\d+)\*\*\s*(.+)$", re.M)
_QREF = re.compile(r"\bQ(\d+)\b")
_WRAP_UP = "mcp__ccd_turn__wrap_up"  # the desktop app's next-step box; with `ask` or `actions` it hides the text after it


@dataclass(frozen=True)
class Turn:
    who: str  # "owner" or "claude"
    text: str


def questions_in(message: str) -> list[tuple[str, str]]:
    """(Q-id, question text) from the message's Questions block (the owner's format: a bold `**Questions**` line, then
    `- **Q1** …` lines). Nothing before the block counts: a Q-id quoted in prose is not an ask."""
    head = None
    for head in _QUESTIONS_HEAD.finditer(message):
        pass  # the last Questions block is the one that is asked
    return [(q, t.strip()) for q, t in _QUESTION.findall(message[head.end():])] if head else []


def _owner_text(content) -> str:
    if not isinstance(content, str):
        return ""  # a list is a tool result (or an attachment), not the owner typing
    return _REMINDER.sub("", content).strip()


def _claude_text(content) -> str:
    if not isinstance(content, list):
        return ""
    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text").strip()


def _entries(path: Path) -> list[dict]:
    """The transcript's main-thread entries (sidechains dropped). A missing or unreadable file gives []."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and not d.get("isSidechain"):
            out.append(d)
    return out


def turns(path: Path) -> list[Turn]:
    """The owner's turns and Claude's text, in order. A missing or unreadable file gives []."""
    out: list[Turn] = []
    for d in _entries(path):
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "user" and (text := _owner_text(content)):
            out.append(Turn("owner", text))
        elif d.get("type") == "assistant" and (text := _claude_text(content)):
            out.append(Turn("claude", text))
    return out


def boxed_asks(path: Path) -> list[tuple[str, str]]:
    """(tool-use id, what the box showed) for each wrap-up since the owner's last turn that carried a question or buttons.
    The app draws such a wrap-up as a one-question box and shows no message text after it, so the Questions block never
    reaches the owner (R-619; a button answered a Q1 he never saw). A recap-only wrap-up draws no box and is not named."""
    out: list[tuple[str, str]] = []
    for d in _entries(path):
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "user" and _owner_text(content):
            out = []  # the owner has spoken since: an earlier box is no longer this turn's
        elif d.get("type") == "assistant" and isinstance(content, list):
            for b in content:
                if not (isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == _WRAP_UP):
                    continue
                args = b.get("input") or {}
                if args.get("ask") or args.get("actions"):
                    labels = " / ".join(str(a.get("label", "")) for a in args.get("actions") or [] if isinstance(a, dict))
                    out.append((str(b.get("id", "")), " ".join(x for x in (args.get("ask", ""), f"[{labels}]" if labels else "") if x)))
    return out


def unanswered(history: list[Turn], after: int = 2) -> list[tuple[str, str, int]]:
    """(Q-id, text, owner turns since) for questions asked in a Questions block whose number no later owner turn names,
    once `after` owner turns have passed (the owner answers what catches his attention first; one turn of silence is
    not yet a skipped question, two are: GameCodebase's measured threshold)."""
    out = []
    for i, turn in enumerate(history):
        if turn.who != "claude":
            continue
        later = [t.text for t in history[i + 1:] if t.who == "owner"]
        named = {f"Q{n}" for text in later for n in _QREF.findall(text)}
        out += [(q, text, len(later)) for q, text in questions_in(turn.text) if q not in named and len(later) >= after]
    return out


__all__ = ["Turn", "boxed_asks", "questions_in", "turns", "unanswered"]
