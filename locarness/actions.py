"""Actions and the JSON schema a step must follow (D-013).

A step returns exactly one action: {"note": "...", "call": {"action": <name>, "args": {...}}}.
The schema only contains the actions of the current mode, so a mode's permissions are enforced by
the server's constrained decoding, and checked again here for servers that ignore schemas (PRIN-2).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Action:
    name: str
    description: str
    # arg name -> JSON type ("string" | "integer" | "boolean"); every arg is required
    args: dict[str, str] = field(default_factory=dict)


def action_schema(actions: list[Action], *, note_max_length: int = 350) -> dict:
    """JSON schema for one step. `note` comes first so the model states its intent before acting."""
    branches = []
    for a in actions:
        branches.append(
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": [a.name]},
                    "args": {
                        "type": "object",
                        "properties": {k: {"type": t} for k, t in a.args.items()},
                        "required": list(a.args),
                        "additionalProperties": False,
                    },
                },
                "required": ["action", "args"],
                "additionalProperties": False,
            }
        )
    return {
        "type": "object",
        "properties": {
            "note": {"type": "string", **({"maxLength": note_max_length} if note_max_length > 0 else {}), "description": "One or two concise sentences: what you do and why."},
            "call": {"anyOf": branches},
        },
        "required": ["note", "call"],
        "additionalProperties": False,
    }


def describe(actions: list[Action]) -> str:
    """The action list as text for the system prompt."""
    lines = []
    for a in actions:
        sig = ", ".join(f"{k}: {t}" for k, t in a.args.items())
        lines.append(f"- {a.name}({sig}): {a.description}")
    return "\n".join(lines)


def validate(data: object, actions: list[Action]) -> tuple[str, dict, str] | str:
    """Return (name, args, note) for a valid step, or an error message."""
    if not isinstance(data, dict):
        return "the answer is not a JSON object"
    call = data.get("call")
    if not isinstance(call, dict):
        return "missing 'call' object"
    by_name = {a.name: a for a in actions}
    name = call.get("action")
    if name not in by_name:
        return f"unknown action {name!r}; allowed: {', '.join(by_name)}"
    args = call.get("args")
    if not isinstance(args, dict):
        return "missing 'args' object"
    spec = by_name[name].args
    missing = [k for k in spec if k not in args]
    if missing:
        return f"{name}: missing args {missing}"
    py = {"string": str, "integer": int, "boolean": bool}
    for k, t in spec.items():
        if not isinstance(args[k], py[t]):
            return f"{name}: arg {k!r} must be {t}"
    note = data.get("note") if isinstance(data.get("note"), str) else ""
    return name, {k: args[k] for k in spec}, note
