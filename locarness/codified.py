"""What enforces a decision or a rule (D-093 S6, R-006, N15): the `*Codified:*` line, and a check that every claim in it exists.

GameCodebase's lesson: "logging a decision records it; it does not make it happen". A `*Codified:*` line names the check that
does (a test, a break check, a hook) or says `NOT ENFORCEABLE` honestly; `grep "NOT ENFORCEABLE"` is then the list of what
runs on attention alone. A line naming a check that does not exist is worse than none, because it stops anyone looking;
so every reference it makes is verified here. Prose around the references is allowed; a line with neither a verifiable
reference nor `NOT ENFORCEABLE` is a claim of nothing and fails.
"""
from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

_LINE = re.compile(r"^\*Codified:\*\s*(.+)$", re.M)
_TEST = re.compile(r"\b(tests/[\w/]+\.py)(?:::(\w+))?")
_BREAK = re.compile(r"\bbreak check ([A-Z][\w-]*[\w])")
_HOOK = re.compile(r"\bhook (tools/[\w/]+\.py)")
_PATH = re.compile(r"(?<![\w/])((?:docs|locarness|bench)/[\w./-]+\.(?:md|py|toml))")
HONEST = "NOT ENFORCEABLE"


@dataclass(frozen=True)
class Claim:
    kind: str  # test | break | hook | path
    ref: str


def codified_line(text: str) -> str:
    """The entry's `*Codified:*` text, "" when it has none (the first line wins)."""
    m = _LINE.search(text)
    return m.group(1).strip() if m else ""


def claims(line: str) -> list[Claim]:
    out = [Claim("test", f"{f}::{t}" if t else f) for f, t in _TEST.findall(line)]
    out += [Claim("break", b) for b in _BREAK.findall(line)]
    out += [Claim("hook", h) for h in _HOOK.findall(line)]
    out += [Claim("path", p) for p in _PATH.findall(line)]
    return out


def _wired_hooks(root: Path) -> str:
    settings = root / ".claude" / "settings.json"
    return json.dumps(json.loads(settings.read_text(encoding="utf-8"))) if settings.is_file() else ""


def missing(claim: Claim, root: Path) -> str:
    """Why a claim does not hold, "" when it does."""
    if claim.kind == "test":
        file, _, name = claim.ref.partition("::")
        if not (root / file).is_file():
            return f"{claim.ref}: no such file"
        if name and not re.search(rf"^def {name}\(", (root / file).read_text(encoding="utf-8"), re.M):
            return f"{claim.ref}: no such test"
        return ""
    if claim.kind == "break":
        ids = {c["id"] for c in tomllib.loads((root / "tests" / "break_checks.toml").read_text(encoding="utf-8"))["check"]}
        return "" if claim.ref in ids else f"break check {claim.ref}: not in tests/break_checks.toml"
    if claim.kind == "hook":
        if not (root / claim.ref).is_file():
            return f"hook {claim.ref}: no such file"
        return "" if claim.ref in _wired_hooks(root) else f"hook {claim.ref}: not wired in .claude/settings.json"
    return "" if (root / claim.ref).exists() else f"{claim.ref}: no such path"


def problems(entry_id: str, text: str, root: Path) -> list[str]:
    """[] when the entry's `*Codified:*` line exists and every check it names exists."""
    line = codified_line(text)
    if not line:
        return [f"{entry_id}: no *Codified:* line"]
    found = claims(line)
    if not found and HONEST not in line:
        return [f"{entry_id}: the *Codified:* line names no check and does not say {HONEST}"]
    return [f"{entry_id}: {why}" for c in found if (why := missing(c, root))]


__all__ = ["Claim", "HONEST", "claims", "codified_line", "missing", "problems"]
