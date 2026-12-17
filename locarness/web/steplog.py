"""One step as a line of the step log (D-063): the reading `spikes.p0.trace` gives a jsonl trace
(action, its args, the result's first line, test verdicts, guard notices), here over a store row.

The patterns are copied from `spikes/p0/trace.py` because library code never imports a script
(CLAUDE.md "Structure"); the trace reader can import them from here once it is touched again.
"""
from __future__ import annotations

import json
import re

from ..store import stored_step

# Every test-suite verdict in a result, not just the first line's (as in spikes/p0/trace.py).
_EXIT = re.compile(r"^(?:[\w/]+: |[\w ]+ `[^`\n]*`: )?exit -?\d+$", re.M)
# Guard and phase notices the harness appends to a result (LOOP-1/2/3, TEST-1).
_NOTICE = re.compile(r"^(LOOP: .*|You have edited \d+ times.*|Tests after this edit.*|TEST-1: .*)$", re.M)
ARGS_CLIP = 100  # the collapsed step line in the prompt (run_prompt.PromptBuilder.history) clips here too
LONG_ARG = 120  # string args longer than this show as `<n chars>`, as in the prompt's step history
LINE_CLIP = 120


def call_of(row) -> tuple[str, dict]:
    """(note, args) of a stored step (D-201: either reply form, `store.stored_step`); ("", {}) when it holds no action."""
    data = stored_step(row) or {}
    call = data.get("call")
    args = call.get("args") if isinstance(call, dict) else None
    note = data.get("note")
    return (note if isinstance(note, str) else ""), (args if isinstance(args, dict) else {})


def args_summary(args: dict) -> str:
    """The args as the step history's collapsed line shows them: long strings become `<n chars>`."""
    if not args:
        return ""
    short = {k: (f"<{len(v)} chars>" if isinstance(v, str) and len(v) > LONG_ARG else v) for k, v in args.items()}
    return json.dumps(short)[:ARGS_CLIP]


def result_line(result: str) -> str:
    """The result's first line, or every test verdict when the result holds more than one."""
    exits = _EXIT.findall(result)
    if len(exits) > 1:
        return " ; ".join(exits)
    return result.split("\n", 1)[0][:LINE_CLIP]


def notices(result: str) -> list[str]:
    """Guard notices in a result that its first line does not already show."""
    first = result_line(result)
    return [n[:LINE_CLIP] for n in _NOTICE.findall(result) if not first.startswith(n[:60])]
