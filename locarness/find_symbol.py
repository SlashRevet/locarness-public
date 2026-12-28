"""Graph/AST-first symbol lookup with bounded scoped-grep fallback (`find_symbol`).

Checks the AST/anchor index first and returns exact `file:Lstart-Lend: signature` plus 1-hop
callers and callees (~100 tokens). Falls back to bounded directory-scoped text search only when
no AST symbol matches (e.g. macros, config keys, error strings).
"""
from __future__ import annotations

from pathlib import Path

from .actions import Action
from .workspace import read_text

FIND_SYMBOL_ACTION = Action(
    "find_symbol",
    "look up a symbol in the AST graph (returns file:lines, signature, 1-hop callers/callees; falls back to scoped grep)",
    {"name": "string", "scope": "string"},
)
_SKIP_DIRS = {".git", ".locarness", "build", "__pycache__", "node_modules", ".venv", ".pytest_cache"}


def _match_symbols(symbols: list[dict], query: str) -> list[dict]:
    q = query.strip()
    cid_q = q.strip("[]").lower()
    by_cid = [s for s in symbols if s.get("cid") == cid_q or any(f"[{cid_q}]" in c for c in (s.get("connections") or ()))]
    if by_cid and len(cid_q) == 3 and all(ch in "0123456789abcdef" for ch in cid_q):
        return by_cid[:10]
    exact = [s for s in symbols if s["name"] == q or s["name"].split(".")[-1] == q]
    if exact:
        return exact
    ql = q.lower()
    return [s for s in symbols if ql in s["name"].lower()][:10]


def _format_hit(sym: dict, callers_map: dict[str, list[str]]) -> str:
    loc = f"{sym['file']}:L{sym['start_line']}-L{sym['end_line']}"
    cid = f" [{sym['cid']}]" if sym.get("cid") else ""
    lines = [f"- {loc}{cid} ({sym['kind']}): {sym['signature']}"]
    callees = sym.get("calls") or []
    callers = callers_map.get(sym["anchor"]) or []
    if callees:
        lines.append("  callees: " + ", ".join(callees[:8]))
    if callers:
        short = [c.split(":", 2)[-1] if ":" in c else c for c in callers[:8]]
        lines.append("  callers: " + ", ".join(short))
    if conns := sym.get("connections"):
        lines.append("  connections: " + ", ".join(c.removeprefix("sym:") for c in conns[:6]))
    return "\n".join(lines)


def _scoped_grep(ws: Path, pattern: str, scope: str, max_hits: int = 15) -> str:
    base = (ws / scope).resolve() if scope else ws.resolve()
    if not base.is_relative_to(ws.resolve()) or not base.exists():
        return f"invalid scope {scope!r}"
    paths = [base] if base.is_file() else sorted(base.rglob("*"))
    hits: list[str] = []
    for p in paths:
        if not p.is_file() or any(part in _SKIP_DIRS for part in p.relative_to(ws).parts):
            continue
        text = read_text(p)
        if text is None or pattern not in text:
            continue
        rel = p.relative_to(ws).as_posix()
        for i, line in enumerate(text.splitlines(), 1):
            if pattern in line:
                hits.append(f"{rel}:{i}: {line.strip()[:140]}")
                if len(hits) >= max_hits:
                    return "[grep fallback — no AST symbol matched]\n" + "\n".join(hits) + f"\n... (capped at {max_hits} hits)"
    if not hits:
        return (
            f"no AST symbol or text match for {pattern!r} "
            "(not defined yet — implement it in your writable files or check spelling; do not re-query the same missing name)"
        )
    return "[grep fallback — no AST symbol matched]\n" + "\n".join(hits)


def find_symbol(ws: Path, name: str, scope: str = "", max_hits: int = 15) -> str:
    """AST-first lookup for `name` under `scope` (default workspace), falling back to scoped grep."""
    q = (name or "").strip()
    if not q:
        return "find_symbol requires a non-empty `name`"
    root = (scope or ".").strip() or "."
    target = (ws / root).resolve()
    if not target.is_relative_to(ws.resolve()) or not target.exists():
        return f"invalid scope {scope!r}"
    from .ast_index import index_workspace
    idx = index_workspace(ws, [root])
    matches = _match_symbols(idx.get("symbols") or [], q)
    if matches:
        callers = idx.get("callers") or {}
        header = f"[AST symbol match: {len(matches)}]"
        body = "\n".join(_format_hit(s, callers) for s in matches[:max_hits])
        return f"{header}\n{body}"
    return _scoped_grep(ws, q, scope, max_hits=max_hits)
