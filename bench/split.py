"""Run an item as its slices through the product loop (D-202); the model must already be loaded.

    uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --label pl-split-e15-r1 --item E15 --hooks prove,minimap \
        --no-profiles --restarts 0 --context 16384 --max-output 4096

The slices are `bench/spreadsheet/splits/<item>.toml`; the parent's hidden tests score the shared workspace. A slice whose
attempt ends without passing its acceptance is attempted again on the workspace as it was before it, `--restarts` times
under `--escalation`, as a whole item is (D-206, D-105, D-117); `--restarts 0` is the arm the earlier sets ran. `--profiles`
is refused rather than ignored (D-088: a flag that does nothing silently changed a screening once): the slices run on the
one model given.
"""
from __future__ import annotations

from bench.kit import Project, hidden_text
from bench.run import bench_options, build_model, build_parser, model_profile_problem, preflight_args
from bench.runner import parse_overrides, run_preflight, write_summary
from bench.slices import run_split
from spikes.p0.run import RUNS


def main() -> None:
    ap = build_parser()
    ap.add_argument("--item", default="E15", help="the parent item; its slices are splits/<item>.toml")
    a = ap.parse_args()
    if not a.label.startswith("pl-"):
        ap.error("product-loop labels start with pl- (they share runs/p0 with the spike)")
    if a.profiles:
        ap.error("slices run on the one model given: pass --no-profiles")
    try:
        overrides = parse_overrides(a.cfg)
    except ValueError as e:
        ap.error(str(e))
    if problem := model_profile_problem(a):
        ap.error(problem)
    problem, note = run_preflight(*preflight_args(a))  # D-213: before the first model call
    if note:
        print(note)
    if problem:
        ap.error(problem)
    opts = bench_options(a, overrides)
    out = RUNS / a.label
    out.mkdir(parents=True, exist_ok=True)
    config = {"loop": "product-split", "item": a.item, "model": a.model, "thinking": "on" if a.thinking else "off",
              "budget": opts.budget, "budget_per_goal": opts.budget_per_goal, "hooks": opts.hooks, "context": opts.context_tokens,
              "max_output": opts.max_output_tokens, **({"model_profile": a.model_profile} if a.model_profile else {}), "restarts": opts.restarts, "escalation": opts.escalation, **({"cfg": overrides} if overrides else {}),
              "regression_proofs": opts.regression_proofs}
    entries = run_split(Project(), a.item, build_model(a), opts, out)
    write_summary(out, config, entries)
    for e in entries.values():
        hidden = f" {hidden_text(e)} regressions {len(e['regressions'])}" if "hidden_total" in e else ""
        notes = (f" attempts {e['attempts']}" if e.get("attempts", 1) > 1 else "") + ("" if e.get("handed_on", True) else " NOT HANDED ON") + (f" stopped at {e['stopped_at']}" if "stopped_at" in e else "")
        print(f"{e['item']}: {e['end_reason']:8} steps {e['steps']:2}{hidden} {e['seconds']:7.1f}s{notes}", flush=True)


if __name__ == "__main__":
    main()
