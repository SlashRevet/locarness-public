"""Headless one-shot CLI entrypoint (`lc headless`) for benchmark containers and CI.

Satisfies external harness-evaluation requirements:
- Custom OpenAI-compatible endpoint (`--base-url`, `--api-key` / `OPENAI_API_KEY`, `--model`)
- Headless execution from a prompt with zero approval prompts (`--prompt`)
- Runs tools directly inside the task's container when `--local-exec` is set (no nested Docker)
- Explicit model limits (`--context`, `--max-output`)
- Offline-safe: zero telemetry, zero update checks, zero external services beyond the endpoint.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .autosplit import DEFAULT_AUTOSPLIT_DEPTH, build_sub_accept_cmd, propose_sub_slices
from .config import init_workspace
from .llm import OpenAICompatModel
from .refbook import ref_toc
from .rewrite_split import build_deterministic_split, detect_large_rewrite, file_section_map
from .run import run_item
from .run_types import RunConfig
from .scope_heal import apply_scope_heal, estimate_preflight_split, normalize_write_roots
from .store import Store
from .triage import classify_failure
from .wave_escalation import write_wave_escalation
from .workspace import restore_workspace, snapshot_workspace


def add_parsers(sub) -> None:
    p = sub.add_parser("headless", help="run a task headlessly from a prompt against any OpenAI-compatible endpoint")
    p.add_argument("--prompt", required=True, help="task prompt (or @path/to/prompt.txt)")
    p.add_argument("--workspace", default=".", help="workspace directory (default: current dir)")
    p.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:1234/v1"))
    p.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", "not-needed"))
    p.add_argument("--model", default=os.environ.get("OPENAI_MODEL", "locarness"))
    p.add_argument("--context", type=int, default=16384, help="model context window tokens")
    p.add_argument("--max-output", type=int, default=4096, help="max output tokens per step")
    p.add_argument("--accept", default="true", help="acceptance shell command (default: true)")
    p.add_argument("--budget", type=int, default=24, help="max step budget")
    p.add_argument("--write-roots", default=".", help="comma-separated writable roots (default: .)")
    p.add_argument("--protected", default="", help="comma-separated extra read-only protected paths")
    p.add_argument("--ref-roots", default="", help="optional comma-separated read-only reference manual roots (auto-discovers docs/refs if present)")
    p.add_argument("--no-ref-roots", action="store_true", help="disable automatic docs/refs discovery")
    p.add_argument("--local-exec", action="store_true", help="run commands directly in the container (no nested Docker)")
    p.add_argument("--keep-dirty", action="store_true", help="keep modified/untracked files on non-accepted exit (default: rollback)")
    p.add_argument("--no-find-symbol", action="store_true", help="disable AST-first find_symbol tool (default: enabled)")
    p.add_argument("--enable-find-symbol", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--no-minimap", action="store_true", help="disable minimap AST hook (default: enabled)")
    p.add_argument("--no-auto-split", action="store_true", help="disable automatic incremental splitting on blocked runs")
    p.add_argument("--split-first", action="store_true", help="start with incremental sub-slices before Attempt 1")
    p.add_argument("--pre-walk", action="store_true", help="run a 1-shot read-only 4-question codebase comprehension pass before Step 1")
    p.add_argument("--pre-walk-thinking", action="store_true", help="enable thinking mode ONLY for the 1-shot pre-walk pass (implies --pre-walk)")
    p.add_argument("--restarts", type=int, default=1, help="fresh-workspace restarts with Dead-Ends Ledger on non-accepted exit (default: 1; 0 = off)")
    p.add_argument("--no-repair", action="store_true", help="disable Phase 2 F-### AST-scoped repair & Self-Rescue on failure (default: enabled)")
    p.add_argument("--no-self-rescue", action="store_true", help="skip try_local_self_rescue after repair retry cap")
    p.add_argument("--edge-audit", action="store_true", help="opt-in synthetic edge-case audit after accepted runs (default: off)")
    p.add_argument("--micro-cot", action="store_true", help="opt-in selective bounded inline reasoning on high-leverage steps (default: off)")
    p.add_argument("--hints", default="", help="optional path to external task hints (.toml or .md; also auto-loads .locarness/hints.toml)")
    p.add_argument("--extensions", default="", help="comma-separated opt-in Item #11 extension specs (built-in add-ons, entry points, or .py plugin paths)")
    p.add_argument("--commands", default="", help="optional path to Item #27 commands.toml (auto-enables `cmd_templates` extension)")
    p.add_argument("--no-escalate", action="store_true", help="disable automatic wave_escalation.md report on non-accepted exit")
    p.add_argument("--auto-split-depth", type=int, default=DEFAULT_AUTOSPLIT_DEPTH, help="max recursive auto-split depth (default: 2)")
    p.add_argument("--thinking", action="store_true", help="enable reasoning/thinking mode")
    p.add_argument("--auto-think", action="store_true", help="Item #26: start No-Think and flip Think-ON on the fly when edit-thrash is detected")
    p.add_argument("--json", action="store_true", dest="as_json", help="print machine-readable JSON result")


def _load_prompt(raw: str) -> str:
    if raw.startswith("@") and Path(raw[1:]).is_file():
        return Path(raw[1:]).read_text(encoding="utf-8")
    return raw


def _run_sub_slices(store, model, ws: Path, rc: RunConfig, subs: list[dict], *, depth: int, max_depth: int, ref_roots: list[str], budget: int, hooks: list[str], primary: str = "headless", source_goal: str = ""):
    """Execute a proposed list of incremental sub-slices, recursing via `_recover_autosplit` on failure."""
    last = None
    for idx, sub in enumerate(subs, 1):
        is_final = idx == len(subs)
        sub_hooks = hooks if is_final else [h for h in hooks if h != "prove"]
        base_accept = sub["accept_cmd"]
        if not is_final and any(tok in base_accept for tok in ("unittest", "pytest")):
            targets = " ".join(sub["write_roots"]) or "."
            base_accept = f"python3 -m compileall -q {targets}"
        has_test_suite = any(tok in base_accept for tok in ("unittest", "pytest", "cargo test", "go test"))
        sub_syms = [] if (is_final and has_test_suite) else sub["required_symbols"]
        sub_accept = build_sub_accept_cmd(ws, base_accept, sub["write_roots"], sub_syms, protected=list(rc.protected), source_goal=source_goal)
        sub_budget = budget if is_final else max(12, budget // 2)
        sid = store.add_item(f"{sub['title']} ({idx}/{len(subs)})", sub["goal"], primary=primary, accept=sub_accept, budget=sub_budget, author="user", hooks=sub_hooks)
        store.set_status(sid, "approved", note="autosplit sub-slice")
        sub_rc = RunConfig(**{**rc.__dict__, "accept_must_fail": False})
        pre_sub = snapshot_workspace(ws)
        last = run_item(store, model, sid, ws, sub_rc, project=ws)
        if last.end_reason != "accepted":
            last = _recover_autosplit(store, model, ws, rc, sub, last, depth=depth + 1, max_depth=max_depth, ref_roots=ref_roots, budget=budget, hooks=hooks, primary=primary)
        if last.end_reason != "accepted":
            if last.end_reason == "blocked":
                restore_workspace(ws, pre_sub)
            return last
    return last


def _recover_autosplit(store, model, ws: Path, rc: RunConfig, sdef: dict, out, *, depth: int, max_depth: int, ref_roots: list[str], budget: int, hooks: list[str], primary: str = "headless", snap=None, prewalk_brief: str = ""):
    """Route blocked headless tasks via Triage Trinity: heal scope -> stop on missing ref -> autosplit."""
    rows = [dict(r) for r in store.run_steps(out.run_id)] if getattr(out, "run_id", None) else []
    tri = classify_failure(
        ws, out.end_reason, rows,
        write_roots=list(rc.write_roots), accept_cmd=str(sdef.get("accept_cmd") or ""),
        protected=list(rc.protected) + ref_roots, depth=depth, max_depth=max_depth,
    )
    if tri.action == "heal_scope":
        new_rc, added = apply_scope_heal(ws, rc, sdef, rows)
        if not added:
            return out
        sid = store.add_item(f"{sdef['title']} (scope-healed)", sdef["goal"], primary=primary, accept=sdef["accept_cmd"], budget=budget, author="user", hooks=hooks)
        store.set_status(sid, "approved", note="scope-healed retry")
        out = run_item(store, model, sid, ws, new_rc, project=ws)
        if out.end_reason == "accepted":
            return out
        rc = new_rc
        rows = [dict(r) for r in store.run_steps(out.run_id)] if getattr(out, "run_id", None) else []
        tri = classify_failure(
            ws, out.end_reason, rows,
            write_roots=list(rc.write_roots), accept_cmd=str(sdef.get("accept_cmd") or ""),
            protected=list(rc.protected) + ref_roots, depth=depth, max_depth=max_depth,
        )
    if tri.action != "autosplit":
        return out
    multi_pkg = any((ws / r).is_dir() and len(list((ws / r).glob("*.py"))) > 1 for r in rc.write_roots)
    if tri.kind == "large_rewrite" and (rw := detect_large_rewrite(rows)) is not None and not (rw.kind in ("write_thrash", "large_rewrite_refused") and multi_pkg):
        fmaps = {p: file_section_map(p, (ws / p).read_text(encoding="utf-8", errors="replace")) for p in rw.paths if (ws / p).is_file()}
        subs = build_deterministic_split(str(sdef.get("goal") or ""), rw, write_roots=list(sdef.get("write_roots") or rc.write_roots), accept_cmd=str(sdef.get("accept_cmd") or "true"), file_maps=fmaps)
    else:
        subs = propose_sub_slices(model, sdef, out.last_test or out.end_reason, max_parts=4, ref_toc_text=ref_toc(ws, ref_roots), ws=ws, prewalk_brief=prewalk_brief)
    if not subs:
        return out
    from .ratchet import score_workspace, settle_if_worse
    accept_cmd = str(sdef.get("accept_cmd") or "")
    pre_snap = snapshot_workspace(ws)
    pre_scored = score_workspace(ws, accept_cmd, hooks=hooks, sandbox=rc.sandbox)
    if snap is not None and not all(s.get("preserve_workspace") for s in subs):
        restore_workspace(ws, snap)
    sub_out = _run_sub_slices(store, model, ws, rc, subs, depth=depth, max_depth=max_depth, ref_roots=ref_roots, budget=budget, hooks=hooks, primary=primary, source_goal=str(sdef.get("goal") or ""))
    if sub_out.end_reason != "accepted" and pre_scored is not None:
        if settle_if_worse(ws, pre_snap, pre_scored[0], accept_cmd, hooks=hooks, sandbox=rc.sandbox):
            return out
    return sub_out


def _build_headless_config(args: argparse.Namespace, ws: Path) -> tuple[list[str], list[str], RunConfig]:
    roots = [r.strip() for r in args.write_roots.split(",") if r.strip()] or ["."]
    ref_roots = [r.strip() for r in args.ref_roots.split(",") if r.strip()] if args.ref_roots else []
    if not ref_roots and not getattr(args, "no_ref_roots", False) and (ws / "docs" / "refs").is_dir():
        ref_roots = ["docs/refs"]
    extra_prot = [r.strip() for r in getattr(args, "protected", "").split(",") if r.strip()]
    protected = list(dict.fromkeys([".git", ".locarness", "tests_proof"] + extra_prot + ref_roots))
    roots = normalize_write_roots(ws, roots, args.accept, protected) or ["."]
    from .workspace import files_under
    large_repo = len(files_under(ws, roots)) > 15
    exts = [e.strip() for e in getattr(args, "extensions", "").split(",") if e.strip()]
    cmds = str(getattr(args, "commands", "") or "").strip()
    rc = RunConfig(
        write_roots=roots, protected=protected,
        show_roots=[] if large_repo else roots, list_roots=[] if large_repo else ["."],
        context_tokens=args.context, max_output_tokens=args.max_output,
        accept_must_fail=(args.accept.strip() != "true"), git=False,
        sandbox_local_exec=args.local_exec, enable_find_symbol=not getattr(args, "no_find_symbol", False),
        enable_grep=large_repo, ref_roots=ref_roots, extensions=exts, commands_file=cmds,
        micro_cot=getattr(args, "micro_cot", False), auto_think=getattr(args, "auto_think", False), forbid_large_rewrite_lines=180, edits_before_test=2, noop_runs_checks=True, circles_to_escalate=3,
    )
    return roots, ref_roots, rc


def _run_headless_repair(store, model, ws: Path, rc: RunConfig, args: argparse.Namespace, sdef: dict, out):
    """Phase 2 F-### AST-scoped repair + Self-Rescue on failure; opt-in edge_audit on accepted runs."""
    from types import SimpleNamespace
    from .ast_index import init_ast_anchors
    from .edge_audit import cleanup_edge_audit, run_edge_audit
    from .escalation import write_escalation_bundle
    from .repair import run_slice_repair

    if not any(d["tag"] == "slice" for d in store.domains()):
        store.add_domain("slice", "Scoped repair", kind="code")
    init_ast_anchors(ws, roots=list(rc.write_roots))
    verify_cmd, failed_out = sdef["accept_cmd"], out
    if out.end_reason == "accepted":
        if not getattr(args, "edge_audit", False) or sdef["accept_cmd"].strip() == "true":
            return out
        edge = run_edge_audit(ws, model, sdef["goal"], list(getattr(out, "files_changed", None) or rc.write_roots), sdef["accept_cmd"])
        if edge["status"] != "failed":
            return out
        verify_cmd = edge["verify_cmd"]
        failed_out = SimpleNamespace(end_reason="edge_audit_failed", last_test=edge["output"], report={}, files_changed=getattr(out, "files_changed", []))
    elif getattr(args, "no_repair", False):
        return out
    elif not getattr(out, "files_changed", None) and list(rc.write_roots) == ["."]:
        return out
    edge_snap = snapshot_workspace(ws)
    from .ratchet import score_workspace, settle_if_worse
    pre_scored = None if out.end_reason == "accepted" else score_workspace(ws, verify_cmd, hooks=list(getattr(args, "hooks", []) or []), sandbox=rc.sandbox)
    rep_sdef = {
        "title": sdef["title"],
        "goal": sdef.get("goal", ""),
        "write_roots": list(rc.write_roots),
        "accept_cmd": verify_cmd,
        "budget": getattr(args, "budget", 12),
        "hooks": list(getattr(args, "hooks", []) or []),
    }
    try:
        rep = run_slice_repair(ws, store, model, rc, rep_sdef, failed_out, args.model, run_fn=run_item, escalate_fn=write_escalation_bundle, self_rescue=not getattr(args, "no_self_rescue", False))
    finally:
        cleanup_edge_audit(ws)
    if not rep["repaired"]:
        if out.end_reason == "accepted" or pre_scored is None:
            restore_workspace(ws, edge_snap)
        else:
            settle_if_worse(ws, edge_snap, pre_scored[0], verify_cmd, hooks=rep_sdef["hooks"], sandbox=rc.sandbox)
    return rep["outcome"] if rep["repaired"] else out


def _execute_attempt(store, model, ws: Path, rc: RunConfig, args: argparse.Namespace, prompt_text: str, roots: list[str], ref_roots: list[str], hooks: list[str], snap=None):
    """Run one headless attempt: optional pre-walk + split-first/preflight split, else Attempt 1 + clean autosplit + Phase 2 repair."""
    brief = ""
    if getattr(args, "pre_walk", False) or getattr(args, "pre_walk_thinking", False):
        from .prewalk import run_prewalk
        brief = run_prewalk(model, ws, prompt_text, roots, show_roots=list(rc.show_roots or []), thinking=bool(getattr(args, "pre_walk_thinking", False)))
    eff_prompt = f"{prompt_text.rstrip()}\n\n## Codebase Pre-Walk\n{brief}" if brief else prompt_text
    sdef = {"title": "Headless task", "goal": eff_prompt, "write_roots": roots, "required_symbols": [], "accept_cmd": args.accept}
    max_depth = getattr(args, "auto_split_depth", DEFAULT_AUTOSPLIT_DEPTH)
    split_upfront = getattr(args, "split_first", False) or (not getattr(args, "no_auto_split", False) and estimate_preflight_split(ws, prompt_text, roots, args.context)[0])
    if split_upfront:
        subs = propose_sub_slices(model, sdef, "incremental split before Attempt 1", max_parts=4, ref_toc_text=ref_toc(ws, ref_roots), ws=ws, prewalk_brief=brief)
        if subs:
            out = _run_sub_slices(store, model, ws, rc, subs, depth=0, max_depth=max_depth, ref_roots=ref_roots, budget=args.budget, hooks=hooks, source_goal=prompt_text)
            return _run_headless_repair(store, model, ws, rc, args, sdef, out)
    iid = store.add_item("Headless task", eff_prompt, primary="headless", accept=args.accept, budget=args.budget, author="user", hooks=hooks)
    store.set_status(iid, "approved", note="headless auto-approved")
    out = run_item(store, model, iid, ws, rc, project=ws)
    if out.end_reason != "accepted" and not getattr(args, "no_auto_split", False):
        out = _recover_autosplit(store, model, ws, rc, sdef, out, depth=0, max_depth=max_depth, ref_roots=ref_roots, budget=args.budget, hooks=hooks, snap=snap, prewalk_brief=brief)
    return _run_headless_repair(store, model, ws, rc, args, sdef, out)


def _execute_headless(store, model, ws: Path, rc: RunConfig, args: argparse.Namespace, prompt_text: str, roots: list[str], ref_roots: list[str], hooks: list[str], snap=None):
    """Run headless attempts with Dead-Ends Ledger + Cross-Restart Best-Checkpoint Ratchet."""
    from .ratchet import BestCheckpoint, ratchet_observe
    from .triage import dead_ends_notice
    restarts = max(0, int(getattr(args, "restarts", 1)))
    dead_ends, out, best_out = "", None, None
    best = BestCheckpoint(ws)
    for k in range(restarts + 1):
        if k > 0 and snap is not None:
            restore_workspace(ws, snap)
        req = f"{prompt_text}\n\n## Prior Attempt Dead Ends (do not repeat)\n{dead_ends}" if dead_ends else prompt_text
        out = _execute_attempt(store, model, ws, rc, args, req, roots, ref_roots, hooks, snap=snap)
        if out.end_reason == "accepted":
            return out
        prev_best = best.best_score
        ratchet_observe(best, args.accept, hooks=hooks, sandbox=rc.sandbox, label=f"attempt-{k + 1}")
        if best.best_score != prev_best or best_out is None:
            best_out = out
        rows = [dict(r) for r in store.run_steps(out.run_id)] if getattr(out, "run_id", None) else []
        dead_ends = dead_ends_notice(rows, out.end_reason, getattr(out, "last_test", "")) or dead_ends
    if best.restore_if_regressed() and best_out is not None:
        return best_out
    return out


def cmd_headless(args: argparse.Namespace, model_override=None) -> int:
    """Execute one task headlessly without approval prompts; returns 0 on accepted else 1."""
    ws = Path(args.workspace).resolve()
    init_workspace(ws)
    snap = snapshot_workspace(ws)
    rollback_on_fail = not getattr(args, "keep_dirty", False)
    store = Store(ws / ".locarness" / "project.db")
    try:
        if not any(d["tag"] == "headless" for d in store.domains()):
            store.add_domain("headless", "Headless run", kind="code")
        prompt_text = _load_prompt(args.prompt)
        roots, ref_roots, rc = _build_headless_config(args, ws)
        hooks = [] if getattr(args, "no_minimap", False) else ["minimap"]
        model = model_override or OpenAICompatModel(args.model, args.base_url, api_key=args.api_key or "not-needed", thinking=args.thinking)
        from .hints import load_task_hints
        if ext_hints := load_task_hints(ws, getattr(args, "hints", "")):
            prompt_text = prompt_text.rstrip() + "\n\n## External Hints\n" + "\n".join(f"- {h}" for h in ext_hints)
        out = _execute_headless(store, model, ws, rc, args, prompt_text, roots, ref_roots, hooks, snap=snap)
        esc_path = ""
        if out.end_reason != "accepted" and not getattr(args, "no_escalate", False):
            esc = write_wave_escalation(
                ws, accept_cmd=args.accept, write_roots=roots, protected=rc.protected,
                model_info={"model": args.model, "context": args.context, "thinking": args.thinking},
            )
            esc_path = esc["bundle_path"]
        reverted = restore_workspace(ws, snap) if (out.end_reason != "accepted" and rollback_on_fail) else []
        rep_dict = getattr(out, "report", None) or {}
        summary = rep_dict.get("model_said") or getattr(out, "done_summary", "") or getattr(out, "last_test", "") or out.end_reason
        payload = {"ok": out.end_reason == "accepted", "end_reason": out.end_reason, "steps": out.steps, "summary": summary, "reverted": reverted, "escalation_report": esc_path}
        print(json.dumps(payload) if args.as_json else f"{out.end_reason} (steps={out.steps}): {summary}")
        return 0 if out.end_reason == "accepted" else 1
    finally:
        store.close()
