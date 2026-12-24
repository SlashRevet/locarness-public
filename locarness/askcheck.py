"""ASK-2 (D-093 S3): before a question reaches the owner, search what he already decided and ruled.

PLAN.md §9: "every candidate question is searched against the records first. Already answered → restate it as a
confirmation that cites the D record; partly answered → narrow it to the open part; not answered → ask it." Built first
over the docs Claude works from (decisions, rulings, the rules in CLAUDE.md and docs/RULES.md); the store's records
follow in P3. **It never answers for the owner** (R-001): it attaches his precedent so the question arrives with it.

Lexical BM25, no model: the corpus is project jargon (`run_tests`, `D-083`, `LOOP-5`) where the discriminating tokens
are literal, and GameCodebase measured the same choice on its 833 decisions. LOOKUP-1: every answer says what it searched,
so an empty result is never read as "nothing exists".
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .decision_graph import MarkdownLog
from .rules import load_rules
from .rulings import RulingsLog

MIN_SCORE = 0.15  # BM25 normalised by the question's best possible score. Measured 2026-10-08 on the real docs, 13 related
#                   questions and 5 unrelated ones: every intended precedent scored 0.19-0.61, the unrelated ones at most 0.12.
#                   TF-IDF cosine before it had no margin (0.098 against 0.093) and ranked long decisions low (D-086 third
#                   for its own question, D-080 sixth): BM25's length normalisation is the class fix for that dilution.
K1, B = 1.2, 0.75  # BM25's standard term saturation and length normalisation
TOP = 5
_TOKEN = re.compile(r"[a-z0-9_][a-z0-9_.-]*[a-z0-9_]|[a-z]{3,}")


@dataclass(frozen=True)
class Unit:
    id: str  # "D-083", "R-004", "RULE N10", "CLAUDE.md ¶12"
    kind: str  # decision | ruling | rule
    title: str
    text: str


def tokens(text: str) -> list[str]:
    """Lower-case words of three or more letters, identifiers and ids (`run_tests`, `d-083`); bare numbers are dropped."""
    return [t for t in _TOKEN.findall(text.lower()) if len(t) >= 3 and not t.replace(".", "").isdigit()]


def decision_units(root: Path) -> list[Unit]:
    """One unit per decision; an untitled early entry is named by its first body line."""
    return [Unit(e.id, "decision", e.title or (e.body.splitlines()[1:2] or [""])[0], e.body)
            for e in MarkdownLog(root / "docs" / "DECISIONS.md").entries()]


def ruling_units(root: Path) -> list[Unit]:
    return [Unit(r.id, "ruling", r.title, f"{r.title}\n{r.asked}\n{r.answer}\n{r.became}")
            for r in RulingsLog(root / "docs" / "RULINGS.md").rulings()]


def rule_units(root: Path) -> list[Unit]:
    """docs/RULES.md's entries (`locarness/rules.py`, the one parser), else CLAUDE.md's paragraphs."""
    if rules := load_rules(root):
        return [Unit(f"RULE {r.id}", "rule", r.title, r.text) for r in rules]
    paras = [p.strip() for p in (root / "CLAUDE.md").read_text(encoding="utf-8").split("\n\n")] if (root / "CLAUDE.md").is_file() else []
    return [Unit(f"CLAUDE.md ¶{i}", "rule", p.splitlines()[0][:120], p) for i, p in enumerate(paras) if p and not p.startswith("#")]


class Index:
    """BM25 over the units, each score divided by the question's best possible score, so it reads in [0, 1)."""

    def __init__(self, units: list[Unit]):
        self.units = units
        self.docs = [Counter(tokens(u.text if u.title in u.text else u.title + "\n" + u.text)) for u in units]  # a title counts once
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = (sum(self.lengths) / len(self.docs)) if self.docs else 1.0
        n = len(self.docs)
        df = Counter(t for d in self.docs for t in d)
        self.idf = {t: math.log(1 + (n - k + 0.5) / (k + 0.5)) for t, k in df.items()}
        self.unseen = math.log(1 + (n + 0.5) / 0.5)  # a question word no unit uses still weighs in the bound, never 0: at 0
        #                                              the question collapsed onto its one shared word ("best" scored 0.18)

    def _score(self, terms: set[str], doc: Counter, length: int) -> float:
        norm = K1 * (1 - B + B * length / self.avg)
        return sum(self.idf[t] * doc[t] * (K1 + 1) / (doc[t] + norm) for t in terms if doc.get(t))

    def search(self, question: str, top: int = TOP, min_score: float = MIN_SCORE) -> list[tuple[Unit, float]]:
        terms = set(tokens(question))
        bound = sum(self.idf.get(t, self.unseen) * (K1 + 1) for t in terms) or 1.0
        scored = [(u, self._score(terms, d, n) / bound) for u, d, n in zip(self.units, self.docs, self.lengths)]
        return sorted([s for s in scored if s[1] >= min_score], key=lambda s: -s[1])[:top]


def build_index(root: Path) -> Index:
    return Index(decision_units(root) + ruling_units(root) + rule_units(root))


def searched(index: Index) -> str:
    """LOOKUP-1: what a search covered, e.g. "93 decisions, 16 rulings, 24 rules"."""
    counts = Counter(u.kind for u in index.units)
    return ", ".join(f"{counts[k]} {k}s" for k in ("decision", "ruling", "rule"))


def describe(question: str, hits: list[tuple[Unit, float]], index: Index) -> str:
    """The lines a session reads before asking: precedents with ids and scores, or what was searched and found nothing."""
    if not hits:
        return f"[ASK-CHECK] nothing above {MIN_SCORE} for: {question[:120]} (searched {searched(index)})"
    lines = [f"[ASK-CHECK] may already be settled: {question[:120]} (searched {searched(index)})"]
    lines += [f"  {u.id} ({score:.2f}) {u.kind} · {u.title[:110]}" for u, score in hits]
    lines.append("  Read them in full; if one settles it, ask as a confirmation that cites it (ASK-2); the owner still rules.")
    return "\n".join(lines)


__all__ = ["Index", "MIN_SCORE", "Unit", "build_index", "decision_units", "describe", "rule_units", "ruling_units", "searched", "tokens"]
