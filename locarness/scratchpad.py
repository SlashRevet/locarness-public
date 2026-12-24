"""The scratchpad check (R-249; adopted from GameCodebase's `wiring_check --scratchpad`, its P1.39 (2)).

A session's scratchpad is temporary by construction, so a reusable script written there is lost unless someone acts. This
lists the session scratchpads' scripts of this checkout that are non-trivial, have no counterpart under the repository's
code (a promoted script clears itself) and carry no `# throwaway` marker in their header. It asks; it does not judge
reusability: the answer is written on the file. GameCodebase's lesson kept: only the header counts, so a file that merely
mentions the marker is not silenced. Shown in the handover's section 7 and once per file at the end-of-reply hook; never a gate.
"""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

MIN_LINES = 20  # non-blank lines: below this a script is a one-off
HEAD_LINES = 10  # the marker counts only in the header
THROWAWAY = re.compile(r"#\s*throwaway\b", re.I)
CODE_ROOTS = ("tools", "spikes", "bench", "locarness")  # a script with the same name there counts as promoted


def scratch_root(checkout: Path) -> Path:
    """Claude Code's per-checkout folder of session scratchpads: <tmp>/claude-<uid>/<the checkout path, / and . as ->."""
    slug = re.sub(r"[/.]", "-", str(checkout.resolve()))
    return Path(tempfile.gettempdir()) / f"claude-{os.getuid()}" / slug


def candidates(checkout: Path, root: Path | None = None) -> list[tuple[Path, int]]:
    """(script, non-blank lines) for every unpromoted, unmarked, non-trivial `.py` in this checkout's session scratchpads."""
    promoted = {p.stem for r in CODE_ROOTS for p in (checkout / r).rglob("*.py")}
    out = []
    for p in sorted((root or scratch_root(checkout)).glob("*/scratchpad/*.py")):
        try:
            text = p.read_text(errors="replace", encoding="utf-8")
        except OSError:
            continue
        if p.stem in promoted or THROWAWAY.search("\n".join(text.splitlines()[:HEAD_LINES])):
            continue
        n = sum(1 for line in text.splitlines() if line.strip())
        if n >= MIN_LINES:
            out.append((p, n))
    return out


def summary(found: list[tuple[Path, int]]) -> str:
    """One line for section 7 or the hook: the names and sizes, or none."""
    if not found:
        return "scratchpad scripts to promote or mark `# throwaway`: none"
    return (f"scratchpad scripts to promote or mark `# throwaway` ({len(found)}): "
            + ", ".join(f"{p.name} ({n} lines)" for p, n in found))


__all__ = ["CODE_ROOTS", "HEAD_LINES", "MIN_LINES", "THROWAWAY", "candidates", "scratch_root", "summary"]
