"""Zero-LLM AST anchor indexer, god-module outline, and 1-hop AST context slicer.

Provides deterministic, zero-token repository onboarding (`init_ast_anchors`),
oversized/god-module symbol outlines (`god_module_outline`), and minimal target +
1-hop caller/callee context extraction (`slice_ast_context`) used by both the
bounded `F-###` repair loop and cloud escalation bundles.
"""
from __future__ import annotations

import ast
import json
import re
import warnings
import zlib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .config import init_workspace, load_config
from .workspace import files_under, read_text

DEFAULT_GOD_LINE_THRESHOLD = 300
ANCHORS_FILE = ".locarness/ast_anchors.json"
SOURCE_EXTS = {".py", ".rs", ".c", ".h", ".cpp", ".hpp", ".js", ".ts", ".tsx", ".go"}
_CALL_RE = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
_LANG_DECLS: dict[str, re.Pattern[str]] = {
    ".rs": re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(fn|struct|enum|trait|impl)\s+([A-Za-z_]\w*)"),
    ".go": re.compile(r"^\s*(func|type)\s+(?:\([^)]*\)\s+)?([A-Za-z_]\w*)"),
    ".js": re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(function|class)\s+([A-Za-z_]\w*)"),
    ".ts": re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(function|class|interface|type)\s+([A-Za-z_]\w*)"),
    ".tsx": re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(function|class|interface|type)\s+([A-Za-z_]\w*)"),
    ".c": re.compile(r"^(?:static\s+|inline\s+|extern\s+)*(?:const\s+)?(?:struct\s+|enum\s+)?[A-Za-z_][\w\s\*]+?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*\{"),
    ".h": re.compile(r"^(?:static\s+|inline\s+|extern\s+)*(?:const\s+)?(?:struct\s+|enum\s+)?[A-Za-z_][\w\s\*]+?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*[\{;]"),
    ".cpp": re.compile(r"^(?:static\s+|inline\s+|extern\s+)*(?:const\s+)?[A-Za-z_][\w\s\*:<>&]+?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*\{"),
    ".hpp": re.compile(r"^(?:static\s+|inline\s+|extern\s+)*(?:const\s+)?[A-Za-z_][\w\s\*:<>&]+?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*[\{;]"),
}
_SKIP_CALLS = {"if", "for", "while", "switch", "match", "return", "sizeof", "catch", "elif", "with", "assert"}


@dataclass(frozen=True)
class SymbolAnchor:
    anchor: str
    file: str
    name: str
    kind: str
    start_line: int
    end_line: int
    signature: str
    calls: tuple[str, ...] = ()


def _py_calls(node: ast.AST) -> tuple[str, ...]:
    names: list[str] = []
    seen: set[str] = set()
    for child in ast.walk(node):
        if not isinstance(child, ast.Call):
            continue
        fn = child.func
        name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
        if name == "isinstance" and len(child.args) >= 2:
            arg = child.args[1]
            for e in (arg.elts if isinstance(arg, ast.Tuple) else [arg]):
                tname = e.id if isinstance(e, ast.Name) else (e.attr if isinstance(e, ast.Attribute) else "")
                if tname and tname not in seen and tname not in _SKIP_CALLS:
                    seen.add(tname)
                    names.append(tname)
        elif name and name not in seen and name not in _SKIP_CALLS:
            seen.add(name)
            names.append(name)
    return tuple(names[:30])


def anchor_cid(anchor: str) -> str:
    """Deterministic 3-hex connection ID for an AST anchor (Backlog #22)."""
    return f"{zlib.crc32(anchor.encode('utf-8')) % 4096:03x}"


def _py_sig(node: ast.FunctionDef | ast.AsyncFunctionDef, name: str) -> str:
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    args = ast.unparse(node.args)
    ret = f" -> {ast.unparse(node.returns)}" if node.returns is not None else ""
    return f"{prefix} {name}({args}){ret}"


def _index_python(rel: str, src: str) -> list[SymbolAnchor]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(src)
    except SyntaxError:
        return []
    out: list[SymbolAnchor] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno) or node.lineno
            out.append(SymbolAnchor(
                f"sym:{rel}:{node.name}", rel, node.name, "function",
                node.lineno, end, _py_sig(node, node.name), _py_calls(node),
            ))
        elif isinstance(node, ast.ClassDef):
            end = getattr(node, "end_lineno", node.lineno) or node.lineno
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            sig = f"class {node.name}({bases})" if bases else f"class {node.name}"
            out.append(SymbolAnchor(f"sym:{rel}:{node.name}", rel, node.name, "class", node.lineno, end, sig, ()))
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qname = f"{node.name}.{sub.name}"
                    send = getattr(sub, "end_lineno", sub.lineno) or sub.lineno
                    out.append(SymbolAnchor(
                        f"sym:{rel}:{qname}", rel, qname, "method",
                        sub.lineno, send, _py_sig(sub, qname), _py_calls(sub),
                    ))
    return out


def _brace_end_line(lines: list[str], start_idx: int) -> int:
    depth, seen_open = 0, False
    for idx in range(start_idx, len(lines)):
        for ch in lines[idx]:
            if ch == "{":
                depth += 1
                seen_open = True
            elif ch == "}":
                depth -= 1
                if seen_open and depth <= 0:
                    return idx + 1
    return min(len(lines), start_idx + 1)


def _body_calls(lines: list[str], start: int, end: int, own_name: str) -> tuple[str, ...]:
    names: list[str] = []
    seen: set[str] = {own_name}
    for line in lines[start - 1 : end]:
        for m in _CALL_RE.finditer(line):
            cand = m.group(1)
            if cand not in seen and cand not in _SKIP_CALLS:
                seen.add(cand)
                names.append(cand)
    return tuple(names[:30])


def _index_braced(rel: str, src: str, suffix: str) -> list[SymbolAnchor]:
    pat = _LANG_DECLS.get(suffix)
    if pat is None:
        return []
    lines = src.splitlines()
    out: list[SymbolAnchor] = []
    for idx, line in enumerate(lines):
        m = pat.match(line)
        if not m:
            continue
        kind = m.group(1) if m.lastindex and m.lastindex >= 2 else "function"
        name = m.group(2) if m.lastindex and m.lastindex >= 2 else m.group(1)
        start = idx + 1
        end = _brace_end_line(lines, idx)
        sig = line.strip().rstrip("{").strip()[:160]
        calls = _body_calls(lines, start, end, name)
        out.append(SymbolAnchor(f"sym:{rel}:{name}", rel, name, kind, start, end, sig, calls))
    return out


def index_file(ws: Path, rel: str) -> tuple[int, list[SymbolAnchor]]:
    """Return `(line_count, symbols)` for one workspace-relative source file."""
    p = ws / rel
    src = read_text(p)
    if src is None:
        return 0, []
    lines = len(src.splitlines())
    suf = p.suffix.lower()
    if suf == ".py":
        return lines, _index_python(rel, src)
    return lines, _index_braced(rel, src, suf)


def index_workspace(ws: Path, roots: list[str] | None = None, *, god_line_threshold: int = DEFAULT_GOD_LINE_THRESHOLD) -> dict:
    """Zero-LLM AST/symbol scan across workspace roots; builds anchors, 1-hop callers, and oversized file list."""
    cfg = load_config(ws)
    scan_roots = roots if roots is not None else list(cfg.write_roots)
    files_meta: dict[str, dict] = {}
    symbols: list[dict] = []
    oversized: list[dict] = []
    name_to_anchors: dict[str, list[str]] = {}

    for p in sorted(files_under(ws, scan_roots)):
        if p.suffix.lower() not in SOURCE_EXTS:
            continue
        rel = p.relative_to(ws).as_posix()
        line_count, syms = index_file(ws, rel)
        files_meta[rel] = {"anchor": f"file:{rel}", "lines": line_count, "symbol_count": len(syms), "oversized": line_count > god_line_threshold}
        for s in syms:
            symbols.append(asdict(s))
            short = s.name.split(".")[-1]
            name_to_anchors.setdefault(short, []).append(s.anchor)
        if line_count > god_line_threshold:
            oversized.append({"file": rel, "lines": line_count, "symbols": [f"{s.name} (L{s.start_line}-L{s.end_line})" for s in syms[:30]]})

    callers: dict[str, list[str]] = {}
    callees_map: dict[str, list[str]] = {}
    for s in symbols:
        src_anchor = s["anchor"]
        s["cid"] = anchor_cid(src_anchor)
        for callee in s["calls"]:
            for target_anchor in name_to_anchors.get(callee, ()):
                if target_anchor != src_anchor:
                    callers.setdefault(target_anchor, [])
                    if src_anchor not in callers[target_anchor]:
                        callers[target_anchor].append(src_anchor)
                    callees_map.setdefault(src_anchor, [])
                    if target_anchor not in callees_map[src_anchor]:
                        callees_map[src_anchor].append(target_anchor)
    for s in symbols:
        a = s["anchor"]
        peers = list(dict.fromkeys(callers.get(a, []) + callees_map.get(a, [])))
        s["connections"] = [f"{p} [{anchor_cid(p)}]" for p in peers[:10]]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "god_line_threshold": god_line_threshold,
        "roots": scan_roots,
        "files": files_meta,
        "symbols": symbols,
        "callers": callers,
        "callees": callees_map,
        "oversized_files": oversized,
    }


def connection_map_lines(ws: Path, roots: list[str], focus_names: list[str] | None = None, *, limit: int = 6) -> list[str]:
    """Compact #22 Anchor Connection Graph lines for `minimap` before step 1 (zero-LLM, bounded)."""
    idx = index_workspace(ws, roots=roots)
    syms = [s for s in idx["symbols"] if s.get("connections")]
    if not syms:
        return []
    focus = {n.lower() for n in (focus_names or ())}
    syms.sort(key=lambda s: (0 if s["name"].split(".")[-1].lower() in focus else 1, -len(s["connections"]), s["anchor"]))
    lines: list[str] = []
    for s in syms[:limit]:
        short_peers = ", ".join(p.removeprefix("sym:") for p in s["connections"][:5])
        lines.append(f"- {s['file']}:{s['name']} [{s['cid']}] <-> {short_peers}")
    return lines


def init_ast_anchors(ws: Path, roots: list[str] | None = None, *, god_line_threshold: int = DEFAULT_GOD_LINE_THRESHOLD, force: bool = False) -> dict:
    """Zero-LLM repository bootstrap: initializes `.locarness/` and writes `.locarness/ast_anchors.json` (cached when roots match)."""
    init_workspace(ws)
    cfg = load_config(ws)
    scan_roots = roots if roots is not None else list(cfg.write_roots)
    out_path = ws / ANCHORS_FILE
    if not force and (cached := load_ast_anchors(ws)) is not None and cached.get("roots") == scan_roots and cached.get("god_line_threshold") == god_line_threshold:
        return {
            "ok": True,
            "workspace": str(ws),
            "anchors_file": str(out_path),
            "files_indexed": len(cached.get("files", {})),
            "symbols_indexed": len(cached.get("symbols", [])),
            "oversized_files": cached.get("oversized_files", []),
            "cached": True,
        }
    idx = index_workspace(ws, roots=scan_roots, god_line_threshold=god_line_threshold)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(idx, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "workspace": str(ws),
        "anchors_file": str(out_path),
        "files_indexed": len(idx["files"]),
        "symbols_indexed": len(idx["symbols"]),
        "oversized_files": idx["oversized_files"],
    }


def load_ast_anchors(ws: Path) -> dict | None:
    p = ws / ANCHORS_FILE
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def god_module_outline(ws: Path, rel: str, *, threshold_lines: int = DEFAULT_GOD_LINE_THRESHOLD) -> str | None:
    """If `rel` exceeds `threshold_lines`, return a compact symbol+line-range outline instead of the full file."""
    line_count, syms = index_file(ws, rel)
    if line_count <= threshold_lines:
        return None
    header = f"## {rel} ({line_count} lines — oversized > {threshold_lines}; use read_part with line ranges)"
    if not syms:
        return header + "\n(no top-level symbols parsed; read targeted line ranges with read_part)"
    rows = [f"- L{s.start_line}-L{s.end_line} [{s.kind}] `{s.signature}`" for s in syms[:60]]
    if len(syms) > 60:
        rows.append(f"... ({len(syms) - 60} more symbols)")
    return header + "\n" + "\n".join(rows)


def _match_anchors(symbols: list[dict], targets: list[str]) -> list[dict]:
    wanted = [t.strip() for t in targets if t.strip()]
    matched: list[dict] = []
    seen: set[str] = set()
    for s in symbols:
        a = s["anchor"]
        if a in seen:
            continue
        if any(w == a or w == f"file:{s['file']}" or w == s["file"] or w == s["name"] or a.endswith(f":{w}") for w in wanted):
            seen.add(a)
            matched.append(s)
    return matched


def slice_ast_context(ws: Path, target_anchors: list[str], *, hops: int = 1, max_chars: int = 12000) -> dict:
    """Extract ONLY the exact source slices for `target_anchors` plus 1-hop caller/callee signatures (never whole files)."""
    idx = load_ast_anchors(ws) or index_workspace(ws)
    symbols = idx["symbols"]
    by_anchor = {s["anchor"]: s for s in symbols}
    by_short: dict[str, list[dict]] = {}
    for s in symbols:
        by_short.setdefault(s["name"].split(".")[-1], []).append(s)

    matched = _match_anchors(symbols, target_anchors)
    snippets: list[dict] = []
    used = 0
    caller_sigs: list[str] = []
    callee_sigs: list[str] = []
    seen_callers: set[str] = set()
    seen_callees: set[str] = set()

    for s in matched:
        src = read_text(ws / s["file"]) or ""
        lines = src.splitlines()
        chunk = "\n".join(f"{ln}: {lines[ln - 1]}" for ln in range(max(1, s["start_line"]), min(len(lines), s["end_line"]) + 1))
        if used + len(chunk) > max_chars:
            chunk = chunk[: max(200, max_chars - used)] + "\n... (clipped)"
        used += len(chunk)
        snippets.append({"anchor": s["anchor"], "file": s["file"], "lines": f"L{s['start_line']}-L{s['end_line']}", "signature": s["signature"], "code": chunk})
        if hops < 1:
            continue
        for c_anchor in idx.get("callers", {}).get(s["anchor"], ()):
            if c_anchor not in seen_callers and c_anchor in by_anchor:
                seen_callers.add(c_anchor)
                cs = by_anchor[c_anchor]
                caller_sigs.append(f"{cs['anchor']} (L{cs['start_line']}-L{cs['end_line']}): {cs['signature']}")
        for callee_name in s.get("calls", ()):
            for cs in by_short.get(callee_name, ()):
                if cs["anchor"] != s["anchor"] and cs["anchor"] not in seen_callees:
                    seen_callees.add(cs["anchor"])
                    callee_sigs.append(f"{cs['anchor']} (L{cs['start_line']}-L{cs['end_line']}): {cs['signature']}")

    return {"anchors": [s["anchor"] for s in matched], "snippets": snippets, "callers_1hop": caller_sigs[:25], "callees_1hop": callee_sigs[:25]}
