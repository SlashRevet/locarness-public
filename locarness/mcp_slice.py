"""Slim 8-tool Locarness Slice MCP server (works with DeerFlow, Bionic, Claude Code, Codex, Cline, Cursor).

    locarness-slice-mcp [--workspace /path/to/default/repo] [--no-planner-reload] [--transport stdio|streamable-http]
"""
from __future__ import annotations

import argparse
import asyncio
import threading
from pathlib import Path

from mcp.server.mcpserver import Context, MCPServer

from .ast_index import init_ast_anchors
from .slice_core import (
    coder_budget,
    enrich_slices,
    execute_plan,
    inspect_repo,
    load_handover,
    load_plans,
    order_by_imports,
    precheck_slices,
    resolve_ws,
    save_handover_data,
    save_plans,
    validate_slice_entries,
)
from .slice_decisions import log_decision as _log_decision, query_decisions as _query_decisions
from .slice_guards import check_slice_token_budgets
from .slice_templates import TEMPLATE_KINDS, probe_python_baselines, render_edge_tests
from .config import init_workspace, load_config
from .slicer import import_graph
from .store import Store

HEARTBEAT_SECONDS = 10.0

INSTRUCTIONS = """Locarness Slice MCP: plan, confirm, and run sliced coding tasks on the local model.

Workflow:
1. Call `inspect_task(request, workspace)` first (always pass `workspace` as the absolute path of the project folder).
   If `handover` or `completed_slices` is returned, use it to pick up right where the previous chat left off without re-doing finished work.
2. Call `propose_slices(slices, workspace)` with 1-8 focused slices for the current wave. Each slice MUST have:
   - `title`: short name
   - `goal`: exact behavior for this slice
   - `write_roots`: list of project-relative file/folder paths this slice may edit
   - `accept_cmd`: shell command that FAILS on the current code and PASSES only after this slice is implemented:
     * Intermediate slices: 1-2 minimal assertions testing ONLY the new symbol/behavior added by THIS slice.
     * Final slice of the wave: MUST be the last real code-editing slice, using the wave's full test/build check. Do NOT add a no-op "verification-only" slice.
3. `propose_slices` checks every `accept_cmd` in the sandbox before saving. Show the user the ordered slice plan and wait for confirmation, then run slices one at a time via `run_slices(plan_id, slice_num=1, workspace=...)`, then `slice_num=2`, etc. (keeps each call under 60s so Bionic does not time out). Omit `slice_num` only to run all slices in one batch.
4. After a wave finishes (or before ending a long chat), call `save_handover(goal, done, next_steps, key_facts, workspace)` so a fresh chat can resume immediately.
5. For non-obvious architectural choices or invariants, call `log_decision(title, body, topic, touches, ...)` to record a deterministic `D-###` + `[topic.n]` anchor (optionally cite the short ID pointer `D-### [topic.n]` in a code comment — never rationale prose). Use `query_decisions(...)` to look up decisions bidirectionally by `decision_id`, `anchor`, `file`, `symbol`, `topic`, or `query`.
6. Use `build_edge_tests(cases, imports, probe_setup, probes, lang, workspace)` to observe real baseline values from the repo (avoiding wrong guesses like `None` vs `""`) and render deterministic edge-case tests (`self_op`, `empty_noop`, `round_trip`, `boundary`, `inverse_pair`, `isolation`, `determinism`) for your slice `accept_cmd`.
"""


def _resolve(workspace: str, active_ws: list[Path | None]) -> Path:
    ws = resolve_ws(workspace, active_ws[0])
    active_ws[0] = ws
    return ws


def _register_inspect_tools(server: MCPServer, active_ws: list[Path | None]) -> None:
    @server.tool()
    def init_repo(workspace: str = "", god_line_threshold: int = 300) -> dict:
        """Zero-LLM repository bootstrap: initialize `.locarness/` and index AST `file:`/`sym:` anchors + oversized god modules into `.locarness/ast_anchors.json`."""
        ws = _resolve(workspace, active_ws)
        return init_ast_anchors(ws, god_line_threshold=god_line_threshold)

    @server.tool()
    def inspect_task(request: str, workspace: str = "") -> dict:
        """Inspect a workspace (files, AST symbols, import graph, shared contracts, tests, SPEC, plus saved handover & completed slices for resuming). Pass `workspace` as an absolute folder path."""
        ws = _resolve(workspace, active_ws)
        cfg = load_config(ws)
        ho = load_handover(ws)
        st = Store(cfg.db_path)
        try:
            decs = [f"{r.id}: {r.title}" for r in st.records(kind="D", status="active")][:20]
        finally:
            st.close()
        ctx_tokens, size_hint = coder_budget(ws)
        out = {
            "request": request,
            "coder_context_tokens": ctx_tokens,
            "slice_size_hint": size_hint,
            **inspect_repo(ws, cfg.write_roots, cfg.spec_file),
        }
        if ho:
            out["handover"] = {k: ho[k] for k in ("goal", "done", "next_steps", "key_facts", "updated_at") if ho.get(k)}
            if ho.get("completed_slices"):
                out["completed_slices"] = ho["completed_slices"][-25:]
        if decs:
            out["active_decisions"] = decs
        return out

    @server.tool()
    def save_handover(
        goal: str,
        done: str,
        next_steps: str,
        key_facts: list[str] | None = None,
        workspace: str = "",
    ) -> dict:
        """Save persistent project context to `.locarness/handover.json` and `.locarness/HANDOVER.md` so a fresh chat can resume without re-explaining."""
        ws = _resolve(workspace, active_ws)
        data = load_handover(ws)
        data["goal"] = goal.strip()
        data["done"] = done.strip()
        data["next_steps"] = next_steps.strip()
        if key_facts is not None:
            data["key_facts"] = [str(f).strip() for f in key_facts if str(f).strip()]
        saved = save_handover_data(ws, data)
        return {
            "ok": True,
            "workspace": str(ws),
            "handover_md": str(ws / ".locarness" / "HANDOVER.md"),
            "updated_at": saved["updated_at"],
            "completed_slices_count": len(saved.get("completed_slices") or []),
        }


def _register_slice_tools(server: MCPServer, active_ws: list[Path | None], run_lock: threading.Lock, *, reload_planner: bool = True) -> None:
    @server.tool()
    def propose_slices(slices: list[dict], workspace: str = "") -> dict:
        """Validate, order, and store a slice plan for `workspace`. Each slice needs: title, goal, write_roots (list of file/folder paths), accept_cmd (must fail before the slice and pass after)."""
        ws = _resolve(workspace, active_ws)
        cfg = load_config(ws)
        cleaned, err = validate_slice_entries(slices, cfg.protected)
        if err:
            return {"ok": False, "error": err}
        ordered, cyclic = order_by_imports(cleaned, import_graph(ws, cfg.write_roots))
        if problems := precheck_slices(ws, ordered, cfg):
            return {"ok": False, "error": "accept_cmd pre-check failed", "problems": problems}
        enriched = enrich_slices(ws, cfg, ordered)
        ctx_tokens, _ = coder_budget(ws)
        if budget_problems := check_slice_token_budgets(ws, enriched, ctx_tokens):
            return {"ok": False, "error": "slice token budget exceeded", "problems": budget_problems}
        plans = load_plans(ws)
        plan_id = f"plan-{len(plans) + 1}"
        plans[plan_id] = enriched
        save_plans(ws, plans)
        return {"ok": True, "workspace": str(ws), "plan_id": plan_id, "cyclic_imports": cyclic, "slices": enriched}

    @server.tool()
    async def run_slices(plan_id: str, ctx: Context, slice_num: int | None = None, coder: str = "", worktree: bool = False, workspace: str = "") -> dict:
        """Execute a proposed slice plan for `workspace` (pass 1-based `slice_num` to run one slice under 60s, or omit for all; pass `worktree=True` for isolated git worktree execution). Swaps to `coder`, reloads planner, notifies desktop, and returns the diff."""
        ws = _resolve(workspace, active_ws)
        current = load_plans(ws)
        if plan_id not in current:
            return {"ok": False, "error": f"unknown plan_id {plan_id!r} in {ws}; call propose_slices first"}
        if not run_lock.acquire(blocking=False):
            return {"ok": False, "error": "another run_slices call is already executing"}

        state = {"progress": 0.0, "total": float((1 if slice_num else len(current[plan_id])) + 2), "msg": "Starting run_slices..."}
        done, holder = threading.Event(), {}

        def _on_progress(p: float, t: float, m: str) -> None:
            state["progress"], state["total"], state["msg"] = p, t, m

        def _worker() -> None:
            try:
                holder["result"] = execute_plan(ws, current[plan_id], coder=coder, slice_num=slice_num, swap_models=True, reload_planner=reload_planner, use_worktree=worktree, on_progress=_on_progress)
            except Exception as e:
                holder["result"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            finally:
                done.set()
                run_lock.release()

        threading.Thread(target=_worker, name=f"slice-{plan_id}", daemon=True).start()
        tick = 0
        while not done.is_set():
            tick += 1
            await ctx.report_progress(state["progress"], state["total"], f"{state['msg']} ({tick * int(HEARTBEAT_SECONDS)}s)")
            await asyncio.sleep(HEARTBEAT_SECONDS)
        await ctx.report_progress(state["total"], state["total"], "Completed.")
        return {"workspace": str(ws), "plan_id": plan_id, **holder["result"]}


def _register_decision_tools(server: MCPServer, active_ws: list[Path | None]) -> None:
    @server.tool()
    def log_decision(
        title: str,
        body: str,
        topic: str,
        touches: list[str] | None = None,
        anchor_note: str = "",
        supersedes: str = "",
        anchor: str = "",
        workspace: str = "",
    ) -> dict:
        """Record a deterministic decision `D-###` and `[topic.n]` anchor in `.locarness/project.db` (mirrored to `.locarness/DECISIONS.md` and `ANCHORS.md`)."""
        ws = _resolve(workspace, active_ws)
        init_workspace(ws)
        return {"workspace": str(ws), **_log_decision(ws, title, body, topic, touches=touches, anchor_note=anchor_note, supersedes=supersedes, anchor=anchor)}

    @server.tool()
    def query_decisions(
        decision_id: str = "",
        anchor: str = "",
        file: str = "",
        symbol: str = "",
        topic: str = "",
        query: str = "",
        include_superseded: bool = False,
        workspace: str = "",
    ) -> dict:
        """Bidirectional deterministic lookup across decisions, `[topic.n]` anchors, DB `file:`/`sym:` links, FTS5 search, and live `D-###`/`[topic.n]` code-comment pointers."""
        ws = _resolve(workspace, active_ws)
        init_workspace(ws)
        return {
            "workspace": str(ws),
            **_query_decisions(ws, decision_id=decision_id, anchor=anchor, file=file, symbol=symbol, topic=topic, query=query, include_superseded=include_superseded),
        }

    @server.tool()
    def build_edge_tests(
        cases: list[dict],
        imports: list[str] | None = None,
        probe_setup: str = "",
        probes: dict[str, str] | None = None,
        lang: str = "python",
        workspace: str = "",
    ) -> dict:
        """Observe real baseline values in the sandbox (`probes`) and render contract-grounded edge-case tests (`self_op`, `empty_noop`, `round_trip`, `boundary`, `inverse_pair`, `isolation`, `determinism`)."""
        ws = _resolve(workspace, active_ws)
        init_workspace(ws)
        cfg = load_config(ws)
        probed = probe_python_baselines(ws, probe_setup, probes or {}, cfg) if (lang.strip().lower() == "python" and probes) else {"ok": True, "values": {}}
        code, err = render_edge_tests(cases, lang=lang, imports=imports)
        if err:
            return {"ok": False, "workspace": str(ws), "error": err, "probed": probed, "template_kinds": list(TEMPLATE_KINDS)}
        return {"ok": True, "workspace": str(ws), "lang": lang, "probed": probed, "code": code}


def build_server(default_ws: Path | None = None, *, reload_planner: bool = True) -> MCPServer:
    """Build the slim 6-tool Slice MCP server."""
    active_ws: list[Path | None] = [default_ws]
    server = MCPServer(name="locarness-slice", instructions=INSTRUCTIONS)
    _register_inspect_tools(server, active_ws)
    _register_slice_tools(server, active_ws, threading.Lock(), reload_planner=reload_planner)
    _register_decision_tools(server, active_ws)
    return server


def main() -> None:
    ap = argparse.ArgumentParser(description="Slim 6-tool Locarness Slice MCP server (stdio or streamable-http)")
    ap.add_argument("--workspace", default="", help="optional default project repository")
    ap.add_argument("--no-planner-reload", action="store_true", help="skip reloading [planner] after run_slices (for cloud clients like Claude Code, Codex, Antigravity, Cline)")
    ap.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio", help="MCP transport (default: stdio)")
    ap.add_argument("--host", default="127.0.0.1", help="HTTP bind host when --transport streamable-http")
    ap.add_argument("--port", type=int, default=8765, help="HTTP bind port when --transport streamable-http")
    a = ap.parse_args()
    ws = Path(a.workspace).resolve() if a.workspace else None
    if ws and ws.is_dir():
        init_workspace(ws)
    srv = build_server(ws, reload_planner=not a.no_planner_reload)
    if a.transport == "streamable-http":
        from mcp.server.transport_security import TransportSecuritySettings
        srv.run("streamable-http", host=a.host, port=a.port, transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))
    else:
        srv.run("stdio")


if __name__ == "__main__":
    main()
