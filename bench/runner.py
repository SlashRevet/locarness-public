"""Benchmark items through the PRODUCT loop (`locarness/run.py`), not the frozen spike loop (D-052).

One item = a fresh workspace and a fresh store: the benchmark item becomes an approved plan item (the
request as its goal, the benchmark's test command as its acceptance), the run uses the product loop's
own settings (STEP-1 4096, LOOP-4, ACCEPT-0, OUT-1), and the hidden tests score the result. The output
has the spike runner's layout, so `spikes.p0.ab_report`, `trace`, and `test1_report` read it unchanged:
    runs/p0/<label>/summary.json, <item>.jsonl (the store's steps), <item>-work/ws, <item>-work/store.db
With a restart (D-105, `restarts`), an earlier attempt keeps its steps as <item>-a<n>.jsonl and <item>-a<n>-work/.
"""
from __future__ import annotations

import json
import shutil
import time
import tomllib
from dataclasses import asdict, dataclass, field, fields, is_dataclass, replace
from pathlib import Path

from bench.kit import TEST_CMD, Item, Project
from bench.proofs import goals, install, install_regression_proofs, proof_file
from locarness.attempts import escalation, model_for, run_attempts
from locarness.budget import PER_GOAL
from locarness.llm import ChatModel, Sampling
from locarness.run import RunConfig, RunRefused, run_item
from locarness.store import stored_step
from locarness.store import Store


@dataclass
class BenchOptions:
    budget: int = 20  # steps per item, as in the spike runs
    hooks: list[str] = field(default_factory=lambda: ["prove", "minimap"])  # full-power default hooks (pass --hooks "" to opt out)
    role: str = ""  # ROLE-1: a key of bench/roles.toml; "" = the loop's default opening
    context_tokens: int = 16384  # the loop's defaults (D-034 fast-16k); a probe may widen them
    max_output_tokens: int = 4096
    run_overrides: dict[str, object] = field(default_factory=dict)  # RunConfig fields set by `--cfg KEY=VALUE`
    budget_per_goal: int = PER_GOAL  # BUDGET-1 (D-077, default since D-079): extra steps per proof goal on top of `budget`, with the `prove` hook
    regression_proofs: bool = True  # PROVE-1b (D-080): earlier items' proofs under tests_regress/ run as regression proofs; default on since 2026-10-08 (adopted after pl-inv2)
    profiles: bool = True  # D-112: a profile per item (the table; the rule only recorded, R-332) decides thinking per item; default on since 2026-10-11 (R-335: the mixed probe set 8 of 8 on one load); False = one mode for every item
    restarts: int = 1  # D-105: attempts a guard ended (`blocked`) run again on a fresh start state, at most this often; default 1 since 2026-10-11 (R-260: two probe sets 20/24 and 22/24, 8 restarts, 4 won); 0 = the plain arm
    model_profile: str = ""  # D-215: a key of backend.PROFILES whose context, step cap, sampling and reasoning level this run takes ("" = none: today's flags); needs --no-profiles
    escalation: str = "think_second"  # D-117: which endings restart and the later attempt's profile; default "think_second" (blocked or budget, then thinking) since 2026-10-12 (R-370: E15 10/10, E08 10/10); "same" = D-105's plain restart
    repair: bool = False  # Phase 2 opt-in: capture F-### on failed prove/accept, run bounded AST-scoped repair (1-2 tries), emit escalation_F-###.md on cap
    self_rescue: bool = True  # Phase 2 self-rescue after repair retry cap (opt-out: --no-self-rescue)
    edge_audit: bool = False  # opt-in synthetic edge-case audit after already-accepted runs (default off; matches lc headless)
    auto_split: bool = True  # full-power default: triage + scope_heal + incremental autosplit on non-accepted attempts (opt-out: --no-auto-split)
    split_first: bool = False  # opt-in: start directly with incremental sub-slices before Attempt 1
    pre_walk: bool = False  # opt-in: 1-shot read-only 4-question codebase comprehension pass before Step 1
    pre_walk_thinking: bool = False  # opt-in: enable thinking ONLY for the 1-shot pre-walk call
    hints: str = ""  # optional path to external task hints (.toml or .md; also auto-loads .locarness/hints.toml)


def role_opening(key: str) -> str | None:
    if not key:
        return None
    roles = tomllib.loads((Path(__file__).parent / "roles.toml").read_text())
    if key not in roles:
        raise ValueError(f"unknown role {key!r}; known: {sorted(roles)}")
    return roles[key]["opening"]


def select_items(project: Project, ids: str = "", item_set: str = "", tier_ids: list[str] | None = None) -> list[Item]:
    """Precedence: explicit ids, then a set from items.toml ("regression" / "probe"), then a tier's ids, else all."""
    wanted = [i.strip() for i in ids.split(",") if i.strip()]
    if wanted:
        return [project.by_id[i] for i in wanted]
    if item_set:
        chosen = [i for i in project.items if i.set == item_set]
        if not chosen:
            raise ValueError(f"no items in set {item_set!r}")
        return chosen
    return [project.by_id[i] for i in tier_ids] if tier_ids else project.items


def run_config(project: Project, item: Item, role: str | None = None, opts: BenchOptions | None = None) -> RunConfig:
    """The model writes sheet/; sees sheet/ and the item's acceptance test (as the spike did); the earlier items' test
    files are named, not shown (INV-1, D-084); git off."""
    opts = opts or BenchOptions()
    cfg = RunConfig(write_roots=["sheet"], protected=["tests"], show_roots=["sheet", f"tests/{item.visible}"],
                    list_roots=["tests"], spec=project.spec, git=False, role=role,
                    context_tokens=opts.context_tokens, max_output_tokens=opts.max_output_tokens,
                    enable_find_symbol=True, micro_cot=False, forbid_large_rewrite_lines=180, edits_before_test=2, noop_runs_checks=True, circles_to_escalate=3)
    return replace(cfg, **opts.run_overrides)


VALUE_UNITS = {"sampling": Sampling}  # RunConfig fields set from a JSON object: `--cfg sampling='{"top_k": 40}'` (D-200)


def parse_overrides(pairs: list[str]) -> dict[str, object]:
    """`KEY=VALUE` strings to RunConfig overrides: none -> None, true/false -> bool, digits -> int, a JSON list or object
    as JSON, else str; a field whose value is a unit (`sampling`, D-200) takes the object's keys, `{}` its defaults.
    Raises ValueError for a malformed pair or a key that is no RunConfig field."""
    known = {f.name for f in fields(RunConfig)}
    out: dict[str, object] = {}
    for pair in pairs:
        key, sep, raw = pair.partition("=")
        if not sep or key not in known:
            raise ValueError(f"--cfg {pair!r}: expected KEY=VALUE with KEY one of {sorted(known)}")
        value = _value(raw)
        out[key] = VALUE_UNITS[key](**value) if key in VALUE_UNITS and isinstance(value, dict) else value  # CFG-unit: D-200
    return out


def _value(raw: str) -> object:
    low = raw.lower()
    if low == "none":
        return None
    if low in ("true", "false"):
        return low == "true"
    if raw.startswith(("[", "{")):  # a JSON list: `--cfg list_roots=[]` (D-088), `--cfg minimap_sources='["request","edited"]'` (D-092)
        return json.loads(raw)
    return int(raw) if raw.isdigit() else raw


def server_problem(base_url: str, model: str) -> str | None:
    """PRIN-12: a run must be loud when it cannot work. None when the server answers and lists the model;
    else what is wrong (36 runs once ended `error` in 0.2 s each because the API server was not started)."""
    import httpx
    try:
        r = httpx.get(f"{base_url.rstrip('/')}/models", timeout=5.0)
        r.raise_for_status()
    except Exception as e:  # connection refused, timeout, bad status
        return f"no model server at {base_url}: {e}. Start it: ~/.lmstudio/bin/lms server start; load the model: lms load ... --identifier {model}"
    ids = [m.get("id") for m in r.json().get("data", [])]
    return None if model in ids else f"model {model!r} is not loaded at {base_url} (loaded: {ids or 'none'}); run lms load ... --identifier {model}"


NOT_CHECKED = "load not checked by PRE-1: this server or model is not the configured LM Studio load (D-213); only the model list was asked"


def run_preflight(base_url: str, model: str, cfg=None) -> tuple[str | None, str]:
    """D-213 (PRE-1's first form): what a script does before its first model call. When the run's server is the configured LM Studio
    and its model the configured key or identifier, the load is read back (`locarness.preflight`) in place of trusting `/v1/models`,
    which lists every downloaded model, loaded or not (R-796); the result is (the failure's message or None, ""). For any other server
    it is today's `server_problem` and a one-line note that the load is not checked. The caller prints the note and stops on a problem."""
    from locarness import preflight
    from locarness.config import load_config
    cfg = cfg or load_config(Path.cwd())
    if preflight.lmstudio_run(cfg, base_url, model):
        failures = preflight.check_config(cfg)
        return (preflight.message(failures) if failures else None), ""
    return server_problem(base_url, model), NOT_CHECKED


def engine_facts(base_url: str, model: str, out: Path, cfg=None) -> tuple[dict | None, str]:
    """D-213's amendment (R-882, R-902): the engine of the configured load, for a set's summary (once, at the set's start; no model call). None when the run is not on the
    configured LM Studio load. The second value is the one line that says when the package, version or draft setting differs from the engine the previous summary in `out`
    names ("" when the same, when `out` holds none, or when either is unknown); the line is also kept in the dict."""
    from locarness import preflight
    from locarness.config import load_config
    from locarness.engine import Engine, difference
    cfg = cfg or load_config(Path.cwd())
    if not preflight.lmstudio_run(cfg, base_url, model):
        return None, ""
    engine = preflight.read_engine(cfg)
    path = out / "summary.json"
    try:
        earlier = Engine.from_dict(json.loads(path.read_text())["config"]["engine"]) if path.exists() else None
    except (ValueError, KeyError, TypeError):
        earlier = None
    diff = difference(earlier, engine)
    return {**engine.to_dict(), **({"differs": diff} if diff else {})}, diff


def run_bench_item(project: Project, item: Item, model: ChatModel, opts: BenchOptions, out: Path) -> dict:
    """Run one item through the product loop and score it; returns its summary entry. D-105: an attempt that ended in
    one of the escalation's endings (`blocked`; D-117's `think_second` also `budget`) runs again on a fresh start state up
    to `opts.restarts` times, under the escalation's later profile; the last attempt is scored, the seconds count every
    attempt, and the entry names the attempts and the first one's ending."""
    esc = escalation(opts.escalation)
    dead_ends: list[str] = []
    repair_metas: list[dict] = []

    def _run_try(k: int):
        res = _attempt(project, item, model_for(model, esc, k), opts, out, k, dead_ends=dead_ends[-1] if dead_ends else "")
        out_k, rows_k, ws_k, work_k, secs_k, ref_k = res
        if opts.repair and out_k is not None and out_k.end_reason != "accepted":
            out_k, rows_k, rep_s, rmeta = _run_phase2_repair(project, item, model_for(model, esc, k), opts, ws_k, work_k, out_k, rows_k)
            secs_k += rep_s
            if rmeta:
                repair_metas.append(rmeta)
            res = (out_k, rows_k, ws_k, work_k, secs_k, ref_k)
        if out_k is not None and out_k.end_reason != "accepted":
            from locarness.triage import dead_ends_notice
            if note := dead_ends_notice([dict(r) for r in rows_k], out_k.end_reason, getattr(out_k, "last_test", "")):
                dead_ends.append(note)
        return res

    tries = run_attempts(_run_try, lambda a: a[0].end_reason if a[0] else None, opts.restarts, esc)
    best_idx = len(tries) - 1
    if len(tries) > 1 and (tries[-1][0] is None or tries[-1][0].end_reason != "accepted"):
        from locarness.ratchet import pick_best_workspace
        ws_paths = [out / (f"{item.id}-work" if i == len(tries) - 1 else f"{item.id}-a{i + 1}-work") / "ws" for i in range(len(tries))]
        rc_sb = run_config(project, item, role_opening(opts.role), opts).sandbox
        best_idx = pick_best_workspace(ws_paths, TEST_CMD, hooks=list(opts.hooks), sandbox=rc_sb)
        outcome, rows, _, _, _, refused = tries[best_idx]
        ws, work = ws_paths[best_idx], ws_paths[best_idx].parent
    else:
        outcome, rows, ws, work, _, refused = tries[-1]
    extra_s, repair_meta = 0.0, (repair_metas[best_idx] if best_idx < len(repair_metas) else (repair_metas[-1] if repair_metas else None))
    if opts.repair and opts.edge_audit and outcome is not None and outcome.end_reason == "accepted":
        outcome, rows, extra_s, repair_meta = _run_phase2_repair(project, item, model, opts, ws, work, outcome, rows)
    entry = _entry(item, model, outcome, rows, round(sum(a[4] for a in tries) + extra_s, 1), project.score(item, ws, work / "score"))
    entry["attempts"] = len(tries)
    if len(tries) > 1:
        entry["first_end"] = tries[0][0].end_reason
        if best_idx != len(tries) - 1:
            entry["best_attempt"] = best_idx + 1
    if repair_meta:
        entry["repair"] = repair_meta
    if outcome is None:
        entry["refused"] = refused
    return entry


def _run_phase2_repair(project: Project, item: Item, model: ChatModel, opts: BenchOptions, ws: Path, work: Path, outcome, rows):
    """Unified Phase 2 pipeline: failed prove -> F-### repair; accepted -> edge_audit -> F-### repair if edge assertion fails."""
    from types import SimpleNamespace
    from locarness.ast_index import init_ast_anchors
    from locarness.edge_audit import cleanup_edge_audit, run_edge_audit
    from locarness.escalation import write_escalation_bundle
    from locarness.repair import run_slice_repair

    t0 = time.monotonic()
    init_ast_anchors(ws, roots=["sheet"])
    verify_cmd = TEST_CMD
    failed_out = outcome
    edge_meta = None
    if outcome.end_reason == "accepted":
        edge = run_edge_audit(ws, model, item.request, list(outcome.files_changed) or ["sheet"], TEST_CMD)
        edge_meta = {"status": edge["status"], "reason": edge.get("reason", ""), "tail": edge.get("tail", ""), "cases": edge.get("cases", [])}
        if edge["status"] != "failed":
            return outcome, rows, time.monotonic() - t0, {"edge_audit": edge_meta}
        verify_cmd = edge["verify_cmd"]
        failed_out = SimpleNamespace(end_reason="edge_audit_failed", last_test=edge["output"], report={}, files_changed=outcome.files_changed)

    store = Store(work / "store.db")
    if not any(d["tag"] == "slice" for d in store.domains()):
        store.add_domain("slice", "Scoped repair", kind="code")
    rc = run_config(project, item, role_opening(opts.role), opts)
    sdef = {"title": item.title, "goal": item.request, "write_roots": list(rc.write_roots), "accept_cmd": verify_cmd, "budget": max(12, opts.budget), "hooks": list(opts.hooks)}
    from locarness.ratchet import score_workspace, settle_if_worse
    from locarness.workspace import restore_workspace, snapshot_workspace
    snap = snapshot_workspace(ws)
    pre_scored = None if outcome.end_reason == "accepted" else score_workspace(ws, verify_cmd, hooks=list(opts.hooks), sandbox=rc.sandbox)
    try:
        rep = run_slice_repair(ws, store, model, rc, sdef, failed_out, model.model, run_fn=run_item, escalate_fn=write_escalation_bundle, self_rescue=opts.self_rescue)
    finally:
        cleanup_edge_audit(ws)
    if not rep["repaired"]:
        if outcome.end_reason == "accepted" or pre_scored is None:
            restore_workspace(ws, snap)
        else:
            settle_if_worse(ws, snap, pre_scored[0], verify_cmd, hooks=list(opts.hooks), sandbox=rc.sandbox)
    new_out = rep["outcome"] if rep["repaired"] else outcome
    new_rows = store.run_steps(new_out.run_id) if new_out and rep["repaired"] else rows
    meta = {"failure_id": rep["failure_id"], "repaired": rep["repaired"]}
    if edge_meta:
        meta["edge_audit"] = edge_meta
    if rep.get("escalation"):
        meta["escalation_bundle"] = rep["escalation"]["relative_path"]
    if rep.get("promotion"):
        meta["promotion"] = rep["promotion"]
    return new_out, new_rows, time.monotonic() - t0, meta


def move_aside(out: Path, name: str, k: int) -> None:
    """D-105: before attempt k > 1 of `name` (an item or, D-206, a slice), the previous attempt's work folder and steps move
    aside to <name>-a<k-1>-work and <name>-a<k-1>.jsonl."""
    (out / f"{name}-work").rename(out / f"{name}-a{k - 1}-work")
    (out / f"{name}.jsonl").rename(out / f"{name}-a{k - 1}.jsonl")


def _attempt(project: Project, item: Item, model: ChatModel, opts: BenchOptions, out: Path, k: int, *, dead_ends: str = "") -> tuple:
    """One attempt on a fresh start state: (outcome, rows, ws, work, seconds, refused). Before attempt k > 1 the previous
    attempt's work folder and steps move aside to <item>-a<k-1>-work and <item>-a<k-1>.jsonl (D-105)."""
    work = out / f"{item.id}-work"
    if k > 1:
        move_aside(out, item.id, k)
    if work.exists():
        shutil.rmtree(work)
    ws = work / "ws"
    project.make_workspace(item, ws)
    budget = opts.budget
    if "prove" in opts.hooks:
        budget += opts.budget_per_goal * _install_proofs(project, item, ws)
        if opts.regression_proofs:
            install_regression_proofs(project, item, ws)
    store = Store(work / "store.db")
    store.add_domain(item.domain, item.domain, kind="code")
    from locarness.hints import load_task_hints
    from locarness.workspace import snapshot_workspace
    snap = snapshot_workspace(ws)
    req_text = f"{item.request}\n\n## Prior Attempt Dead Ends (do not repeat)\n{dead_ends}" if dead_ends else item.request
    if ext_hints := load_task_hints(ws, opts.hints):
        req_text = req_text.rstrip() + "\n\n## External Hints\n" + "\n".join(f"- {h}" for h in ext_hints)
    t0 = time.monotonic()
    refused = ""
    try:
        rc = run_config(project, item, role_opening(opts.role), opts)
        brief = ""
        if opts.pre_walk or opts.pre_walk_thinking:
            from locarness.prewalk import run_prewalk
            brief = run_prewalk(model, ws, req_text, list(rc.write_roots), show_roots=list(rc.show_roots or []), thinking=opts.pre_walk_thinking)
            if brief:
                req_text = req_text.rstrip() + "\n\n## Codebase Pre-Walk\n" + brief
        sdef = {"title": item.title, "goal": req_text, "write_roots": list(rc.write_roots), "required_symbols": [], "accept_cmd": TEST_CMD}
        if opts.split_first:
            from locarness.autosplit import propose_sub_slices
            from locarness.cli_headless import _run_sub_slices
            subs = propose_sub_slices(model, sdef, "incremental split before Attempt 1", max_parts=4, ws=ws, prewalk_brief=brief)
            outcome = _run_sub_slices(store, model, ws, rc, subs, depth=0, max_depth=1, ref_roots=list(rc.ref_roots), budget=budget, hooks=list(opts.hooks), primary=item.domain, source_goal=item.request) if subs else None
        else:
            outcome = None
        if outcome is None:
            pid = store.add_item(item.title, req_text, primary=item.domain, accept=TEST_CMD, budget=budget, author="user", hooks=opts.hooks)
            store.set_status(pid, "approved")
            outcome = run_item(store, model, pid, ws, rc)
            if outcome.end_reason != "accepted" and opts.auto_split:
                from locarness.cli_headless import _recover_autosplit
                outcome = _recover_autosplit(store, model, ws, rc, sdef, outcome, depth=0, max_depth=1, ref_roots=list(rc.ref_roots), budget=budget, hooks=list(opts.hooks), primary=item.domain, snap=snap, prewalk_brief=brief)
    except RunRefused as e:
        outcome = None
        refused = str(e)
    seconds = round(time.monotonic() - t0, 1)
    rows = store.run_steps(outcome.run_id) if outcome else []
    export_steps(rows, out / f"{item.id}.jsonl", test_first="test_first" in opts.hooks)
    return outcome, rows, ws, work, seconds, refused


def _install_proofs(project: Project, item: Item, ws: Path) -> int:
    """PROVE-1 (D-064): the item's proof file goes into the workspace, where the `prove` hook reads it; returns
    its number of goals (BUDGET-1 scales the budget with it). No proof file fails loud: a `prove` run without
    proofs would silently be a plain run."""
    path = proof_file(project, item)
    if path is None:
        raise ValueError(f"{item.id}: no proof file under bench/{project.root.name}/proofs/")
    install(path, ws)
    return len(goals(path))


def _entry(item: Item, model: ChatModel, outcome, rows, seconds: float, score: dict) -> dict:
    report = outcome.report if outcome else {}
    hooks = report.get("hooks", {})
    return {
        "item": item.id, "model": model.label, "loop": "product",
        "end_reason": outcome.end_reason if outcome else "refused",
        "steps": len(rows), "invalid_steps": sum(1 for r in rows if not r["valid"]), "seconds": seconds,
        "hidden_passed": score["hidden_passed"], "hidden_total": score["hidden_total"], "regressions": score["regressions"],
        **({"hidden_note": score["hidden_note"]} if "hidden_note" in score else {}),  # D-214: the public tree has no hidden tests
        "step_seconds": [round(r["seconds"], 2) for r in rows],
        "guards": report.get("guards", {}), "hooks": hooks,
        "t1_ready_step": hooks.get("test_first", {}).get("ready_step"),  # what test1_report reads
    }


def export_steps(rows, path: Path, test_first: bool = False) -> None:
    """The store's steps as one JSON line each, in the spike's step-log shape (READ-1 reads it).
    For TEST-1 runs each step carries its phase after the step, as the spike logged it: "tests" until
    a tests_ready step was accepted, "implement" from that step on."""
    phase = "tests" if test_first else None
    with path.open("w") as f:
        for n, r in enumerate(rows, 1):
            call = _call(r) if r["valid"] else {}
            if phase and r["action"] == "tests_ready" and r["result"].startswith("TEST-1: accepted"):
                phase = "implement"
            record = {"n": n, "action": r["action"], "args": call.get("args", {}), "result": r["result"], "valid": bool(r["valid"]),
                      "seconds": r["seconds"], "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
                      "reasoning_chars": len(r["reasoning"] or "")}
            f.write(json.dumps(record | ({"phase": phase} if phase else {})) + "\n")


def _call(row) -> dict:
    """The call of a stored step (D-201: either reply form)."""
    return (stored_step(row) or {}).get("call", {})


def write_summary(out: Path, config: dict, entries: dict[str, dict]) -> None:
    """Merge into runs/p0/<label>/summary.json (items of earlier invocations are kept)."""
    path = out / "summary.json"
    summary = json.loads(path.read_text()) if path.exists() else {}
    summary["config"] = config
    summary.setdefault("items", {}).update(entries)
    path.write_text(json.dumps(summary, indent=2, default=_jsonable))


def _jsonable(value: object) -> object:
    """A value `json` cannot write: a unit set by `--cfg` (`Sampling`, D-200) is written as its fields."""
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)  # SUMMARY-unit: the config's units reach summary.json (the D-200 block A crash)
    raise TypeError(f"{type(value).__name__} is not JSON serializable")


__all__ = ["BenchOptions", "engine_facts", "export_steps", "parse_overrides", "run_bench_item", "run_config", "select_items", "server_problem", "write_summary"]
