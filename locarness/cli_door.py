"""The `lc` commands of goal 1's door (D-127): `lc find NAME` and `lc hook EVENT`, thin over `locarness.door`.

`lc hook` is what an onboarded project's `.claude/settings.json` calls: it reads Claude Code's payload on stdin and prints
the hook's JSON with the context to add, or nothing. Fail-open: any error prints nothing and exits 0 (a hook must never
wedge or block a tool call).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import door, door_state, token_marks
from .find import decision_index, find_answer, load_vocabulary

EVENTS = {"session-start": "SessionStart", "pre-tool-use": "PreToolUse", "post-tool-use": "PostToolUse"}


def workspace() -> Path:
    return Path(os.environ.get("LOCARNESS_WORKSPACE", ".")).resolve()


def cmd_find(a: argparse.Namespace) -> int:
    root = workspace()
    terms, built = load_vocabulary(root)
    print(find_answer(terms, built, decision_index(root), a.name))  # CLI-find: the same answer the local model's action gets
    return 0


def cmd_hook(a: argparse.Namespace) -> int:
    try:
        data = json.loads(sys.stdin.read() or "{}")
        if a.event == "post-tool-use":  # D-220 part 2: a mark of the session's tokens; it adds no context and prints nothing
            token_marks.record_mark(data, workspace())
            return 0
        text = hook_text(a.event, data, workspace())
        if text:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": EVENTS[a.event], "additionalContext": text}}))
    except Exception:  # noqa: BLE001  fail-open: a hook that can wedge a tool call is worse than none
        pass
    return 0


def hook_text(event: str, data: dict, root: Path) -> str:
    """The context one hook event adds ("" for nothing); the said-once marks kept per session."""
    if event == "session-start":
        return door.session_start(root)
    state = door.seen_file(str(data.get("transcript_path") or data.get("session_id") or "global"))
    seen = set(state.read_text(encoding="utf-8").splitlines()) if state.exists() else set()  # one mark per line: paths may hold spaces
    text = door.pre_tool_use(data, root, seen)
    state.write_text("\n".join(sorted(seen)), encoding="utf-8")
    return text


def cmd_hooks(a: argparse.Namespace) -> int:
    """`lc hooks show|install|uninstall [--write]`: the project's `.claude/settings.json` with the door's hooks added or
    removed; printed, and written only with `--write` (a standing setting in the owner's project, written on his word)."""
    root = workspace()
    path = root / ".claude" / "settings.json"
    settings = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    lc = str(Path(sys.executable).with_name("lc"))
    if a.action == "show":
        new = {"hooks": door.hooks_block(lc)}
    else:
        new = door.with_hooks(settings, lc) if a.action == "install" else door.without_hooks(settings)
    text = json.dumps(new, indent=2)
    state, missing = door_state.install_state(door.installed_events(settings), set(door.hooks_block(lc)))
    if a.action == "install" and state == "older":
        print(door_state.older_line(missing))  # D-220: said before the file that would update it
    if a.write and a.action != "show":
        path.parent.mkdir(exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {path}")
    else:
        print(text if a.action == "show" else f"{path} would become (add --write to write it):\n{text}")
    return 0


def add_parsers(sub) -> None:
    f = sub.add_parser("find", help="where a name is defined: file:lines, domain, decisions (D-126, D-127)")
    f.add_argument("name")
    h = sub.add_parser("hook", help="a Claude Code hook of goal 1's door (D-127); reads the payload on stdin")
    h.add_argument("event", choices=sorted(EVENTS))
    hs = sub.add_parser("hooks", help="goal 1's door in this project's .claude/settings.json (D-127); writes only with --write")
    hs.add_argument("action", choices=["show", "install", "uninstall"])
    hs.add_argument("--write", action="store_true", help="write the file (otherwise only print it)")


COMMANDS = {"find": cmd_find, "hook": cmd_hook, "hooks": cmd_hooks}

__all__ = ["COMMANDS", "add_parsers", "cmd_find", "cmd_hook", "cmd_hooks", "hook_text"]
