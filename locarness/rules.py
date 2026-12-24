"""The rules as records (D-093 S6/S9, R-007, R-009): `docs/RULES.md` parsed into entries with id, anchors, reach and check.

One parser for every reader (`ask_check`, the codified check, the rule nodes in the graph): a second regex beside this one
is how a format example inside a code fence once became a rule called "ID". Fenced blocks are skipped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .decision_graph import state_of

_HEAD = re.compile(r"^\*\*([A-Z][A-Z0-9-]*)\*\* · (.+?) · \*anchors:\* ([^·\n]+?) · \*enforceability:\* (GATE|DERIVED|BEHAVIOURAL)\s*$", re.M)
_FENCE = re.compile(r"^```.*?^```", re.M | re.S)
_ID = re.compile(r"\b[DR]-\d{3}\b")


@dataclass(frozen=True)
class Rule:
    id: str  # "N10", "OWNER"
    title: str
    anchors: tuple[str, ...]  # D-### and R-### the rule comes from
    enforceability: str  # GATE | DERIVED | BEHAVIOURAL
    text: str  # the whole entry, head line included


def parse_rules(text: str) -> list[Rule]:
    """Every `**ID** · title · *anchors:* … · *enforceability:* …` entry outside fenced blocks, in order."""
    clean = _FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)  # keep offsets' line structure, drop the fences
    heads = list(_HEAD.finditer(clean))
    out = []
    for i, h in enumerate(heads):
        body = clean[h.start():heads[i + 1].start() if i + 1 < len(heads) else len(clean)].strip()
        out.append(Rule(h.group(1), h.group(2).strip(), tuple(_ID.findall(h.group(3))), h.group(4), body))
    return out


def load_rules(root: Path) -> list[Rule]:
    path = root / "docs" / "RULES.md"
    return parse_rules(path.read_text(encoding="utf-8")) if path.is_file() else []


# --- S9 (R-009): a rule's reach over the domains, derived from where the decisions citing its anchors live ---------------

PUSH_MIN = 0.15  # a rule is shown in a domain where at least this share of its citing decisions' domain memberships lies


def citing(rule: Rule, bodies: dict[str, str]) -> list[str]:
    """The decisions that cite one of a rule's anchors, the anchors themselves excluded (GameCodebase's R44: "that id, cited by N
    decisions"). Counting the anchor gave a rule anchored only on D-093 D-093's own spread as if it were history; a rule
    nobody cites yet has no reach and is global until it is cited (2026-10-08, gap 5). A draft does not count (R-660, as
    R-074's "a draft sets no state"): an unruled design citing D-047 moved STRUCTURE out of the loop's pushed rules."""
    anchors = set(rule.anchors)
    return sorted(d for d, body in bodies.items()
                  if d not in anchors and state_of(body) != "draft"  # RULE-draft (R-660): a draft is not ruled, it shifts no reach
                  and anchors & (set(_ID.findall(body)) - {d}))


def weights(rule: Rule, bodies: dict[str, str], domains_of: dict[str, list[str]]) -> dict[str, float]:
    """tag -> share of the citing decisions' domain memberships (GameCodebase's R44: derived, never assigned; a rule attached
    flatly to every domain surfaces everywhere, which is the same as nowhere)."""
    counts: dict[str, int] = {}
    for d in citing(rule, bodies):
        for tag in domains_of.get(d, []):
            counts[tag] = counts.get(tag, 0) + 1
    total = sum(counts.values())
    return {t: round(n / total, 2) for t, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))} if total else {}


def is_global(w: dict[str, float]) -> bool:
    """A rule whose heaviest domain is `global`, or which nobody cites yet (no weights), binds everywhere and is already
    always loaded: it is never pushed."""
    return not w or max(w, key=lambda t: (w[t], t == "global")) == "global"


def pushed(rule_weights: dict[str, dict[str, float]], tag: str, top: int = 5) -> list[tuple[str, float]]:
    """(rule id, weight) shown on the first touch of domain `tag`: non-global rules weighing at least PUSH_MIN there."""
    hits = [(rid, w[tag]) for rid, w in rule_weights.items() if not is_global(w) and w.get(tag, 0) >= PUSH_MIN]
    return sorted(hits, key=lambda h: (-h[1], h[0]))[:top]


def read_weights(root: Path) -> dict[str, dict[str, float]]:
    """rule id -> weights, read back from the committed rules shim (the guard runs on every tool call, so it never derives)."""
    import ast

    shim = root / "_decision_graph" / "rules.py"
    if not shim.is_file():
        return {}
    out = {}
    for node in ast.parse(shim.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ClassDef):
            fields = {t.id: s.value for s in node.body if isinstance(s, ast.Assign) for t in s.targets if isinstance(t, ast.Name)}
            if "ID" in fields and "WEIGHTS" in fields:
                out[ast.literal_eval(fields["ID"])] = ast.literal_eval(fields["WEIGHTS"])
    return out


__all__ = ["PUSH_MIN", "Rule", "citing", "is_global", "load_rules", "parse_rules", "pushed", "read_weights", "weights"]
