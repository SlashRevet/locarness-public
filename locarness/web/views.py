"""What the web UI shows, as plain dicts for JSON (D-063 first cut: run timeline + context inspector, UI-2).

Pure reads over one `Store`: every number and label the page shows is computed here, the browser only
renders it (FE-1). Nothing here writes. Unknown runs and steps raise `StoreError`, which the app turns
into a 404.
"""
from __future__ import annotations

import json
import sqlite3

from ..store import Store, StoreError
from . import steplog

# The user message's sections after the frozen prefix, in prompt order (run_prompt.PromptBuilder.build).
SECTION_HEADS = ("# Steps so far", "# Notices from the harness", "# Current files")
PREFIX_TITLE = "Frozen prefix: conventions, binding records, task"


def git_label(commit_sha: str | None, branch: str | None) -> str:
    """Where the run's work went, as `lc runs` prints it."""
    if commit_sha:
        return f"commit {commit_sha[:10]}"
    return f"branch {branch}" if branch else ""


def _run_row(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"], "item_id": row["item_id"], "started": row["started"], "ended": row["ended"],
        "end_reason": row["end_reason"], "end_label": row["end_reason"] or "unfinished",
        "commit_sha": row["commit_sha"], "branch": row["branch"], "git": git_label(row["commit_sha"], row["branch"]),
    }


def timeline(store: Store, limit: int = 200) -> list[dict]:
    """Runs newest first, one row each."""
    return [
        {**_run_row(r), "item_title": r["item_title"] or "", "steps": r["step_count"]}
        for r in store.runs(limit)
    ]


def step_row(n: int, row: sqlite3.Row) -> dict:
    """One line of the run's step log (what `spikes.p0.trace` prints per step, plus sizes)."""
    note, args = steplog.call_of(row)
    return {
        "n": n, "id": row["id"], "action": row["action"] or "INVALID", "valid": bool(row["valid"]),
        "note": note, "args": steplog.args_summary(args), "result_line": steplog.result_line(row["result"]),
        "notices": steplog.notices(row["result"]), "seconds": round(row["seconds"], 1),
        "prompt_tokens": row["prompt_tokens"], "completion_tokens": row["completion_tokens"],
        "reasoning_chars": len(row["reasoning"]),
    }


def report(store: Store, run_id: int) -> dict | None:
    """The run's summary block (SUM-1 text), its headline, and its `- Key: value` lines as fields."""
    block = store.run_summary_block(run_id)
    if block is None:
        return None
    head, *lines = block.text.splitlines()
    fields = {}
    for line in lines:
        key, sep, value = line.removeprefix("- ").partition(": ")
        if sep:
            fields[key] = value
    return {"anchor": block.label, "headline": head, "fields": fields, "text": block.text}


def run_detail(store: Store, run_id: int) -> dict:
    """The run, its item's goal, its step log, and its report (None while unfinished)."""
    row = store.run(run_id)
    item = store.record(row["item_id"])
    try:
        accept = store.item(row["item_id"])["accept_cmd"]
    except StoreError:  # a run on a record that is not a plan item: nothing to accept against
        accept = ""
    steps = [step_row(i + 1, s) for i, s in enumerate(store.run_steps(run_id))]
    return {
        **_run_row(row), "item_title": item.title, "goal": item.body, "accept": accept,
        "steps": steps, "report": report(store, run_id),
    }


def user_sections(text: str) -> list[dict]:
    """The user message cut at its section headings; the sections' texts joined give the message back exactly.

    Each heading is looked for once, at the start of a paragraph, in whichever order the prompt has them
    (D-106 puts the files before the steps; `files_first=false` the other way round). A step result quoting a
    heading could move a cut; the full text is unchanged either way.
    """
    cuts = sorted((at + 2, head) for head in SECTION_HEADS if (at := text.find(f"\n\n{head}\n")) >= 0)
    out, start, title = [], 0, PREFIX_TITLE
    for at, head in cuts:
        out.append({"title": title, "text": text[start:at], "collapsible": title in SECTION_HEADS})
        start, title = at, head
    out.append({"title": title, "text": text[start:], "collapsible": title in SECTION_HEADS})
    return out


def _messages(prompt: str) -> list[dict]:
    """The chat messages exactly as sent; a prompt that is not the JSON list is one raw message."""
    try:
        return json.loads(prompt)
    except json.JSONDecodeError:
        return [{"role": "raw", "content": prompt}]


def _sections(messages: list[dict]) -> list[dict] | None:
    """The sections of the (first) user message, for the inspector's collapsible view."""
    user = next((m for m in messages if m.get("role") == "user"), None)
    return user_sections(user["content"]) if user else None


def step_detail(store: Store, run_id: int, n: int) -> dict:
    """Step `n` (1-based) of a run: what the model was sent, what it said and thought, what the harness did."""
    store.run(run_id)
    rows = store.run_steps(run_id)
    if not 1 <= n <= len(rows):
        raise StoreError(f"run {run_id} has no step {n} (it has {len(rows)})")
    row = rows[n - 1]
    prov = store.provenance(row["id"])
    messages = _messages(row["prompt"])
    return {
        **step_row(n, row), "run_id": run_id, "count": len(rows), "messages": messages, "user_sections": _sections(messages),
        "output": row["output"], "reasoning": row["reasoning"], "result": row["result"],
        "fed": prov["fed"], "queried": prov["queried"],
    }
