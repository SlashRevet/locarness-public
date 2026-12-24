"""The handover as the whole takeover (D-093 S4, R-004): the template's sections, the derived state, the check, the pointer.

The owner says "handover": the session rewrites `docs/HANDOVER.md` from `docs/handover/TEMPLATE_HANDOVER.md`, runs
`tools/handover.py write` and `check`, and replies with `POINTER` and nothing else. Every open question goes into
section 1 (with Claude's recommendation, R-004) and into `docs/RULINGS.md` as `*Answer:* open`, so the session can close
with no question left in the chat.

Split by what can be derived (GameCodebase's lesson: "prose rots; a derivation cannot"): sections 1-6 are the session's
judgement, section 7 is generated between markers and checked byte for byte, so it can never disagree with the repo.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .register import decision_states
from .rulings import RulingsLog
from .scratchpad import candidates, summary

SECTIONS = (
    "## 1. What you need to rule",
    "## 2. What landed",
    "## 3. What is true now",
    "## 4. What I did not finish, and what I shortcut",
    "## 5. Traps this session paid for",
    "## 6. The next session",
    "## 7. State (derived)",
)
START, END = "<!-- derived:start -->", "<!-- derived:end -->"
POINTER = ("Read docs/HANDOVER.md in full, then CLAUDE.md. The handover is your instructions: section 1 is what the owner "
           "still has to rule, section 6 your first action and your fence. To find a function or see how code connects, use "
           "graphify first (`graphify explain \"<symbol>\"`, `graphify affected \"<symbol>\"`, `graphify path \"A\" \"B\"`; in a "
           "worktree run `graphify update .` first); grep only once the structure is clear (R-038). "
           "The standing go holds from the first message (R-853, R-886); the owner's word is needed for what section 6's fence names.")
_PLACEHOLDER = re.compile(r"\{\{[^}]+\}\}")


def _git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def last_commits(root: Path, n: int = 8) -> list[str]:
    """The last `n` commits as `hash subject`, the handover's own left out so committing it cannot stale section 7:
    a commit touching only the handover, and a commit titled `Handover (R-###)`, which also carries the open
    questions into RULINGS.md (R-354). A rulings-only commit under another title still counts."""
    return _git(root, "log", "-n", str(n), "--invert-grep", "--grep=^Handover (R-", "--format=%h %s",
                "--", ".", ":!docs/HANDOVER.md").splitlines()


def derived_state(root: Path) -> str:
    """Section 7's body: the last commits (the handover's own left out, `last_commits`), decision states, open
    rulings, break checks, test functions. Files and git only."""
    commits = last_commits(root)
    states: dict[str, list[str]] = {}
    for did, (state, _, _) in decision_states(root).items():
        states.setdefault(state, []).append(did)
    open_r = [f"{r.id} {r.title}" for r in RulingsLog(root / "docs" / "RULINGS.md").rulings() if r.open]
    checks = len(re.findall(r"^\[\[check\]\]", (root / "tests" / "break_checks.toml").read_text(encoding="utf-8"), re.M))
    tests = sum(len(re.findall(r"^def test_", p.read_text(encoding="utf-8"), re.M)) for p in sorted((root / "tests").glob("test_*.py")))
    lines = ["- last commits (the handover's own excluded; where they live is section 2's job: a branch name here would go stale "
             "the moment the branch is merged):", *[f"  - `{c[:120]}`" for c in commits],
             f"- decisions: {sum(len(v) for v in states.values())}, newest {max(decision_states(root), default='-')}; "
             + "; ".join(f"{s} {len(v)}" for s, v in sorted(states.items())),
             f"- dark: {', '.join(states.get('dark', [])) or '-'}; live (on, not measured): {', '.join(states.get('live', [])) or '-'}; "
             f"draft (not ruled): {', '.join(states.get('draft', [])) or '-'}",
             f"- open rulings: {'; '.join(open_r) or 'none'}",
             f"- break checks: {checks}; test functions: {tests}",
             f"- {summary(candidates(root))} (R-249)"]
    return "\n".join(lines)


def with_state(text: str, state: str) -> str:
    """The document with section 7's marked block replaced by `state` (the markers must be present)."""
    head, _, rest = text.partition(START)
    _, _, tail = rest.partition(END)
    return f"{head}{START}\n{state}\n{END}{tail}"


def _section(text: str, heading: str) -> str:
    start = text.find(heading)
    if start < 0:
        return ""
    nxt = [text.find(h, start + len(heading)) for h in SECTIONS if text.find(h, start + len(heading)) > 0]
    return text[start + len(heading):min(nxt) if nxt else len(text)].strip()


def check(text: str, root: Path, today: str | None = None) -> list[str]:
    """Problems in a handover document, [] when it may be handed over."""
    problems = [f"missing or empty: {h}" for h in SECTIONS if not _section(text, h)]
    if (found := _PLACEHOLDER.findall(text)):
        problems.append(f"placeholders left: {sorted(set(found))[:5]}")
    if START not in text or END not in text:
        problems.append("section 7 has no derived block (markers missing)")
    elif with_state(text, derived_state(root)) != text:
        problems.append("section 7 is stale: run `uv run python tools/handover.py write`")
    rule_part = _section(text, SECTIONS[0])
    missing = [r.id for r in RulingsLog(root / "docs" / "RULINGS.md").rulings() if r.open and r.id not in rule_part]
    if missing:
        problems.append(f"open rulings not in section 1: {missing}")
    if today and today not in text.splitlines()[0]:
        problems.append(f"the title line does not carry today's date ({today})")
    return problems


__all__ = ["END", "POINTER", "SECTIONS", "START", "check", "derived_state", "with_state"]
