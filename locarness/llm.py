"""Client for any OpenAI-compatible chat endpoint: LM Studio, llama.cpp server, vLLM (D-024).

Stateless by design (D-012, D-013): every call sends a complete prompt, and nothing is kept on the
server between calls. When a JSON schema is given, the server constrains the output to it, so a
step can only return a well-formed action.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:1234/v1"



@dataclass(frozen=True)
class Sampling:
    """D-200 (R-626, R-629): the step call's whole sampling, sent explicitly so every server samples alike; without it a
    request carries only its temperature and each server fills the rest with its own defaults (llama-server took the
    GGUF's top_k 20, LM Studio's values are unreadable; EXPERIMENTS 2026-10-15). The defaults are R-629's: what the
    llama-server runs used (the GGUF's top_k and top_p, llama.cpp's min_p) and D-103's temperature."""

    temperature: float = 0.3
    top_k: int | None = 20
    top_p: float | None = 0.95
    min_p: float | None = 0.05
    repeat_penalty: float | None = 1.0
    presence_penalty: float | None = 0.0

    @classmethod
    def only(cls, **given: float | int) -> "Sampling":
        """D-215: a sampling that sends just the fields it names, as a model card gives them (gpt-oss-20b: temperature and top_p);
        every other field is None and is not sent, so the server's own default stays what the probe measured."""
        none = {name: None for name in cls.__dataclass_fields__ if name != "temperature"}
        return cls(**{"temperature": 0.3, **none, **given})

    def fields(self) -> dict[str, float | int]:
        """The fields to send: every one that is set (a None is not sent)."""
        every = {"temperature": self.temperature, "top_k": self.top_k, "top_p": self.top_p, "min_p": self.min_p,
                 "repeat_penalty": self.repeat_penalty, "presence_penalty": self.presence_penalty}
        return {k: v for k, v in every.items() if v is not None}


# Some servers return thinking inline instead of in a separate field.
_THINK_RE = re.compile(r"^\s*<think>(.*?)</think>\s*", re.DOTALL)


@dataclass
class Completion:
    """One model call. `reasoning` is kept for the step record only, never for the chat (MOD-5)."""

    text: str
    data: Any | None
    reasoning: str
    prompt_tokens: int
    completion_tokens: int
    seconds: float
    finish_reason: str
    parse_error: str | None = None


class ChatModel(Protocol):
    """What the loop needs from a model. Implemented by OpenAICompatModel and fake.ScriptedModel."""

    label: str

    def with_profile(self, thinking: bool, effort: str | None, name: str) -> "ChatModel": ...

    def complete(
        self,
        messages: list[dict],
        schema: dict | None = None,
        *,
        schema_name: str = "action",
        max_tokens: int = 4096,
        temperature: float = 0.2,
        sampling: Sampling | None = None,
    ) -> Completion: ...


def split_reasoning(content: str) -> tuple[str, str]:
    """Separate an inline <think>…</think> prefix from the answer."""
    m = _THINK_RE.match(content)
    if not m:
        return content, ""
    return content[m.end():], m.group(1).strip()


def parse_json(text: str) -> tuple[Any | None, str | None]:
    """Parse the model's JSON answer; tolerate a ```json fence around it."""
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("\n") + 1:] if "\n" in t else t
    try:
        return json.loads(t), None
    except json.JSONDecodeError as e:
        return None, f"{e.msg} at pos {e.pos}"


class OpenAICompatModel:
    """A stateless chat-completions client.

    `thinking`: None leaves the model's default. False sends `reasoning_effort: "none"`, the switch LM
    Studio honours (measured in P0, docs/P0.md), plus the chat template's `enable_thinking: false`,
    which other servers (llama.cpp server, vLLM) read. True sends `enable_thinking: true`.
    `effort` (D-097, R-232): with thinking on, the chat template's own `reasoning_effort` variable (`xhigh`,
    `medium`, `low`), sent in `chat_template_kwargs` only; LM Studio turns a top-level graded value into "on"
    (lmstudio-bug-tracker #2284). The template makes it a sentence in the system prompt, not a token cap.
    """

    def __init__(
        self,
        model: str,
        base_url: str = DEFAULT_BASE_URL,
        *,
        thinking: bool | None = None,
        effort: str | None = None,
        reasoning: str | None = None,
        timeout: float = 900.0,
        label: str | None = None,
        api_key: str | None = None,
        http: httpx.Client | None = None,
    ):
        if reasoning and thinking is not None:
            raise ValueError(f"reasoning level {reasoning!r} and a thinking switch ({thinking}) are two ways to set one thing: a model profile's level needs thinking None")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.thinking = thinking
        self.effort = effort
        self.reasoning = reasoning
        self.label = label or model
        self.api_key = api_key
        self._http = http or httpx.Client(timeout=timeout)

    def with_profile(self, thinking: bool, effort: str | None, name: str) -> "OpenAICompatModel":
        """The same server and model under another profile (D-117: a later attempt with thinking), sharing the connection."""
        if self.reasoning is not None:
            return self  # BUG-14: preserve reasoning-level profiles (e.g. gpt-oss-20b) without injecting Qwen thinking switches
        return OpenAICompatModel(self.model, self.base_url, thinking=thinking, effort=effort if thinking else None,
                                 label=f"{self.label}/{name}", api_key=self.api_key, http=self._http)

    def complete(
        self,
        messages: list[dict],
        schema: dict | None = None,
        *,
        schema_name: str = "action",
        max_tokens: int = 4096,
        temperature: float = 0.2,
        sampling: Sampling | None = None,
    ) -> Completion:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        if sampling is not None:
            body.update(sampling.fields())  # SAMPLING-body: every field explicit, the temperature too (D-200)
        if schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": schema_name, "strict": True, "schema": schema},
            }
        if self.thinking is not None:
            body["chat_template_kwargs"] = {"enable_thinking": self.thinking}
            if self.thinking and self.effort:  # D-097: the template's variable, never a top-level graded value
                body["chat_template_kwargs"]["reasoning_effort"] = self.effort
        if self.thinking is False:
            body["reasoning_effort"] = "none"
        if self.reasoning:
            body["reasoning_effort"] = self.reasoning  # REASONING-body: D-215, the model profile's level, top level as the probes sent it

        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else None
        t0 = time.monotonic()
        r = self._http.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
        seconds = time.monotonic() - t0
        r.raise_for_status()
        payload = r.json()

        choice = payload["choices"][0]
        msg = choice.get("message", {})
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
        content, inline = split_reasoning(content)
        reasoning = reasoning or inline
        usage = payload.get("usage") or {}

        data, err = (parse_json(content) if schema is not None else (None, None))
        return Completion(
            text=content,
            data=data,
            reasoning=reasoning,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            seconds=seconds,
            finish_reason=choice.get("finish_reason") or "",
            parse_error=err,
        )
