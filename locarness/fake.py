"""A model that replays scripted answers, so the loop can be tested without a GPU (D-024)."""
from __future__ import annotations

import json
from typing import Any, Callable

from .llm import Completion


class ScriptedModel:
    """Returns the scripted actions in order.

    Each script entry is a dict (returned as the action), a callable that receives the messages and
    returns a dict (for scripts that react to the prompt), or a ready Completion (to simulate raw
    server behaviour, e.g. a step cut off at the token limit).
    The prompts it received are kept in `.seen` for assertions.
    """

    label = "scripted"

    def __init__(self, script: list[dict | Callable[[list[dict]], dict]]):
        self.script = list(script)
        self.seen: list[list[dict]] = []

    def with_profile(self, thinking: bool, effort: str | None, name: str) -> "ScriptedModel":
        """The same script under another profile (D-117); the profile names are kept in `.profiles` for assertions."""
        self.profiles = [*getattr(self, "profiles", []), name]
        return self

    def complete(self, messages: list[dict], schema: dict | None = None, **kw: Any) -> Completion:
        self.seen.append(messages)
        self.kwargs = [*getattr(self, "kwargs", []), kw]  # the call's options (D-200: a test reads the sampling sent)
        self.schemas = [*getattr(self, "schemas", []), schema]  # D-201: a test reads whether response_format was asked
        if not self.script:
            raise RuntimeError("ScriptedModel: script exhausted")
        entry = self.script.pop(0)
        if isinstance(entry, Completion):
            return entry
        data = entry(messages) if callable(entry) else entry
        return Completion(
            text=json.dumps(data),
            data=data,
            reasoning="",
            prompt_tokens=sum(len(m["content"]) // 4 for m in messages),
            completion_tokens=len(json.dumps(data)) // 4,
            seconds=0.0,
            finish_reason="stop",
        )
