"""D-210 (R-775): the template-form replies on record, read from the run stores. A run is a template-form run when its
`summary.json` has `config.cfg.reply_form == "template"`; its steps are the `code`-mode rows of every `store.db` under it. Each reply is
kept with its set (the run's label without `-r<n>`), whether the loop read it (`valid`), the step the loop read from it, and whether it
was cut at the token cap. Exact duplicates are folded with a count. Library only: `spikes/record_replies.py` writes the fixture.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from pathlib import Path


def template_runs(runs: Path) -> list[str]:
    """The labels of the runs under `runs` (runs/p0) whose summary says they ran the template reply form."""
    out = []
    for summary in sorted(runs.glob("pl-*/summary.json")):
        try:
            cfg = json.loads(summary.read_text()).get("config", {})
        except (OSError, ValueError):
            continue
        if (cfg.get("cfg") or {}).get("reply_form") == "template":
            out.append(summary.parent.name)
    return out


def run_replies(runs: Path, run: str) -> list[dict]:
    """Every reply of one run, as it was recorded: set, text, read, step (the step the loop read, None when it did not), cut."""
    out = []
    for store in sorted((runs / run).rglob("store.db")):
        db = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
        for text, valid, result, call in db.execute("SELECT output, valid, result, call FROM steps WHERE mode = 'code' ORDER BY rowid"):
            out.append({"set": re.sub(r"-r\d+$", "", run), "text": text or "", "read": bool(valid), "cut": "cut off" in (result or ""),
                        "step": json.loads(call) if valid and call else None})
        db.close()
    return out


def fold(replies: list[dict]) -> list[dict]:
    """Exact duplicates (same set, text, reading and step) folded into one entry with a `count`; in a stable order."""
    counts: Counter = Counter()
    first: dict[str, dict] = {}
    for r in replies:
        key = json.dumps([r["set"], r["text"], r["read"], r["cut"], r["step"]], sort_keys=True, ensure_ascii=False)
        counts[key] += 1
        first.setdefault(key, r)
    return [{**first[k], "count": counts[k]} for k in sorted(first, key=lambda k: (first[k]["set"], not first[k]["read"], first[k]["text"]))]


def recorded_replies(runs: Path) -> list[dict]:
    return fold([r for run in template_runs(runs) for r in run_replies(runs, run)])
