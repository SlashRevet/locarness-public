"""R-642…R-650: the reply forms of the FreeToken feasibility calls, each a prompt rule plus a deterministic reader.

- `json`: the prompt as recorded; the reader takes the first complete `{…}` object in the reply (PLAN MOD-6 (2)).
- `template`: the system message's JSON line is replaced by the owner's labelled form (R-602): `NOTE:`, `ACTION:`, then
  one `<<<`/`>>>` block per argument, its name in capitals; the strict reader takes only capital labels.
The labelled reader and the template rule live in `locarness/reply_forms.py` (D-201); the spike keeps the strict
reading as the record of R-643…R-655.
- `template2` (R-650, a draft): the same form, the rule's example adds a `done` with its `SUMMARY:` block, and labels are
  read in any case but only for known names (NOTE, ACTION, the offered actions' arguments), so a code line such as
  `col: int` is never a label. A block without its `<<<` stays a failure: where it starts is not guessed.

Every reader returns the loop's step object `{"note", "call": {"action", "args"}}` (or None) and whether the reply was
the form and nothing else (`clean`); `read_reply` checks it as the loop does (`actions.validate`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable

from locarness.actions import Action, validate
from locarness.reply_forms import REPAIR, TEMPLATE_RULE, caps_label, known_label, read_labelled

JSON_LINE = re.compile(r"^Reply with exactly ONE JSON object:.*$", re.M)

TEMPLATE2_EXTRA = """
Example for done:
NOTE: All tests pass; the change is complete.
ACTION: done
SUMMARY:
<<<
What changed and why, in a few sentences.
>>>"""


def first_json_object(text: str) -> tuple[dict | None, bool]:
    """The first complete JSON object in the reply, and whether the reply was that object alone (`clean`)."""
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch != "{":
            continue
        try:
            data, end = decoder.raw_decode(text, i)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data, not text[:i].strip() and not text[end:].strip()
    return None, False


def read_template(text: str, actions: list[Action]) -> tuple[dict | None, bool]:
    return read_labelled(text, actions, caps_label)


def read_template2(text: str, actions: list[Action]) -> tuple[dict | None, bool]:
    return read_labelled(text, actions, known_label(actions))


def _with_rule(messages: list[dict], rule: str) -> list[dict]:
    """The recorded prompt with the system message's JSON line replaced by `rule`."""
    out = []
    for m in messages:
        if m["role"] == "system":
            content, n = JSON_LINE.subn(lambda _: rule, m["content"])
            if n != 1:
                raise ValueError("the system message has no JSON reply line to replace")
            m = {**m, "content": content}
        out.append(m)
    return out


def template_messages(messages: list[dict]) -> list[dict]:
    return _with_rule(messages, TEMPLATE_RULE)


def template2_messages(messages: list[dict]) -> list[dict]:
    return _with_rule(messages, TEMPLATE_RULE + TEMPLATE2_EXTRA)


def repair_messages(sent: list[dict], reply: str, error: str) -> list[dict]:
    """MOD-6 (3), one repair turn: the prompt as sent, the reply that failed, then the parse error and the rule."""
    return [*sent, {"role": "assistant", "content": reply}, {"role": "user", "content": REPAIR.format(error=error)}]


@dataclass(frozen=True)
class Form:
    """A reply form: how the recorded prompt is changed, and how a reply is read."""
    name: str
    messages: Callable[[list[dict]], list[dict]]
    read: Callable[[str, list[Action]], "tuple[dict | None, bool]"]


FORMS = {f.name: f for f in (
    Form("json", lambda m: m, lambda text, _actions: first_json_object(text)),
    Form("template", template_messages, read_template),
    Form("template2", template2_messages, read_template2),
)}


def read_reply(form: str, text: str, actions: list[Action]) -> dict:
    data, clean = FORMS[form].read(text, actions)
    checked = validate(data, actions) if data is not None else "nothing parsed"
    ok = not isinstance(checked, str)
    return {"parsed": data is not None, "valid": ok, "clean": clean and ok,
            "action": checked[0] if ok else None, "error": None if ok else checked}
