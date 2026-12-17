"""What a Claude session did, read back from its transcripts: one event per tool call or owner message (the
coding-functions trial, R-161, R-162; docs/EXPERIMENTS.md).

Resumed sessions copy their earlier entries into a new file, so events are deduplicated by their id (a tool call's
`tool_use` id, an owner message's `uuid`). A test command's event knows whether its result was red. Paths in tool
inputs are made relative to the repository, whichever checkout (main or a worktree) the session ran in, so the routers
read them the way the live hooks read a payload. Read only.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .commands import executed
from .transcript import _owner_text

_WORKTREE = re.compile(r"^.*?/\.claude/worktrees/[^/]+/")
_TEST_COMMAND = re.compile(r"\bpytest\b|breakcheck\.py")
_RED = re.compile(r"\b\d+ failed\b|\bFAILED [1-9]|\b\d+ errors?\b")


@dataclass
class Event:
    session: str
    uid: str
    ts: str
    kind: str  # "tool" or "owner_message"
    data: dict = field(default_factory=dict)  # hook-shaped: {"tool_name": …, "tool_input": {…}}, paths made relative
    red: bool | None = None  # for a test command: whether its result was red; None for anything else

    @property
    def command(self) -> str:
        """The shell command as it runs (heredoc bodies and quoted prose removed, R-036); "" for other tools."""
        return executed((self.data.get("tool_input") or {}).get("command", "") or "")


def relative(path: str, root: Path) -> str:
    """A tool input's path relative to the repository: a worktree's prefix or the main checkout's root is dropped."""
    stripped = _WORKTREE.sub("", path)
    if stripped != path:
        return stripped
    main = Path(str(root).split("/.claude/worktrees/")[0])  # the main checkout, also when this runs in a worktree
    p = Path(path)
    return p.relative_to(main).as_posix() if p.is_absolute() and p.is_relative_to(main) else path


def _result_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
    return ""


def _tool_events(d: dict, root: Path) -> list[Event]:
    out = []
    for block in (d.get("message") or {}).get("content") or []:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            args = dict(block.get("input") or {})
            if isinstance(args.get("file_path"), str):
                args["file_path"] = relative(args["file_path"], root)
            out.append(Event(d.get("sessionId", ""), block.get("id", ""), d.get("timestamp", ""), "tool",
                             {"tool_name": block.get("name", ""), "tool_input": args}))
    return out


def _results(d: dict) -> dict[str, tuple[bool, str]]:
    """tool_use id -> (is_error, result text) for the tool results this entry carries."""
    content = (d.get("message") or {}).get("content")
    if not isinstance(content, list):
        return {}
    return {b["tool_use_id"]: (bool(b.get("is_error")), _result_text(b.get("content")))
            for b in content if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id")}


def read_transcript(path: Path, root: Path) -> tuple[list[Event], dict[str, tuple[bool, str]]]:
    """The events and tool results of one transcript; sidechains (subagents) are left out, as `transcript.turns` does."""
    events, results = [], {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("isSidechain"):
            continue
        if d.get("type") == "assistant":
            events += _tool_events(d, root)
        elif d.get("type") == "user":
            results.update(_results(d))
            if _owner_text((d.get("message") or {}).get("content")):
                events.append(Event(d.get("sessionId", ""), d.get("uuid", "") or d.get("promptId", ""),
                                    d.get("timestamp", ""), "owner_message"))
    return events, results


def events(paths: list[Path], root: Path) -> list[Event]:
    """Every event of these transcripts, once each, ordered by session and time; test commands marked red or green."""
    seen: dict[str, Event] = {}
    results: dict[str, tuple[bool, str]] = {}
    for path in paths:
        evs, res = read_transcript(path, root)
        results.update(res)
        for e in evs:
            if e.uid and e.uid not in seen:
                seen[e.uid] = e
    for e in seen.values():
        if e.kind == "tool" and _TEST_COMMAND.search(e.command) and e.uid in results:
            is_error, text = results[e.uid]
            e.red = is_error or bool(_RED.search(text))
    return sorted(seen.values(), key=lambda e: (e.session, e.ts))
