"""Model-driven incremental auto-splitter for blocked slices (`autosplit.py`, enabled by default / opt-out).

When a slice blocks on `budget`, `blocked` (e.g. LOOP-5), or output-cutoff `error`, asks the local
model itself (1-shot JSON schema) to break that slice into 2-4 tiny incremental passes (up to
`DEFAULT_AUTOSPLIT_DEPTH` levels deep) on the same `write_roots` and immutable `accept_cmd`, each
gated by new `required_symbols` so `ACCEPT-0` stays enforced. Zero overhead on passing slices.
"""
from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any

AUTOSPLIT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "sub_slices": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "goal": {"type": "string"},
                    "required_symbols": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "goal", "required_symbols"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["sub_slices"],
    "additionalProperties": False,
}


DEFAULT_AUTOSPLIT_DEPTH = 2


def should_autosplit(end_reason: str, *, depth: int = 0, max_depth: int = DEFAULT_AUTOSPLIT_DEPTH) -> bool:
    """Trigger auto-split when a slice blocks on budget, stall, or token-cutoff error within depth."""
    return depth < max_depth and end_reason in ("budget", "blocked", "error")


_DEFERRED_RE = re.compile(
    r"\b(?:only matters later|matters later|later,\s*for|for a later|out of scope|not in this|not yet|future task|deferred)\b",
    re.IGNORECASE,
)


def _symbol_only_deferred(sym: str, source_goal: str) -> bool:
    """True when `sym` only appears inside clauses explicitly marked as deferred/future/out-of-scope."""
    pat = re.compile(rf"\b{re.escape(sym)}\b")
    hits = [c for c in re.split(r"[;\n]+|\.\s+", source_goal) if pat.search(c)]
    return bool(hits) and all(_DEFERRED_RE.search(c) for c in hits)


def build_sub_accept_cmd(
    ws: Path,
    base_accept: str,
    write_roots: list[str],
    required_symbols: list[str],
    protected: list[str] | tuple[str, ...] = (),
    source_goal: str = "",
) -> str:
    """Guard `base_accept` with non-empty new-file checks and grounded `required_symbols` grep checks."""
    tests_locked = any(p.strip("/").startswith("tests") for p in protected)
    guards: list[str] = [
        f'(test -s {r} || (echo "MISSING non-empty file: {r}" >&2; exit 1))'
        for r in write_roots if not (ws / r).exists()
    ]
    for sym in required_symbols:
        clean = sym.strip()
        if not clean or (tests_locked and clean.lower().startswith("test_")):
            continue
        if source_goal:
            code_ref = bool(re.search(rf'`{re.escape(clean)}`|{re.escape(clean)}\s*\(|\b(?:def|class)\s+{re.escape(clean)}\b', source_goal))
            if clean not in source_goal or (clean.istitle() and clean.isalpha() and not code_ref) or _symbol_only_deferred(clean, source_goal):
                continue
        search_targets = " ".join(shlex.quote(r) for r in write_roots if r.strip()) or "."
        guards.append(
            f'(grep -rqE "\\b{clean}\\b" {search_targets} --exclude-dir=.git --exclude-dir=.locarness '
            f'--exclude-dir=build --exclude-dir=rom --exclude-dir=tests --exclude-dir=tests_proof --exclude-dir=tests_regress '
            f'|| (echo "MISSING required symbol: {clean}" >&2; exit 1))'
        )
    if not guards:
        return base_accept
    return " && ".join(guards) + f" && ({base_accept})"


def intermediate_accept_cmd(base_accept: str, final_gate: str = "") -> str:
    """Strip an explicit `final_gate` (e.g. end-to-end proof script) from intermediate passes so
    Pass 1..N-1 run unit tests only, while the final pass always enforces the full `base_accept`."""
    gate = final_gate.strip()
    if gate and base_accept.rstrip().endswith(gate):
        prefix = base_accept.rstrip()[: -len(gate)].rstrip()
        if prefix.endswith("&&"):
            return prefix[:-2].rstrip()
    return base_accept


def _workspace_outline(ws: Path | None, roots: list[str]) -> str:
    """Compact deterministic file, top-level symbol, and intra-root dependency listing for `write_roots`."""
    if ws is None:
        return ""
    from .contracts import public_signatures
    from .workspace import files_under, read_text
    files = sorted(files_under(ws, roots))[:20]
    sources = {p.relative_to(ws).as_posix(): (read_text(p) or "") for p in files}
    stems = {Path(rel).stem: rel for rel in sources if rel.endswith(".py") and Path(rel).stem != "__init__"}
    importers: dict[str, list[str]] = {rel: [] for rel in sources}
    for rel, src in sources.items():
        if not rel.endswith(".py"):
            continue
        for stem, target in stems.items():
            if target != rel and re.search(rf"(?:from\s+\.?[\w.]*{re.escape(stem)}\s+import|\bimport\s+[\w., ]*\b{re.escape(stem)}\b)", src):
                importers[target].append(rel)
    lines: list[str] = []
    for p in files:
        rel = p.relative_to(ws).as_posix()
        src = sources[rel]
        syms = [s.name for s in public_signatures(src).values() if s.kind in ("class", "function")][:8] if p.suffix == ".py" else []
        sym_txt = f" — {', '.join(syms)}" if syms else ""
        used_by = f" [used by: {', '.join(importers[rel][:4])}]" if importers.get(rel) else ""
        lines.append(f"  - {rel} ({len(src.splitlines())}L){sym_txt}{used_by}")
    return "\n".join(lines)


_SLICING_ARCHETYPES = (
    "Workflow Archetype Reference (pick the matching structure — NEVER use vague titles like 'Core' / 'Refinement'):\n"
    "1. Pipeline / Dataflow Feature (producer -> consumer -> evaluator/caller): "
    "Pass 1 builds data types + producer; Pass 2 wires EVERY downstream consumer/caller listed under `[used by: ...]` above; "
    "Pass 3 handles edge cases, errors, and full verification.\n"
    "2. New Operation on Existing State (e.g. copy/transform/cache/invalidation): "
    "Pass 1 implements the pure helper/transform + signature; Pass 2 integrates into state/cache/callers and edge cases.\n"
    "3. Surgical Bug Fix (existing behavior broken): "
    "Pass 1 fixes the root-cause module; Pass 2 wires any affected callers/edge cases and verifies regressions.\n"
)


def propose_sub_slices(
    model: Any, slice_def: dict[str, Any], failure_summary: str = "", *, max_parts: int = 4, ref_toc_text: str = "", final_gate: str = "", ws: Path | None = None, prewalk_brief: str = "",
) -> list[dict[str, Any]]:
    """Ask `model` (1-shot JSON) to split a blocked slice into 2..`max_parts` incremental passes."""
    title, goal = str(slice_def.get("title") or ""), str(slice_def.get("goal") or "")
    roots, base_accept = list(slice_def.get("write_roots") or []), str(slice_def.get("accept_cmd") or "")
    req_syms = list(slice_def.get("required_symbols") or [])

    outline = _workspace_outline(ws, roots)
    files_block = f"- Target files & symbols:\n{outline}\n" if outline else f"- Files: {roots}\n"
    pw_block = f"\n## Codebase Pre-Walk\n{prewalk_brief.strip()}\n" if prewalk_brief.strip() else ""
    ref_block = f"\n{ref_toc_text}\nUse the exact section names/terminology from the reference manuals above; do NOT invent bit positions or format names.\n" if ref_toc_text else ""
    prompt = (
        f"Split the following task into incremental passes:\n"
        f"- Title: {title}\n"
        f"- Goal: {goal}\n"
        f"{files_block}"
        f"- Required final symbols: {req_syms}\n"
        f"- Context: {(failure_summary or 'budget exhausted')[:600]}\n"
        f"{pw_block}{ref_block}\n"
        f"{_SLICING_ARCHETYPES}\n"
        f"Split this ONE task into 2 to {max_parts} tiny, incremental passes:\n"
        "- Assign only the files that actually need changes for this specific task goal (leave already-working modules untouched); if the goal lives in 1 file, split by feature/method within that file rather than inventing work in other files.\n"
        "- Pass 1 implements and WIRES the first working vertical subset directly into existing entrypoints (NEVER invent standalone uncalled helpers).\n"
        "- Each later pass extends the wired code; across ALL passes combined, cover EVERY requirement in the goal (never drop evaluator, comparison, or consumer requirements).\n"
        "- Give each pass 1-2 `required_symbols` that are real public/required names from the task goal (NEVER invent throwaway names or `test_*` symbols in protected `tests/`).\n"
        "- NEVER create a pass for work the goal marks as deferred, future, or out-of-scope (e.g. 'only matters later', 'for a later task').\n"
        "- Keep each pass small (~40-80 lines of new code); only mention test edits if a test path is in the target files.\n"
    )
    split_model = model.with_profile(False, None, "autosplit") if hasattr(model, "with_profile") else model
    try:
        resp = split_model.complete(
            [{"role": "system", "content": "You are a senior software architect. Output ONLY valid JSON matching the schema."},
             {"role": "user", "content": prompt}],
            schema=AUTOSPLIT_SCHEMA, max_tokens=2048,
        )
        data = json.loads((resp.text or "").strip())
    except Exception:
        return []
    items = (data.get("sub_slices") or [])[:max_parts]
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(items, 1):
        sub_title = str(item.get("title") or f"{title} (Part {idx})").strip()
        sub_goal = str(item.get("goal") or "").strip()
        sub_syms = [str(s).strip() for s in (item.get("required_symbols") or []) if str(s).strip()]
        if not sub_goal:
            continue
        is_last = idx == len(items)
        if is_last:
            for rs in req_syms:
                if rs not in sub_syms:
                    sub_syms.append(rs)
        out.append({
            "title": sub_title,
            "goal": sub_goal,
            "write_roots": list(roots),
            "required_symbols": sub_syms,
            "accept_cmd": base_accept if is_last else intermediate_accept_cmd(base_accept, final_gate),
        })
    return out if len(out) >= 2 else []
