"""ONBOARD-1 unit 5, the git source (D-107, R-062): commits whose message gives a reason are candidates for a decision.

One `git log` pass with the touched files; a commit counts when its subject or body carries a reason word. The most
recent GIT_CAP matching commits are kept and the total is reported (GameCodebase: 1,246 of 4,657 commits on 2026-10-11),
so the number says how much was left out.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

REASON = re.compile(r"\b(because|so that|instead of|revert(?:ed|s)?|deliberately|intentionally|on purpose)\b", re.I)
GIT_CAP = 500
_SEP, _FIELD = "\x1e", "\x1f"


def git_log(root: Path) -> list[tuple[str, str, str, tuple[str, ...]]]:
    """(sha, subject, body, files) per commit, newest first; empty outside git."""
    try:
        r = subprocess.run(["git", "log", f"--format={_SEP}%H{_FIELD}%s{_FIELD}%b{_FIELD}", "--name-only"],
                           cwd=root, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if r.returncode != 0:
        return []
    out = []
    for chunk in r.stdout.split(_SEP)[1:]:
        parts = chunk.split(_FIELD)
        if len(parts) < 4:
            continue
        sha, subject, body, tail = parts[0], parts[1], parts[2], parts[3]
        out.append((sha, subject, body, tuple(f for f in tail.strip().splitlines() if f.strip())))
    return out


def reason_sentence(text: str) -> str:
    """The first sentence of `text` that carries a reason word, trimmed."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if REASON.search(sentence):
            return sentence.strip()[:300]
    return text.strip()[:300]


def git_findings(root: Path):
    from .inventory import Finding
    matching = [(sha, s, b, files) for sha, s, b, files in git_log(root) if REASON.search(f"{s}\n{b}")]
    found = [Finding("git", s[:120], reason_sentence(f"{s}\n{b}"), sha[:10], files) for sha, s, b, files in matching[:GIT_CAP]]
    return found, len(matching)


__all__ = ["GIT_CAP", "REASON", "git_findings", "git_log", "reason_sentence"]
