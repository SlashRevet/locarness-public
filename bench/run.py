"""Run benchmark items through the product loop (D-052); the model must already be loaded.

    uv run python -m bench.run --model p0 --label pl-base-r1 --tier p0 [--items E06] [--hooks test_first]
    uv run python -m bench.run --model p0 --label pl-probe-r1 --set probe      # or --set regression (items.toml)
    uv run python -m bench.run --model p0 --label pl-l5-r1 --set probe --cfg stall_repeats=3 --cfg cutoffs_per_run=2
    uv run python -m spikes.p0.ab_report pl-base pl-t1 E01,E02,E03,E04,E05,E06,E07,E08,E09,E10
    uv run python -m spikes.p0.trace pl-base     # every failed item run, step by step (READ-1)
Labels start with `pl-` so product-loop runs never mix with the spike's.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import threading

from bench.kit import Project, hidden_text
from bench.runner import BenchOptions, engine_facts, parse_overrides, run_bench_item, run_preflight, select_items, write_summary
from bench.profiles import model_for
from locarness.backend import PROFILES, step_settings
from locarness.attempts import escalation
from locarness.llm import DEFAULT_BASE_URL, OpenAICompatModel
from spikes.p0.run import RUNS, TIERS


def build_parser() -> argparse.ArgumentParser:
    """The CLI; every default that feeds `BenchOptions` comes from `BenchOptions`, never a literal or a store-true flag
    (a store-true flag once overrode the adopted regression-proofs default and a screening ran without them, D-088;
    the four remaining literals followed, R-019; WIRING-1 pins it)."""
    defaults = BenchOptions()
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--tier", choices=list(TIERS), default="p0")
    ap.add_argument("--items", default="", help="overrides --set and --tier")
    ap.add_argument("--set", default="", choices=["", "regression", "probe"], help="the item set from items.toml; overrides --tier")
    ap.add_argument("--hooks", default=",".join(defaults.hooks), help="hooks for every item, comma-separated (default: prove,minimap; pass '' to opt out)")
    ap.add_argument("--budget", type=int, default=defaults.budget)
    ap.add_argument("--budget-per-goal", type=int, default=defaults.budget_per_goal, help="BUDGET-1 (D-079): extra steps per proof goal with --hooks prove; 0 = off")
    ap.add_argument("--regression-proofs", action=argparse.BooleanOptionalAction, default=defaults.regression_proofs,
                    help="PROVE-1b (D-080): earlier items' proofs run as regression proofs (needs --hooks prove); default on since 2026-10-08")
    ap.add_argument("--role", default=defaults.role, help="ROLE-1: a key of bench/roles.toml (R0-R3); default: the loop's opening")
    ap.add_argument("--thinking", action="store_true", help="probe only (D-027): thinking on; the default is off")
    ap.add_argument("--auto-think", action="store_true", help="Item #26: start No-Think and flip Think-ON on the fly when edit-thrash is detected")
    ap.add_argument("--effort", choices=["low", "medium", "high", "xhigh"], default=None,
                    help="D-109: with --thinking, the chat template's reasoning_effort; None = the template's default")
    ap.add_argument("--context", type=int, default=defaults.context_tokens, help="context tokens the loop plans with (wide-32k: 32768)")
    ap.add_argument("--max-output", type=int, default=defaults.max_output_tokens, help="STEP-1 cap per step")
    ap.add_argument("--restarts", type=int, default=defaults.restarts, help="D-105: restarts of an attempt a guard ended (blocked); 0 = off")
    ap.add_argument("--escalation", choices=["same", "same_all", "think_second"], default=defaults.escalation,
                    help="D-117: same = blocked; same_all = blocked or budget (same profile); think_second = blocked or budget with thinking")
    ap.add_argument("--profiles", action=argparse.BooleanOptionalAction, default=defaults.profiles,
                    help="D-112: a profile per item (items.toml `profile`; the rule only recorded) sets thinking per item; default on since R-335; --no-profiles = one mode for every item")
    ap.add_argument("--model-profile", default=defaults.model_profile, choices=["", *PROFILES],
                    help="D-215: a model profile (backend.PROFILES): its context, step cap, sampling and reasoning level for this run; the load it names is `lc model up <profile>`")
    ap.add_argument("--cfg", action="append", default=[], metavar="KEY=VALUE",
                    help="set a RunConfig field, repeatable, e.g. stall_repeats=3, cutoffs_per_run=2, list_dir_on_miss=true")
    ap.add_argument("--repair", action="store_true", help="Phase 2 opt-in: capture F-### on failure, run bounded AST-scoped repair (1-2 tries), emit escalation_F-###.md on cap")
    ap.add_argument("--self-rescue", action=argparse.BooleanOptionalAction, default=defaults.self_rescue,
                    help="run try_local_self_rescue after repair retry cap (default: on; --no-self-rescue to opt out)")
    ap.add_argument("--edge-audit", action="store_true", help="opt-in synthetic edge-case audit after already-accepted runs (default: off)")
    ap.add_argument("--auto-split", action=argparse.BooleanOptionalAction, default=defaults.auto_split,
                    help="full-power triage + scope_heal + incremental autosplit on non-accepted attempts (default: on; --no-auto-split to opt out)")
    ap.add_argument("--split-first", action="store_true", help="start directly with incremental sub-slices before Attempt 1")
    ap.add_argument("--pre-walk", action="store_true", help="run a 1-shot read-only 4-question codebase comprehension pass before Step 1")
    ap.add_argument("--pre-walk-thinking", action="store_true", help="enable thinking mode ONLY for the 1-shot pre-walk pass (implies --pre-walk)")
    ap.add_argument("--hints", default=defaults.hints, help="optional path to external task hints (.toml or .md; also auto-loads .locarness/hints.toml)")
    ap.add_argument("--extensions", default="", help="comma-separated opt-in Item #11 extension specs")
    ap.add_argument("--commands", default="", help="optional path to Item #27 commands.toml (auto-enables `cmd_templates`)")
    ap.add_argument("--workers", type=int, default=1, help="parallel item workers (default: 1; supports comma-separated --base-url endpoints)")
    return ap


def bench_options(a: argparse.Namespace, overrides: dict) -> BenchOptions:
    """The run's options from the parsed CLI: one place, so a replay of a recorded run builds them the same way (D-088)."""
    context, cap, overrides = a.context, a.max_output, dict(overrides)
    if a.model_profile:  # PROFILE-bench: D-215, the profile's values for what it fixes; an explicit `--cfg sampling=` still wins
        step = step_settings(a.model_profile)
        context, cap = PROFILES[a.model_profile]["context"], step.max_output or a.max_output
        overrides = {**({"sampling": step.sampling} if step.sampling else {}), **overrides}
    if a.auto_think:
        overrides["auto_think"] = True
    if getattr(a, "extensions", ""):
        overrides["extensions"] = [e.strip() for e in a.extensions.split(",") if e.strip()]
    if getattr(a, "commands", ""):
        overrides["commands_file"] = a.commands.strip()
    return BenchOptions(budget=a.budget, hooks=[h for h in a.hooks.split(",") if h], role=a.role,
                        context_tokens=context, max_output_tokens=cap, run_overrides=overrides,
                        budget_per_goal=a.budget_per_goal, regression_proofs=a.regression_proofs,
                        restarts=a.restarts, profiles=a.profiles, escalation=a.escalation, model_profile=a.model_profile,
                        repair=a.repair, self_rescue=a.self_rescue, edge_audit=a.edge_audit, auto_split=a.auto_split, split_first=a.split_first,
                        pre_walk=a.pre_walk or a.pre_walk_thinking, pre_walk_thinking=a.pre_walk_thinking, hints=a.hints)


def model_profile_problem(a: argparse.Namespace) -> str | None:
    """D-215: what a run with `--model-profile` cannot do, said before any call (None when it can): the profile sets the context and the
    cap (a different `--context` or `--max-output` is two answers), and a profile that fixes a reasoning level is not Qwen's thinking."""
    if not a.model_profile:
        return None
    defaults, name = BenchOptions(), a.model_profile
    for flag, given, default, fixed in (("--context", a.context, defaults.context_tokens, PROFILES[name]["context"]),
                                        ("--max-output", a.max_output, defaults.max_output_tokens, step_settings(name).max_output)):
        if fixed and given not in (default, fixed):
            return f"{flag} {given} and --model-profile {name} ({fixed}) are two answers: the profile sets it"
    if step_settings(name).reasoning is None:
        return None
    if a.thinking or a.profiles:
        return f"--model-profile {name} sets a reasoning level: pass --no-profiles and no --thinking (Qwen's thinking switch is another model's setting)"
    if a.restarts > 0 and escalation(a.escalation).later is not None:
        return f"--model-profile {name} sets a reasoning level: --restarts {a.restarts} with --escalation {a.escalation} would restart with Qwen's thinking; pass --restarts 0 or --escalation same"
    return None


def preflight_args(a: argparse.Namespace) -> tuple:
    """The arguments of `run_preflight` (D-213): a run with `--model-profile` checks the load against that profile, on the project's
    configured model key and identifier (`[model] key` names the model the profile is loaded for)."""
    if not a.model_profile:
        return a.base_url, a.model
    from dataclasses import replace
    from locarness.config import load_config
    return a.base_url, a.model, replace(load_config(Path.cwd()), profile=a.model_profile)



def build_model(a: argparse.Namespace, base_url: str | None = None) -> OpenAICompatModel:
    """The bench's model client from the parsed arguments; `--effort` reaches it only with `--thinking` (D-109)."""
    level = step_settings(a.model_profile).reasoning if a.model_profile else None  # REASONING-bench: D-215, the profile's level, no thinking switch
    return OpenAICompatModel(a.model, base_url or a.base_url, thinking=None if level else a.thinking, reasoning=level,
                             effort=a.effort if a.thinking else None, label=a.label)  # D-109: --effort reaches the model


def parse_base_urls(raw: str) -> list[str]:
    """Split comma-separated `--base-url` endpoints into a clean non-empty list."""
    return [u.strip() for u in (raw or "").split(",") if u.strip()] or [DEFAULT_BASE_URL]


def _execute_items(project: Project, items: list, a: argparse.Namespace, opts: BenchOptions, out: Path, config: dict, urls: list[str]) -> None:
    lock = threading.Lock()
    workers = max(1, int(getattr(a, "workers", 1)))
    default_models = [build_model(a, u) for u in urls]

    def _run_one(idx: int, item) -> None:
        url = urls[idx % len(urls)]
        chosen, record = model_for(project, item, a.model, url, a.label) if opts.profiles else (default_models[idx % len(urls)], {})
        e = run_bench_item(project, item, chosen, opts, out)
        if record:
            e["profile"] = record
        line = (f"{item.id}: {e['end_reason']:8} steps {e['steps']:2} (invalid {e['invalid_steps']}) "
                f"{hidden_text(e)} regressions {len(e['regressions'])} {e['seconds']:7.1f}s"
                + (f" t1 ready@{e['t1_ready_step']}" if "test_first" in opts.hooks else ""))
        with lock:
            write_summary(out, config, {item.id: e})
            print(line, flush=True)

    if workers == 1 or len(items) <= 1:
        for idx, item in enumerate(items):
            _run_one(idx, item)
        return
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        futs = [pool.submit(_run_one, idx, item) for idx, item in enumerate(items)]
        for f in as_completed(futs):
            f.result()


def main() -> None:
    ap = build_parser()
    a = ap.parse_args()
    if not a.label.startswith("pl-"):
        ap.error("product-loop labels start with pl- (they share runs/p0 with the spike)")
    try:
        overrides = parse_overrides(a.cfg)
    except ValueError as e:
        ap.error(str(e))

    if a.profiles and a.thinking:
        ap.error("--profiles chooses thinking per item (the default since R-335); --thinking sets it for every item: pass --no-profiles with --thinking, one or the other (D-112)")  # PROFILE-cli-mix
    if problem := model_profile_problem(a):
        ap.error(problem)
    urls = parse_base_urls(a.base_url)
    for idx, u in enumerate(urls):
        p_args = preflight_args(a) if len(urls) == 1 else (u, a.model)
        problem, note = run_preflight(*p_args)  # D-213: before the first model call
        if note and idx == 0:
            print(note)
        if problem:
            ap.error(problem)
    project = Project()
    items = select_items(project, a.items, a.set, TIERS[a.tier])
    opts = bench_options(a, overrides)
    out = RUNS / a.label
    out.mkdir(parents=True, exist_ok=True)
    engine, engine_notice = engine_facts(urls[0], a.model, out)  # D-213's amendment: the engine of this set, read once before its first item
    if engine_notice:
        print(engine_notice)
    config = {"loop": "product", "model": a.model, "thinking": "per item" if a.profiles else ("on" if a.thinking else "off"), "budget": opts.budget,
              **({"profiles": True} if a.profiles else {}),
              **({"effort": a.effort} if a.effort else {}),
              **({"model_profile": a.model_profile} if a.model_profile else {}),
              "hooks": opts.hooks, "role": opts.role or "default", "context": opts.context_tokens, "max_output": opts.max_output_tokens,
              **({"cfg": overrides} if overrides else {}), **({"budget_per_goal": a.budget_per_goal} if a.budget_per_goal else {}),
              **({"restarts": a.restarts} if a.restarts else {}),
              **({"escalation": a.escalation} if a.escalation != "same" else {}),
              **({"engine": engine} if engine else {}),
              "regression_proofs": a.regression_proofs}  # always recorded: the effective value, so a readout can check the arm
    _execute_items(project, items, a, opts, out, config, urls)


if __name__ == "__main__":
    main()
