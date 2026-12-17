"""Run the P0 spike for one model configuration.

    uv run python -m spikes.p0.run --model <loaded model id> --label <name> [--tier smoke|full]
                                   [--thinking on|off] [--items E01,E02] [--max-steps 20] [--review]

Tiers, smallest first (run the small ones first, the big ones at the end):
    smoke  E01, E06, E09: one easy item and the two that separated models so far   (~2-4 min)
    p0     E01-E10, the items all P0 comparisons were made on                      (~4-7 min)
    full   all items (E01-E20 since P2 step 6)                                     (~10-15 min)
--test-first: TEST-1, the model writes rule tests in tests_model/ before any sheet/ edit (D-044 a).
--naive: a plain agent loop (chat history cut at the window, no files section, no guards), NAIVE-1, D-045 b.
--review: one REVIEW-1 step after the first passing `done` of each item (experiment C, D-038 C).
Thinking on is not a tier: in P0 it never finished a step within 8192 tokens (docs/P0.md).

Writes runs/p0/<label>/<item>.jsonl (one line per step) and runs/p0/<label>/summary.json.
The model must already be loaded in LM Studio (see docs/P0.md).
"""
from __future__ import annotations

import argparse
import json
import tomllib
from dataclasses import asdict
from pathlib import Path

from bench.kit import Project
from locarness.llm import DEFAULT_BASE_URL, OpenAICompatModel
from spikes.p0.loop import run_item

RUNS = Path(__file__).resolve().parents[2] / "runs" / "p0"
TIERS = {"smoke": ["E01", "E06", "E09"], "p0": [f"E{i:02d}" for i in range(1, 11)], "full": []}  # [] = all items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--thinking", choices=["on", "off", "default"], default="off")
    ap.add_argument("--items", default="", help="overrides --tier")
    ap.add_argument("--tier", choices=list(TIERS), default="full")
    ap.add_argument("--max-steps", type=int, default=20)
    ap.add_argument("--no-guards", action="store_true", help="disable the loop guards (LOOP-1/2) for A/B runs")
    ap.add_argument("--auto-test", action="store_true", help="the harness runs the tests after every edit (LOOP-3)")
    ap.add_argument("--frames", action="store_true", help="show each item's frame line from frames.toml (D-037 a)")
    ap.add_argument("--test-first", action="store_true", help="rule tests in tests_model/ before any sheet/ edit (TEST-1, D-044 a)")
    ap.add_argument("--naive", action="store_true", help="plain agent loop for the ablation: chat history, no files section, no guards (NAIVE-1)")
    ap.add_argument("--review", action="store_true", help="one review step before acceptance (REVIEW-1, experiment C)")
    ap.add_argument("--review-tokens", type=int, default=4096, help="max_tokens of the review call (2048 cut off 2 of 3 E06 reviews)")
    a = ap.parse_args()

    thinking = {"on": True, "off": False, "default": None}[a.thinking]
    model = OpenAICompatModel(a.model, a.base_url, thinking=thinking, label=a.label)
    project = Project()
    wanted = [i.strip() for i in a.items.split(",") if i.strip()] or TIERS[a.tier]
    items = [project.by_id[i] for i in wanted] if wanted else project.items

    out = RUNS / a.label
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    summary["config"] = {
        "model": a.model, "thinking": a.thinking, "max_steps": a.max_steps,
        "guards": not a.no_guards and not a.naive, "auto_test": a.auto_test, "frames": a.frames,
        "review": a.review, "review_tokens": a.review_tokens if a.review else None, "naive": a.naive, "test_first": a.test_first,
    }
    frames = tomllib.loads((project.root / "frames.toml").read_text())["frame"] if a.frames else {}
    for item in items:
        r = run_item(model, project, item, out / f"{item.id}-work", max_steps=a.max_steps, log_path=out / f"{item.id}.jsonl", guards=not a.no_guards, auto_test=a.auto_test, frame=frames.get(item.id, ""), review=a.review, review_tokens=a.review_tokens, naive=a.naive, test_first=a.test_first)
        summary.setdefault("items", {})[item.id] = asdict(r)
        summary_path.write_text(json.dumps(summary, indent=2))
        print(
            f"{item.id}: {r.end_reason:8} steps {r.steps:2} (invalid {r.invalid_steps}) "
            f"hidden {r.hidden_passed}/{r.hidden_total} regressions {len(r.regressions)} {r.seconds:7.1f}s"
            + (f" t1 ready@{r.t1_ready_step} tests {r.t1_tests} refused {r.t1_ready_refused}/{r.t1_edits_refused} own-fail {r.t1_done_failed_own}" if a.test_first else "")
            + (f" review {r.reviews} back {r.reviews_sent_back} invalid {r.reviews_invalid} ({r.review_seconds:.1f}s)" if a.review else ""),
            flush=True,
        )


if __name__ == "__main__":
    main()
