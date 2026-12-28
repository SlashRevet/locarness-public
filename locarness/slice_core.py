"""Core helpers for the slim Slice MCP bridge: repo inspection, handover, slice pre-checks, and optional single-GPU auto-swap."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import tomllib
from dataclasses import replace
from pathlib import Path
from typing import Callable

from . import gitops, lmstudio
from .ast_index import init_ast_anchors
from .escalation import write_escalation_bundle
from .repair import post_slice_phase2
from .scope_heal import normalize_write_roots
from .slice_decisions import governing_decisions_for_files
from .slice_state import (
    check_goal_write_roots,
    diagnose_failure,
    extract_identifier,
    load_handover,
    load_plans,
    record_completed_slice,
    render_handover_md,
    save_handover_data,
    save_plans,
    wait_model_ready,
    wait_unloaded,
)
from .config import Config, init_workspace, load_config
from .contracts import caller_files, public_signatures
from .run import run_item
from .sandbox import CmdResult, clip, run_in_sandbox
from .slice_guards import SliceWorktree, _notify_done, compute_adaptive_timeout
from .slicer import import_graph, kept_contracts
from .store import Store
from .workspace import files_under, read_text

GLOBAL_CONFIG = Path.home() / ".config" / "locarness" / "slice.toml"
TEXT_EXTS = {".py", ".c", ".h", ".rs", ".js", ".ts", ".md", ".toml", ".json", ".txt", ".asm", ".s", ".sh", ".mk"}
_RUST_SYM = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(fn|struct|enum|trait)\s+([A-Za-z_]\w*)")
_C_SYM = re.compile(r"^(?:static\s+|inline\s+|extern\s+)*(?:const\s+)?(?:struct\s+|enum\s+)?[A-Za-z_][\w\s\*]+?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*\{")


def _coder_entry(c: dict) -> dict:
    entry = {
        "model_key": str(c["model_key"]), "model_id": str(c["model_id"]),
        "profile": str(c["profile"]), "escalation": str(c.get("escalation", "same")),
        "load_args": [str(x) for x in (c.get("load_args") or [])],
    }
    if c.get("context_tokens"):
        entry["context_tokens"] = int(c["context_tokens"])
    return entry


def _merge_toml_section(raw: dict, planner_load: list[str], default_coder: str, coders: dict[str, dict]) -> tuple[list[str], str]:
    if isinstance(raw.get("planner"), dict) and raw["planner"].get("load_args"):
        planner_load[:] = [str(x) for x in raw["planner"]["load_args"]]
    if isinstance(raw.get("coders"), dict):
        for name, c in raw["coders"].items():
            if isinstance(c, dict) and all(k in c for k in ("model_key", "model_id", "profile")):
                coders[str(name)] = _coder_entry(c)
    if isinstance(raw.get("coder"), dict):
        c = raw["coder"]
        name = str(c.get("name") or default_coder or "default")
        default_coder = name
        if all(k in c for k in ("model_key", "model_id", "profile")):
            coders[name] = _coder_entry(c)
    return planner_load, default_coder


def read_slice_config(ws: Path, *, global_cfg: Path | None = None) -> tuple[list[str], str, dict[str, dict]]:
    """Read optional [planner], [coder], and [coders.<name>] from global `~/.config/locarness/slice.toml` then `.locarness/config.toml`."""
    planner_load: list[str] = []
    default_coder = ""
    coders: dict[str, dict] = {}
    gfile = global_cfg or GLOBAL_CONFIG
    for cfg_file in (gfile, ws / ".locarness" / "config.toml"):
        if not cfg_file.is_file():
            continue
        try:
            raw = tomllib.loads(cfg_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        planner_load, default_coder = _merge_toml_section(raw, planner_load, default_coder, coders)
    return planner_load, default_coder, coders


def resolve_ws(workspace: str, default_ws: Path | None) -> Path:
    """Resolve `workspace` (or fallback), initialize `.locarness/`, and ensure the SQLite schema exists."""
    target = Path(workspace).expanduser().resolve() if workspace.strip() else default_ws
    if target is None or not target.is_dir():
        raise ValueError(f"workspace directory does not exist: {target!r}")
    init_workspace(target)
    Store(load_config(target).db_path).close()
    return target


def _format_sig(sig) -> str:
    if sig.kind == "class":
        return f"class {sig.name}"
    if sig.kind == "field":
        return f"{sig.name}"
    params = ", ".join(f"{p.name}=..." if p.has_default else p.name for p in sig.params)
    ret = f" -> {sig.returns}" if sig.returns else ""
    arity = f" [returns {sig.arity} values]" if sig.arity else ""
    return f"{sig.name}({params}){ret}{arity}"


def extract_non_python_symbols(src: str, suffix: str) -> list[str]:
    """Lightweight top-level symbol summary for Rust (`.rs`) and C (`.c`/`.h`) files."""
    out: list[str] = []
    if suffix == ".rs":
        for line in src.splitlines():
            if m := _RUST_SYM.match(line):
                out.append(f"{m.group(1)} {m.group(2)}")
    elif suffix in (".c", ".h"):
        for line in src.splitlines():
            if not line.startswith((" ", "\t")) and (m := _C_SYM.match(line)):
                out.append(f"{m.group(1)}()")
    return out[:14]


def inspect_repo(ws: Path, roots: list[str], spec_file: str) -> dict:
    """Summarize files, Python/Rust/C symbols, shared contracts, import graph, tests, and SPEC without dumping raw files."""
    files, shared = [], []
    for p in sorted(files_under(ws, roots)):
        rel = p.relative_to(ws).as_posix()
        size = p.stat().st_size
        if p.suffix.lower() not in TEXT_EXTS or size > 500_000:
            files.append({"path": rel, "bytes": size, "binary": True})
            continue
        src = read_text(p) or ""
        if p.suffix == ".py":
            sigs = public_signatures(src)
            top = [_format_sig(s) for s in sigs.values() if s.kind in ("class", "function", "field")][:14]
            _collect_shared(ws, rel, sigs, shared)
        else:
            top = extract_non_python_symbols(src, p.suffix.lower())
        files.append({"path": rel, "lines": len(src.splitlines()), "symbols": top})
    graph = {k: sorted(v) for k, v in import_graph(ws, roots).items() if v}
    tests = sorted(p.relative_to(ws).as_posix() for p in (ws / "tests").glob("test_*.py")) if (ws / "tests").is_dir() else []
    spec = (read_text(ws / spec_file) or "")[:1500] if spec_file else ""
    ast_info = init_ast_anchors(ws, roots=roots)
    return {
        "workspace": str(ws), "is_git_repo": gitops.is_repo(ws), "write_roots": roots,
        "files": files[:60], "imports": graph, "shared_contracts": shared,
        "ast_anchors_indexed": ast_info["symbols_indexed"], "oversized_files": ast_info["oversized_files"],
        "tests": tests, "default_accept_cmd": "python3 -m unittest discover -s tests -t ." if tests else "", "spec": spec,
    }


def _collect_shared(ws: Path, rel: str, sigs: dict, shared: list[str]) -> None:
    for name, sig in sigs.items():
        if sig.kind != "function":
            continue
        callers = [(f, n) for f, n in caller_files(ws, name, exclude={rel}) if not f.startswith("tests/")]
        if len(callers) >= 2:
            arity = f" (returns {sig.arity} values)" if sig.arity else ""
            shared.append(f"{name} in {rel}{arity} — called by: " + ", ".join(f"{f} ({n})" for f, n in callers[:5]))


def order_by_imports(slices: list[dict], graph: dict[str, set[str]]) -> tuple[list[dict], bool]:
    """Order slices bottom-up by the import graph; flag True if a cycle forces tie-breaking by input order."""
    files = [set(s["write_roots"]) for s in slices]
    before = [
        {j for j in range(len(slices)) if j != i and any(graph.get(f, set()) & files[j] for f in files[i])}
        for i in range(len(slices))
    ]
    order: list[int] = []
    cyclic = False
    while len(order) < len(slices):
        ready = [i for i in range(len(slices)) if i not in order and before[i] <= set(order)]
        if not ready:
            cyclic, ready = True, [i for i in range(len(slices)) if i not in order]
        order.append(ready[0])
    return [slices[i] for i in order], cyclic


def validate_slice_entries(slices: list[dict], protected: list[str]) -> tuple[list[dict], str | None]:
    """Check required slice fields and refuse protected write_roots."""
    if not slices:
        return [], "slices must be a non-empty list"
    cleaned = []
    for idx, s in enumerate(slices):
        title = str(s.get("title", "")).strip()
        goal = str(s.get("goal", "")).strip()
        roots = [str(r).strip() for r in (s.get("write_roots") or []) if str(r).strip()]
        accept = str(s.get("accept_cmd", "")).strip()
        if not (title and goal and roots and accept):
            return [], f"slice {idx + 1} needs title, goal, write_roots, and accept_cmd"
        for r in roots:
            if any(r == p or r.startswith(p.rstrip("/") + "/") for p in protected):
                return [], f"write_root {r!r} is protected"
        if mismatch := check_goal_write_roots(goal, roots, protected):
            return [], f"slice {idx + 1} ({title}): {mismatch}"
        cleaned.append({"title": title, "goal": goal, "write_roots": roots, "accept_cmd": accept})
    return cleaned, None


def precheck_slices(
    ws: Path,
    ordered: list[dict],
    cfg: Config,
    *,
    runner: Callable[..., CmdResult] = run_in_sandbox,
) -> list[str]:
    """Run every slice's accept_cmd on the start state; return problems (already passing or Python syntax/quoting error)."""
    rc = cfg.run_config()
    problems = []
    for i, s in enumerate(ordered, 1):
        res = runner(s["accept_cmd"], ws, timeout=30, **rc.sandbox)
        zero_tests = bool(re.search(r"(?i)(running 0 tests|ran 0 tests|collected 0 items|no tests ran)", res.output))
        if res.exit_code == 0 and zero_tests:
            problems.append(f"slice {i} ({s['title']}): accept_cmd ran 0 tests and exited 0 (filter matched nothing); require at least 1 real test")
        elif res.exit_code == 0:
            problems.append(f"slice {i} ({s['title']}): accept_cmd already passes on the current start state; it must fail before the slice runs")
        elif res.exit_code == 5 and zero_tests:
            problems.append(f"slice {i} ({s['title']}): accept_cmd ran 0 tests (exit 5); point it at a real failing test")
        elif re.search(r"(?m)^(SyntaxError|IndentationError):", res.output) or "unexpected EOF" in res.output:
            problems.append(f"slice {i} ({s['title']}): accept_cmd has a syntax/quoting error: {res.output.strip()[-200:]}")
        else:
            s["test_timeout"] = compute_adaptive_timeout(res.seconds)
    return problems


def enrich_slices(ws: Path, cfg: Config, ordered: list[dict]) -> list[dict]:
    """Attach 1-based slice numbers and kept_contracts for each slice."""
    all_files = frozenset(f for s in ordered for f in s["write_roots"])
    return [
        {**s, "slice": i, "kept_contracts": [k.line for k in kept_contracts(ws, cfg.write_roots, frozenset(s["write_roots"]), all_files)]}
        for i, s in enumerate(ordered, 1)
    ]


def select_slices(slices: list[dict], slice_num: int | None) -> tuple[list[dict], str | None]:
    """Return all slices when slice_num is None, or the single 1-based slice matching slice_num."""
    if slice_num is None:
        return slices, None
    picked = [s for s in slices if s.get("slice") == slice_num]
    if not picked:
        return [], f"unknown slice_num {slice_num}; available: {[s.get('slice') for s in slices]}"
    return picked, None


def _swap_to(load_args: list[str], base_url: str = "http://127.0.0.1:1234/v1") -> str | None:
    lmstudio.run_lms(["unload", "--all"], timeout=60)
    wait_unloaded(lambda: lmstudio.read_ps(lmstudio.run_lms(["ps", "--json"], timeout=15).stdout))
    r = lmstudio.run_lms(load_args, timeout=180)
    if r.returncode != 0:
        return f"lms {' '.join(load_args)} failed (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}"
    ident = extract_identifier(load_args)
    if ident and not wait_model_ready(base_url, ident):
        return f"loaded {ident!r} but it did not appear on {base_url.rstrip('/')}/models within 30s"
    return None


def coder_budget(ws: Path, *, global_cfg: Path | None = None) -> tuple[int, str]:
    """Active coder context window (tokens) and a conservative slice-size hint for the planner."""
    _, default_coder, coders = read_slice_config(ws, global_cfg=global_cfg)
    base_cfg = load_config(ws)
    cfg, _, _, ctx_override, _ = _resolve_coder_cfg(base_cfg, "", default_coder, coders)
    tokens = ctx_override or cfg.run_config().context_tokens
    if tokens >= 32768:
        return tokens, "2-3 files per slice (~800 lines); still isolate shared-contract files"
    return tokens, "1-2 small files per slice (~400 lines); isolate shared-contract files"


def _resolve_coder_cfg(base_cfg: Config, coder: str, default_coder: str, coders: dict[str, dict]) -> tuple[Config, str, list[str], int | None, str | None]:
    """Pick the coder config: explicit `coder`, configured default `[coder]`, or the project's own `[model]`."""
    chosen = coder or default_coder
    if not chosen:
        return base_cfg, base_cfg.model_id, [], None, None
    if chosen not in coders:
        return base_cfg, chosen, [], None, f"unknown coder {chosen!r}; configured: {sorted(coders) or 'none (using [model])'}"
    cinfo = coders[chosen]
    cfg = replace(base_cfg, model_key=cinfo["model_key"], model_id=cinfo["model_id"], profile=cinfo["profile"], escalation=cinfo["escalation"])
    return cfg, chosen, list(cinfo.get("load_args") or []), cinfo.get("context_tokens"), None


def _run_slice_loop(
    ws: Path, cfg: Config, base_cfg: Config, slices: list[dict], chosen: str, emit: Callable, ctx_override: int | None = None,
) -> tuple[list[dict], bool]:
    model = cfg.model()
    store = Store(cfg.db_path)
    results, all_accepted = [], True
    total = float(len(slices) + 2)
    try:
        if not any(d["tag"] == "slice" for d in store.domains()):
            store.add_domain("slice", "Sliced tasks", kind="code")
        for idx, s in enumerate(slices, 1):
            emit(float(idx), total, f"Slice {idx}/{len(slices)}: {s['title']}")
            goal_text = s["goal"]
            if s.get("kept_contracts"):
                goal_text += "\n\nKept contracts (outside your write_roots — do NOT change):\n" + "\n".join(s["kept_contracts"])
            if gov := governing_decisions_for_files(ws, list(s["write_roots"])):
                goal_text += "\n\nGoverning decisions for these files (obey unless superseded):\n" + "\n".join(f"- {g}" for g in gov)
            from .hints import load_task_hints
            if ext_hints := load_task_hints(ws):
                goal_text += "\n\n## External Hints\n" + "\n".join(f"- {h}" for h in ext_hints)
            item_id = store.add_item(s["title"], goal_text, primary="slice", accept=s["accept_cmd"], budget=cfg.budget, author="user", hooks=["minimap"])
            store.set_status(item_id, "approved", note=f"approved via slice-mcp ({chosen})")
            base_rc = cfg.run_config()
            s_roots = normalize_write_roots(ws, list(s["write_roots"]), s["accept_cmd"], base_rc.protected)
            s["write_roots"] = s_roots
            rc = replace(base_rc, write_roots=s_roots, show_roots=None, list_roots=list(base_cfg.write_roots))
            if s.get("test_timeout"):
                rc = replace(rc, sandbox={**rc.sandbox, "timeout": int(s["test_timeout"])})
            if ctx_override:
                rc = replace(rc, context_tokens=ctx_override)
            out = run_item(store, model, item_id, ws, rc, project=ws)
            repair_info = post_slice_phase2(ws, store, model, rc, s, out, chosen, run_fn=run_item, escalate_fn=write_escalation_bundle)
            if repair_info:
                out = repair_info["outcome"]
            entry = {
                "slice": s["slice"], "title": s["title"], "item_id": item_id, "write_roots": s["write_roots"],
                "end_reason": out.end_reason, "steps": out.steps, "files_changed": out.files_changed,
                "summary": str(out.report.get("summary") or out.last_test[:200]), "commit": out.commit_sha,
            }
            if repair_info:
                entry["failure_id"] = repair_info["failure_id"]
                if repair_info.get("promotion"):
                    entry["promotion"] = repair_info["promotion"]
                if repair_info.get("escalation"):
                    entry["escalation_bundle"] = repair_info["escalation"]["relative_path"]
            if out.end_reason == "accepted":
                results.append(entry)
                record_completed_slice(ws, {"title": s["title"], "write_roots": s["write_roots"], "commit": out.commit_sha, "coder": chosen, "steps": out.steps, "at": time.strftime("%Y-%m-%d %H:%M:%S")})
            else:
                entry["diagnosis"] = diagnose_failure(out.end_reason, out.last_test, out.report, store.run_steps(out.run_id))
                results.append(entry)
                all_accepted = False
                break
    finally:
        store.close()
    return results, all_accepted


def execute_plan(
    ws: Path,
    slices: list[dict],
    coder: str = "",
    *,
    slice_num: int | None = None,
    swap_models: bool = True,
    reload_planner: bool = True,
    notify: bool = True,
    use_worktree: bool = False,
    on_progress: Callable[[float, float, str], None] | None = None,
) -> dict:
    """Execute slices sequentially (or one via `slice_num`) with enforced write_roots and optional single-GPU model swap."""
    chosen_slices, err = select_slices(slices, slice_num)
    if err:
        return {"ok": False, "error": err}
    planner_load, default_coder, coders = read_slice_config(ws)
    base_cfg = load_config(ws)
    cfg, chosen, coder_load, ctx_override, cerr = _resolve_coder_cfg(base_cfg, coder, default_coder, coders)
    if cerr:
        return {"ok": False, "error": cerr}
    total = float(len(chosen_slices) + 2)
    emit = on_progress or (lambda _p, _t, _m: None)
    t0 = time.monotonic()

    did_swap = False
    if swap_models and coder_load and (planner_load or not cfg.model_backend().loaded()):
        emit(0.0, total, f"Swapping to coder {chosen}...")
        if serr := _swap_to(coder_load, base_cfg.base_url):
            return {"ok": False, "error": serr}
        did_swap = True

    start_head = gitops.head(ws) if gitops.is_repo(ws) else None
    results, all_accepted, merge_err = [], False, ""
    wt = SliceWorktree(ws, enabled=use_worktree)
    try:
        with wt as run_ws:
            results, all_accepted = _run_slice_loop(run_ws, cfg, base_cfg, chosen_slices, chosen, emit, ctx_override)
            if use_worktree and all_accepted and start_head and gitops.is_repo(run_ws):
                ok_merge, merge_err = wt.merge_commits(start_head, gitops.head(run_ws) or "")
                if not ok_merge:
                    all_accepted = False
    finally:
        reloaded = False
        if did_swap and reload_planner and planner_load:
            emit(total - 0.5, total, "Reloading planner model...")
            _swap_to(planner_load, base_cfg.base_url)
            reloaded = True
            emit(total, total, "Planner reloaded.")
        if notify:
            _notify_done(results, all_accepted, chosen, reloaded)

    diff = ""
    if start_head and gitops.is_repo(ws) and (end_head := gitops.head(ws)) != start_head:
        diff = clip(gitops._git(ws, "diff", f"{start_head}..{end_head}"), 16000)
    out = {"ok": all_accepted, "coder": chosen, "elapsed_s": round(time.monotonic() - t0, 1), "results": results, "diff": diff}
    if merge_err:
        out["merge_error"] = merge_err
    return out
