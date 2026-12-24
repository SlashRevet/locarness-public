"""D-220 part 2 (R-905): the usage numbers of a Claude Code session, read from its transcript. Numbers only.

A transcript is JSON lines; an `assistant` line carries `message.id` and `message.usage` (`input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`),
and several lines can carry one message id (one per content block): each id is counted once, by its last line. This module reads those two things from those lines and nothing
else: the text of a message, the account and organisation ids and every path in the file are parsed past and never held, stored or returned. What it returns, and what its state file
holds, is four sums, a count, and a hash of each message id.

**Unknown, never guessed.** Claude Code's transcript format is its own and may change. A file that is missing or unreadable, a file with lines but no assistant message, and an
assistant line without an id or without all four numbers give `Usage(known=False, reason=...)` with no number, and stay unknown (a sum that skipped a message is a guess).

**Cheap on a long session.** A state file remembers per session how far the transcript was read and each message id's last numbers; the next read reads only the new complete
lines. Lines that do not mention an assistant are skipped on a byte test and never parsed.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
HEAD_BYTES = 256  # the first bytes of a transcript, hashed: a different file under the same name is read from its start


@dataclass(frozen=True)
class Usage:
    known: bool
    input: int = 0
    output: int = 0
    cache_write: int = 0
    cache_read: int = 0
    messages: int = 0
    reason: str = ""  # why it is unknown

    @property
    def total(self) -> int:
        """The plain total: input, output and cache-written tokens, without the cache reads (which are a different order of magnitude and a different price)."""
        return self.input + self.output + self.cache_write

    def minus(self, earlier: "Usage") -> "Usage":
        """What came between two readings of one session; unknown when either is, or when the later one is smaller (a different session, or a transcript that was rewritten)."""
        if not (self.known and earlier.known):
            return Usage(False, reason=self.reason or earlier.reason or "a reading is unknown")
        parts = (self.input - earlier.input, self.output - earlier.output, self.cache_write - earlier.cache_write, self.cache_read - earlier.cache_read, self.messages - earlier.messages)
        if min(parts) < 0:
            return Usage(False, reason="the later reading is smaller than the earlier one")
        return Usage(True, *parts)

    def to_dict(self) -> dict:
        if not self.known:
            return {"known": False, "reason": self.reason}  # no number at all
        return {"known": self.known, "input": self.input, "output": self.output, "cache_write": self.cache_write, "cache_read": self.cache_read, "messages": self.messages,
                "total": self.total}

    @classmethod
    def from_dict(cls, d: dict) -> "Usage":
        try:
            return cls(bool(d["known"]), int(d.get("input", 0)), int(d.get("output", 0)), int(d.get("cache_write", 0)), int(d.get("cache_read", 0)), int(d.get("messages", 0)), str(d.get("reason", "")))
        except (KeyError, TypeError, ValueError):
            return cls(False, reason="a stored reading cannot be read")


def unknown(reason: str) -> Usage:
    return Usage(False, reason=reason)


def _key(message_id: str) -> str:
    """What is kept of a message id: a hash, enough to count it once."""
    return hashlib.blake2b(message_id.encode("utf-8", "replace"), digest_size=8).hexdigest()


def _numbers(line: bytes) -> tuple[str, list[int]] | str | None:
    """(message id, the four numbers) of an assistant line; a reason string when it is an assistant line without them; None when it is no assistant line."""
    try:
        o = json.loads(line)
    except ValueError:
        return None  # a line that is no JSON is not an assistant line this reader can know
    if not isinstance(o, dict) or o.get("type") != "assistant":
        return None
    message = o.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("id"), str):
        return "an assistant line has no message id"
    usage = message.get("usage")
    if not isinstance(usage, dict):
        return "an assistant line has no usage"
    values = [usage.get(f) for f in FIELDS]
    if any(not isinstance(v, int) or isinstance(v, bool) or v < 0 for v in values):
        missing = [f for f, v in zip(FIELDS, values) if not isinstance(v, int) or isinstance(v, bool) or v < 0]
        return f"an assistant line's usage lacks {', '.join(missing)}"
    return message["id"], values


def _fresh(head: str) -> dict:
    return {"v": 1, "offset": 0, "head": head, "ids": {}, "bad": ""}


def _load_state(state_file: Path | None, head: str, size: int) -> dict:
    if state_file is not None and state_file.is_file():
        try:
            st = json.loads(state_file.read_text(encoding="utf-8"))
            if st.get("v") == 1 and st.get("head") == head and 0 <= st.get("offset", -1) <= size and isinstance(st.get("ids"), dict):
                return st
        except (OSError, ValueError):
            pass
    return _fresh(head)


def _save_state(state_file: Path, state: dict) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_file.with_name(state_file.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, state_file)


def read_usage(transcript: Path, state_file: Path | None = None) -> Usage:
    """The session's usage up to the end of its transcript, each message id once. With `state_file` only what is new since the last read is read. Never raises."""
    try:
        with open(transcript, "rb") as f:
            head = hashlib.blake2b(f.read(HEAD_BYTES), digest_size=8).hexdigest()
            size = os.fstat(f.fileno()).st_size
            state = _load_state(state_file, head, size)
            f.seek(state["offset"])
            chunk = f.read()
    except FileNotFoundError:
        return unknown("the transcript was not found")
    except OSError as e:
        return unknown(f"the transcript cannot be read ({e.__class__.__name__})")
    end = chunk.rfind(b"\n") + 1  # complete lines only: a half-written last line is read next time
    for line in chunk[:end].split(b"\n"):
        if b'"assistant"' not in line or state["bad"]:
            continue
        got = _numbers(line)
        if isinstance(got, str):
            state["bad"] = got
        elif got is not None:
            state["ids"][_key(got[0])] = got[1]
    state["offset"] += end
    if state_file is not None:
        try:
            _save_state(state_file, state)
        except OSError:
            pass  # the sums below are right without a state to resume from
    return _usage_of(state, size)


def _usage_of(state: dict, size: int) -> Usage:
    if state["bad"]:
        return unknown(state["bad"])
    if not state["ids"]:
        return unknown("no assistant message with usage was found in the transcript" if size else "the transcript is empty")
    sums = [sum(v[i] for v in state["ids"].values()) for i in range(4)]
    return Usage(True, sums[0], sums[1], sums[2], sums[3], len(state["ids"]))


__all__ = ["FIELDS", "Usage", "read_usage", "unknown"]
