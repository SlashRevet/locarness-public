"""Read-only 1-shot codebase comprehension pass (`locarness/prewalk.py`).

Before Step 1 (and before `propose_sub_slices` / `--split-first`), reads the current writable files
once and asks the model 4 concrete, bounded questions (~150-250 words total):
1. Current flow (how the relevant files/functions/regexes work today)
2. Invariants to preserve (existing signatures, return tuple arities, edge cases)
3. Exact edit plan (concrete file -> function changes)
4. Edge-case traps (bugs to avoid)

The raw multi-file dump is discarded after this single call, keeping the coding loop's context lean
while giving both Step 1 and `autosplit` an accurate mental model of the existing code.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .workspace import files_under, read_text

PREWALK_MAX_CHARS = 18000
PREWALK_BRIEF_MAX_CHARS = 1800
PREWALK_MAX_TOKENS = 768
PREWALK_THINK_MAX_TOKENS = 2048


def _collect_context(
    ws: Path,
    write_roots: list[str],
    *,
    show_roots: list[str] | None = None,
    max_chars: int = PREWALK_MAX_CHARS,
) -> str:
    """Gather bounded read-only file contents from `write_roots` (plus explicit test files in `show_roots`)."""
    paths: list[Path] = []
    seen: set[str] = set()
    for p in sorted(files_under(ws, write_roots)):
        rel = p.relative_to(ws).as_posix()
        if rel not in seen:
            seen.add(rel)
            paths.append(p)
    for raw in show_roots or []:
        cand = ws / raw
        if cand.is_file():
            rel = cand.relative_to(ws).as_posix()
            if rel not in seen:
                seen.add(rel)
                paths.append(cand)
    blocks: list[str] = []
    used = 0
    per_file = max(1500, max_chars // max(1, len(paths)))
    for p in paths[:16]:
        src = read_text(p)
        if not src:
            continue
        rel = p.relative_to(ws).as_posix()
        if len(src) > per_file:
            half = per_file // 2
            src = src[:half] + "\n... [truncated] ...\n" + src[-half:]
        block = f"### {rel} ({len(src.splitlines())}L)\n{src.rstrip()}\n"
        if used + len(block) > max_chars and blocks:
            break
        blocks.append(block)
        used += len(block)
    return "\n".join(blocks)


def _prewalk_prompt(goal: str, code_context: str) -> str:
    return (
        "Read the task goal and current codebase files below BEFORE making any edits.\n"
        "CRITICAL: Every signature, keyword (`async`, `def`, `class`), return type, and file path in the Task Goal is IMMUTABLE — quote verbatim if referenced, NEVER reinterpret or alter them.\n"
        "Answer ONLY these 4 questions in concise bullet points (~150-250 words total, NO full code blocks):\n"
        "1. Current flow: How do the relevant files, functions, loops, or data paths work right now?\n"
        "2. Invariants to preserve: Which existing function signatures, return shapes, or behaviors MUST NOT break?\n"
        "3. Exact edit plan (file -> function): Which specific files and functions need changes, and what does each change do?\n"
        "4. Edge-case traps: What concrete bugs or boundary conditions must be avoided?\n\n"
        f"## Task Goal\n{goal.strip()[:3000]}\n\n"
        f"## Current Files\n{code_context}\n"
    )


def run_prewalk(
    model: Any,
    ws: Path,
    goal: str,
    write_roots: list[str],
    *,
    show_roots: list[str] | None = None,
    thinking: bool = False,
) -> str:
    """Run a single read-only 4-question comprehension pass; returns compact brief or '' on failure."""
    ctx = _collect_context(ws, write_roots, show_roots=show_roots)
    if not ctx:
        return ""
    active_model = model
    if thinking and hasattr(model, "with_profile"):
        try:
            active_model = model.with_profile(True, None, "prewalk")
        except Exception:
            active_model = model
    try:
        resp = active_model.complete(
            [
                {"role": "system", "content": "You are a concise senior engineer analyzing existing code before editing. Answer the 4 questions in tight bullet points (~150-250 words)."},
                {"role": "user", "content": _prewalk_prompt(goal, ctx)},
            ],
            max_tokens=PREWALK_THINK_MAX_TOKENS if thinking else PREWALK_MAX_TOKENS,
        )
        text = (resp.text or "").strip()
    except Exception:
        return ""
    return text[:PREWALK_BRIEF_MAX_CHARS].strip()


__all__ = ["PREWALK_MAX_CHARS", "run_prewalk"]
