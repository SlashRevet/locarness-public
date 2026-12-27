"""Model-driven incremental auto-splitter for blocked slices (`autosplit.py`, enabled by default / opt-out).

When a slice blocks on `budget`, `blocked` (e.g. LOOP-5), or output-cutoff `error`, asks the local
model itself (1-shot JSON schema) to break that slice into 2-4 tiny incremental passes (up to
`DEFAULT_AUTOSPLIT_DEPTH` levels deep) on the same `write_roots` and immutable `accept_cmd`, each
gated by new `required_symbols` so `ACCEPT-0` stays enforced. Zero overhead on passing slices.
"""
from __future__ import annotations

import json
import re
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
            if clean not in source_goal or (clean.istitle() and clean.isalpha() and not code_ref):
                continue
        guards.append(
            f'(grep -rqE "\\b{clean}\\b" . --exclude-dir=.git --exclude-dir=.locarness '
            f'--exclude-dir=build --exclude-dir=rom || (echo "MISSING required symbol: {clean}" >&2; exit 1))'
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


def propose_sub_slices(
    model: Any, slice_def: dict[str, Any], failure_summary: str = "", *, max_parts: int = 4, ref_toc_text: str = "", final_gate: str = "",
) -> list[dict[str, Any]]:
    """Ask `model` (1-shot JSON) to split a blocked slice into 2..`max_parts` incremental passes."""
    title, goal = str(slice_def.get("title") or ""), str(slice_def.get("goal") or "")
    roots, base_accept = list(slice_def.get("write_roots") or []), str(slice_def.get("accept_cmd") or "")
    req_syms = list(slice_def.get("required_symbols") or [])

    ref_block = f"\n{ref_toc_text}\nUse the exact section names/terminology from the reference manuals above; do NOT invent bit positions or format names.\n" if ref_toc_text else ""
    prompt = (
        f"The following slice blocked before finishing:\n"
        f"- Title: {title}\n"
        f"- Goal: {goal}\n"
        f"- Files: {roots}\n"
        f"- Required final symbols: {req_syms}\n"
        f"- Failure summary: {(failure_summary or 'budget exhausted')[:600]}\n"
        f"{ref_block}\n"
        f"Split this ONE slice into 2 to {max_parts} tiny, incremental passes on the SAME files:\n"
        "- Pass 1 implements and WIRES the first working vertical subset directly into the existing entrypoints in the allowed target files (NEVER invent standalone uncalled skeleton helper functions).\n"
        "- Each later pass extends the existing wired code with the remaining subset while keeping earlier behavior working.\n"
        "- The final pass must satisfy ALL required final symbols.\n"
        "- Give each pass 1-2 `required_symbols` that are real public/required names from the task goal (NEVER invent throwaway helper names or `test_*` symbols in protected `tests/`).\n"
        "- Keep each pass small (~40-80 lines of new code).\n"
        "- Only split work explicitly requested by the goal or reference manual; never invent extra features just to add more passes (2 passes is fine).\n"
        "- Only mention test edits if a test path is explicitly in the allowed target files.\n"
    )
    try:
        resp = model.complete(
            [
                {"role": "system", "content": "You are a senior software architect. Output ONLY valid JSON matching the schema."},
                {"role": "user", "content": prompt},
            ],
            schema=AUTOSPLIT_SCHEMA,
            max_tokens=2048,
        )
        data = json.loads((resp.text or "").strip())
    except Exception:
        return []
    raw = data.get("sub_slices") or []
    out: list[dict[str, Any]] = []
    items = raw[:max_parts]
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
