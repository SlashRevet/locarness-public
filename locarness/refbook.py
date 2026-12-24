"""Read-only Reference Book (opt-in `ref_roots` + bounded section-indexed `read_ref`).

Lets a local model consult public specifications, RFCs, datasheets, or manuals on demand without
dumping whole books into a 16K/32K context window. Only a compact heading Table of Contents enters
the frozen prompt; `read_ref(query)` returns the top matching section(s) bounded to `max_chars`.
"""
from __future__ import annotations

import re
from pathlib import Path

from .actions import Action

REF_ACTION = Action(
    "read_ref",
    "look up a section in the read-only reference manuals by heading or keyword query",
    {"query": "string"},
)
_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
_WORD = re.compile(r"[a-z0-9_]+")


def _ref_files(ws: Path, ref_roots: list[str]) -> list[Path]:
    found: list[Path] = []
    for root in ref_roots:
        base = (ws / root).resolve()
        if not base.is_relative_to(ws) or not base.exists():
            continue
        if base.is_file():
            found.append(base)
        else:
            found.extend(sorted(p for p in base.rglob("*") if p.is_file() and p.suffix.lower() in (".md", ".txt")))
    return found


def _parse_sections(path: Path, ws: Path) -> list[tuple[str, str, str]]:
    """Return [(rel_path, heading, body)] for each Markdown heading section in `path`."""
    rel = path.relative_to(ws).as_posix()
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    sections: list[tuple[str, str, str]] = []
    cur_head = path.stem
    cur_buf: list[str] = []
    for line in lines:
        if m := _HEADING.match(line):
            if cur_buf:
                sections.append((rel, cur_head, "\n".join(cur_buf).strip()))
            cur_head = m.group(2).strip()
            cur_buf = [line]
        else:
            cur_buf.append(line)
    if cur_buf:
        sections.append((rel, cur_head, "\n".join(cur_buf).strip()))
    return sections


def ref_toc(ws: Path, ref_roots: list[str], max_headings: int = 80) -> str:
    """Compact Table of Contents of all reference books under `ref_roots` (frozen in prompt)."""
    if not ref_roots:
        return ""
    lines: list[str] = []
    for p in _ref_files(ws, ref_roots):
        rel = p.relative_to(ws).as_posix()
        heads = [h for _, h, _ in _parse_sections(p, ws)]
        if heads:
            lines.append(f"- `{rel}`: " + " | ".join(heads[:max_headings]))
    if not lines:
        return ""
    return (
        "# Reference Manuals (read-only; call `read_ref` with a heading or keyword for exact specs)\n"
        + "\n".join(lines)
    )


def _score(query: str, q_words: set[str], heading: str, body: str) -> int:
    q = query.strip().lower()
    h = heading.lower()
    if q == h:
        return 1000
    score = 200 if q and q in h else 0
    h_words = set(_WORD.findall(h))
    b_words = set(_WORD.findall(body.lower()))
    score += 40 * len(q_words & h_words)
    score += 5 * len(q_words & b_words)
    if q and q in body.lower():
        score += 30
    return score


def read_ref(
    ws: Path,
    ref_roots: list[str],
    query: str,
    max_chars: int = 6000,
    seen: set[str] | None = None,
) -> str:
    """Return top 1-4 matching reference sections for `query`, bounded to `max_chars`.

    When `seen` is supplied (per-run set), repeating a query whose top section was already
    returned yields a short nudge instead of re-dumping identical reference text (prevents
    read_ref repeat loops).
    """
    if not ref_roots:
        return "no reference manuals configured"
    q = (query or "").strip()
    sections = [sec for p in _ref_files(ws, ref_roots) for sec in _parse_sections(p, ws)]
    if not sections:
        return "no reference manuals found under ref_roots"
    if not q:
        return "available sections:\n" + "\n".join(f"- {r}: {h}" for r, h, _ in sections[:40])
    q_words = set(_WORD.findall(q.lower()))
    ranked = sorted(
        ((_score(q, q_words, h, b), r, h, b) for r, h, b in sections),
        key=lambda x: x[0],
        reverse=True,
    )
    hits = [item for item in ranked if item[0] > 0][:4]
    if not hits:
        avail = ", ".join(h for _, h, _ in sections[:25])
        return f"no section matched {q!r}. Available headings: {avail}"
    top_key = f"{hits[0][1]} :: {hits[0][2]}"
    if seen is not None:
        if top_key in seen:
            return (
                f"Already read [{top_key}] earlier in this run (see previous tool output) — "
                "do not re-read the same reference section; inspect your workspace files with "
                "`read_part` or apply your edit."
            )
        seen.add(top_key)
    out: list[str] = []
    used = 0
    for _, rel, head, body in hits:
        block = f"[{rel} :: {head}]\n{body}"
        if used + len(block) > max_chars:
            block = block[: max(200, max_chars - used)] + "\n... (clipped)"
        out.append(block)
        used += len(block)
        if used >= max_chars:
            break
    return "\n\n---\n\n".join(out)
