"""D-122's criterion (0) and (3) (R-618): recorded step prompts sent again to a server, one call each, read back.

Each prompt is a step's `prompt` from a project store (the messages the model saw); its action list is parsed from the
system message, so the call carries the same schema the run used, and the reply is validated as the loop does. Per call:
valid or not, the action, completion tokens, seconds, tokens per second, finish reason, and, with thinking, the reasoning's
length in tokens (counted by the server's `/tokenize` where it has one, else none). Nothing is written but `--out`.

    uv run python -m spikes.replay_calls --base-url http://127.0.0.1:1234/v1 --model qwen3.8-27b@q2_k_xl \
        --store runs/rust_project-copy/.locarness/project.db --steps 18:1,18:8,18:15,18:22 --out runs/d122/lmstudio-arm.json
    uv run python -m spikes.replay_calls ... --thinking --max-tokens 16384 --steps 17:17,19:5,19:9,17:18,19:7
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

import httpx

from locarness.actions import Action, action_schema, validate
from locarness.llm import OpenAICompatModel, Sampling

_ACTION_LINE = re.compile(r"^- (\w+)\(([^)]*)\): (.*)$", re.M)


def prompt_actions(messages: list[dict]) -> list[Action]:
    """The actions the step offered, read from its system message's action list (`- name(arg: type, …): description`)."""
    system = next(m["content"] for m in messages if m["role"] == "system")
    out = []
    for name, sig, desc in _ACTION_LINE.findall(system):
        args = dict(a.strip().split(": ", 1) for a in sig.split(",") if a.strip())
        out.append(Action(name, desc, args))
    return out


def step_prompt(store: Path, run: int, n: int) -> list[dict]:
    rows = sqlite3.connect(store).execute("select prompt from steps where run_id=? order by id", (run,)).fetchall()
    return json.loads(rows[n - 1][0])


def reasoning_tokens(base_url: str, text: str) -> int | None:
    root = base_url.rsplit("/v1", 1)[0]
    try:
        r = httpx.post(f"{root}/tokenize", json={"content": text}, timeout=30)
        return len(r.json()["tokens"]) if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError, KeyError):
        return None


def replay(model: OpenAICompatModel, store: Path, run: int, n: int, max_tokens: int, sampling: Sampling | None = None) -> dict:
    messages = step_prompt(store, run, n)
    actions = prompt_actions(messages)
    c = model.complete(messages, action_schema(actions), max_tokens=max_tokens, temperature=0.3, sampling=sampling)
    checked = validate(c.data, actions) if c.data is not None else (c.parse_error or "no JSON")
    ok = not isinstance(checked, str)
    return {"step": f"{run}:{n}", "valid": ok, "action": checked[0] if ok else None, "error": None if ok else checked,
            "prompt_tokens": c.prompt_tokens, "completion_tokens": c.completion_tokens, "seconds": round(c.seconds, 2),
            "tokens_per_s": round(c.completion_tokens / c.seconds, 1) if c.seconds else None, "finish": c.finish_reason,
            "reasoning_chars": len(c.reasoning), "reasoning_tokens": reasoning_tokens(model.base_url, c.reasoning) if c.reasoning else 0,
            "text": c.text}  # the reply as written, so two servers' or two settings' replies to one prompt can be compared (R-882)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--steps", required=True, help="run:step,… (1-based step numbers)")
    ap.add_argument("--thinking", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sampling", help="D-200: a JSON object of Sampling fields, `{}` for its defaults; unset = the temperature alone")
    a = ap.parse_args()
    model = OpenAICompatModel(a.model, a.base_url, thinking=a.thinking, timeout=900)
    rows = []
    for spec in a.steps.split(","):
        run, n = (int(x) for x in spec.split(":"))
        rows.append(replay(model, a.store, run, n, a.max_tokens, Sampling(**json.loads(a.sampling)) if a.sampling else None))
        r = rows[-1]
        print(f"{r['step']:>6} valid={r['valid']!s:5} {r['action'] or r['error']!s:24} ct={r['completion_tokens']:>5} "
              f"{r['seconds']:>6}s {r['tokens_per_s']!s:>6} tok/s finish={r['finish']} reasoning_tokens={r['reasoning_tokens']}")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
