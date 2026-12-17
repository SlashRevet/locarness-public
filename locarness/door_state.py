"""D-220 part 2: what an install of the door's hooks is, against the current block: none, older (from before the token marks), or current. Pure; `door` and `cli_door` call it."""
from __future__ import annotations

UPDATE = "lc hooks install --write"


def install_state(have: set[str], current: set[str]) -> tuple[str, list[str]]:
    """("none" | "older" | "current", the events of the current block this install lacks). `have` is the events with a door hook installed, `current` the events the door's block
    has. An install from before D-220's token marks has the first two events and not PostToolUse: older, and one command updates it (an earlier install is replaced, every other
    hook kept); anything else short of the whole door is "none", as before."""
    missing = sorted(current - have)
    return ("current" if not missing else "older" if have and missing == ["PostToolUse"] else "none"), missing


def older_line(missing: list[str]) -> str:
    return (f"The door for Claude Code is installed, older: the token marks are missing (no {', '.join(missing)} hook, D-220). `{UPDATE}` updates it; "
            "`lc hooks uninstall --write` removes exactly its hooks.")


__all__ = ["UPDATE", "install_state", "older_line"]
