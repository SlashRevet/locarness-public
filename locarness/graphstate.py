"""The code graph's state for Claude (D-093 S5, R-005, R-011): present or not, how far behind the code, rebuilt by hooks or not.

On 2026-10-08 the main checkout's graph was six hours behind (`graphify explain "D_083"`: 2 edges, 9 on a fresh build) and
a worktree had none, so the lookups CLAUDE.md names answered from a stale graph or not at all. This module reads the
state; `ensure_graph` builds a missing graph (AST only, local, about 2 s here); the SessionStart hook calls it and the
register prints `state_line`. The 27B model never sees any of it (D-085).
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

GRAPH = "graphify-out/graph.json"
HOOK_MARKER = "graphify-hook-start"  # what `graphify hook install` writes into post-commit
BUILD_TIMEOUT = 25  # seconds; the SessionStart hook's own timeout is 30, and a build here takes about 2


@dataclass(frozen=True)
class GraphState:
    present: bool
    behind: int  # commits touching Python since the graph was written (0 when absent or unknown)
    hooks: bool  # graphify's post-commit hook is installed in the repository's hooks directory
    installed: bool  # the graphify CLI is on PATH
    worktree: bool = False  # a linked worktree: graphify's hooks exit there by design (git-dir != common-dir), so they
    #                         keep only the main checkout's graph current (read in the installed hook, 2026-10-08)


def _git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def _hooks_installed(root: Path) -> bool:
    common = _git(root, "rev-parse", "--git-common-dir")
    hook = (root / common / "hooks" / "post-commit") if common else None
    return bool(hook and hook.is_file() and HOOK_MARKER in hook.read_text(errors="replace", encoding="utf-8"))


def graph_state(root: Path) -> GraphState:
    graph = root / GRAPH
    behind = 0
    if graph.is_file():
        since = int(graph.stat().st_mtime)
        behind = len(_git(root, "log", f"--since={since}", "--format=%h", "--", "*.py").splitlines())
    gitdir, common = (Path(root / _git(root, "rev-parse", p)).resolve() for p in ("--git-dir", "--git-common-dir"))
    return GraphState(graph.is_file(), behind, _hooks_installed(root), shutil.which("graphify") is not None, gitdir != common)


def ensure_graph(root: Path, timeout: int = BUILD_TIMEOUT) -> bool:
    """Build the graph when it is missing or behind the code (R-005, R-018: graphify's git hooks exit in a linked worktree,
    so nothing else keeps a worktree's graph current); True when a build ran and succeeded. Never raises. `timeout` is the
    hook's by default; a first build on a large project passes its own (ONBOARD-1: GameCodebase's took 26 s)."""
    if shutil.which("graphify") is None:
        return False
    state = graph_state(root)
    if state.present and state.behind == 0:
        return False
    try:
        r = subprocess.run(["graphify", "update", "."], cwd=root, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and (root / GRAPH).is_file()


def state_line(state: GraphState, built_now: bool = False) -> str:
    """One register line: what the lookups can be trusted for right now."""
    if not state.installed:
        return "Code graph: graphify is not installed (`uv tool install graphifyy`); lookups fall back to the shims and grep."
    where = "built or rebuilt at this session start" if built_now else ("absent: run `graphify update .`" if not state.present else
             "current" if state.behind == 0 else f"{state.behind} code commit(s) behind: run `graphify update .`")
    if not state.hooks:
        hooks = "no rebuild hooks: `graphify hook install` (D-093)"
    elif state.worktree:
        hooks = ("this is a worktree: graphify's git hooks rebuild only the main checkout; the session start rebuilds it, after "
                 "commits run `graphify update .`")
    else:
        hooks = "rebuilt on every commit and checkout (git hooks)"
    return f"Code graph (graphify-out/graph.json): {where}; {hooks}."


__all__ = ["GRAPH", "GraphState", "ensure_graph", "graph_state", "state_line"]
