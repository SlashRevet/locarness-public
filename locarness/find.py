"""D-126: the opt-in hook `find`, where a name is defined, from the vocabulary.

Never from a text search (R-553). The planned measures it builds: MAP-7's read-by-name index (the vocabulary) and MAP-5's
drill-down (a symbol to its `file:line`), under LOOKUP-1.

The owner's class (R-553): a file too big for the prompt is read in parts, and a model's own text search "never gets it
correct because of bad assumptions". The vocabulary (`.locarness/vocabulary.json`, refreshed after every accepted
commit, D-126 point 1; the run's own edited files re-derived at answer time, R-568) knows every definition with its file
and lines; the project's codified decisions (generated shims such as `_decision_graph/decisions/d_###.py`, whose
type-checking imports name the code each decision governs; this repository's and GameCodebase's) tie a name to the decisions
on it. The answer is text code builds (D-085: the model never sees a graph): each definition `file:a-b`, kind, domain,
and the governing decisions as id and head line, at most five, the rest counted by id; a decision's body never enters it
(R-556). A miss says what was searched and the closest names (LOOKUP-1). Bounded by construction: at most MAX_ANSWER
characters. Off unless a plan item names the hook `find`; dark until screened on RustProject (D-126's criterion).
"""
from __future__ import annotations

import difflib
import json
import re
import tomllib
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .actions import Action
from .hooks import Hook, HookContext, register
from .onboard.vocab import Term, refreshed_terms

VOCAB = Path(".locarness") / "vocabulary.json"
DOMAINS = Path(".locarness") / "DOMAINS.toml"
SHIMS = Path("_decision_graph") / "decisions"
MAX_MATCHES = 8  # definitions listed per answer; the rest counted
MAX_DECISIONS = 5  # decisions listed per definition with their head line; the rest by id
HEAD_CHARS = 100  # a decision's head line, cut
MAX_ANSWER = 2000  # characters per answer, whatever the decisions' size (R-556)
SOURCE = (".py", ".rs")  # files a reader knows: listed before docs and assets
DESCRIPTION = ("where a name of the project is defined: each definition's file and lines, its domain and the decisions on "
               "it, from the project's vocabulary (use it for a file too big to read whole, then read_part the lines)")
_FROM = re.compile(r"^\s+from ([\w.]+) import ([\w, ]+)", re.M)
_IMPORT = re.compile(r"^\s+import ([\w.]+)", re.M)


@register("find")
class Find(Hook):
    name = "find"

    def __init__(self, ctx: HookContext, cfg):
        self.ws = ctx.ws
        self.edited = ctx.edited
        self.terms, self.built = load_vocabulary(ctx.root)  # D-221: the project's vocabulary and decisions, not the checkout's
        self.decisions = decision_index(ctx.root)
        self.calls = 0
        self.misses = 0

    def actions(self) -> list[Action]:
        return [Action("find", DESCRIPTION, {"name": "string"})]

    def execute(self, name: str, args: dict) -> str | None:
        if name != "find":
            return None
        self.calls += 1
        answer = find_answer(current_terms(self.ws, self.terms, self.edited()), self.built, self.decisions,
                             str(args.get("name", "")).strip())
        self.misses += answer.startswith("no ")
        return answer

    def report(self) -> dict:
        return {"calls": self.calls, "misses": self.misses}


def load_vocabulary(ws: Path) -> tuple[list[dict], str]:
    """The vocabulary's terms and the date it was written; ([], "") when the project has none. A domain the owner has not
    named yet (`.locarness/DOMAINS.toml` with a state other than `named`) is dropped from every term (R-586): an unnamed
    proposal such as `decisions2` would mislead the reader."""
    path = ws / VOCAB
    if not path.is_file():
        return [], ""
    terms = json.loads(path.read_text(encoding="utf-8"))
    named = named_tags(ws)
    if named is not None:
        terms = [{**t, "domain": t.get("domain") if t.get("domain") in named else None} for t in terms]  # DOMAIN-named: a proposed domain never reaches an answer
    return terms, datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")


def current_terms(ws: Path, terms: list[dict], edited: list[str]) -> list[dict]:
    """The vocabulary's terms with the files the run has edited re-derived from the code as it is now (R-568, R-604):
    MAP-4's refresh at answer time, nothing written; the vocabulary is refreshed for good only after an accepted commit."""
    if not edited:
        return terms
    return [asdict(t) for t in refreshed_terms(ws, [Term(**t) for t in terms], edited)]  # FIND-edited: the run's own edits


def named_tags(ws: Path) -> set[str] | None:
    """The domain tags the owner has named (D-128: a `named` file's groups marked `proposed = true` are not); None without a
    `DOMAINS.toml` (every domain the vocabulary carries is kept)."""
    path = ws / DOMAINS
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError:
        return set()
    if data.get("state") != "named":
        return set()
    return {d["tag"] for d in data.get("domain", []) if d.get("tag") and not d.get("proposed")}


def domains_named(ws: Path) -> bool:
    """True unless the project's domains are an unnamed proposal (`DOMAINS.toml` exists with `state` other than `named`)."""
    path = ws / DOMAINS
    if not path.is_file():
        return True
    m = re.search(r'^state\s*=\s*"([^"]*)"', path.read_text(encoding="utf-8"), re.M)
    return bool(m) and m.group(1) == "named"


def decision_index(ws: Path) -> dict[str, list[tuple[str, str]]]:
    """Dotted code name -> [(decision id, head line)] from the codified decision shims, where the project has them."""
    out: dict[str, list[tuple[str, str]]] = {}
    folder = ws / SHIMS
    for f in sorted(folder.glob("d_*.py")) if folder.is_dir() else []:
        text = f.read_text(errors="replace", encoding="utf-8")
        doc = re.search(r'"""(.*?)(?:"""|\n)', text, re.S)
        head = (doc.group(1).strip() if doc else f.stem).splitlines()[0]
        did = m.group(0) if (m := re.search(r"D-\d+", head)) else f.stem.upper().replace("_", "-")
        head = re.sub(rf"^{re.escape(did)}\s*", "", head)  # the id is listed once, before the head
        targets = [f"{mod}.{n.strip()}" for mod, names in _FROM.findall(text) for n in names.split(",") if n.strip()]
        targets += _IMPORT.findall(text)
        for t in set(targets):
            out.setdefault(t, []).append((did, head))
    return out


def find_answer(terms: list[dict], built: str, decisions: dict[str, list[tuple[str, str]]], name: str) -> str:
    """The answer to `find(name)`: every matching definition, or what was searched and the closest names."""
    if not name:
        return "no name given: find(name) takes a function, type or method name, e.g. `parse_word` or `Severity.label`"
    if not terms:
        return (f"no vocabulary for this project (it was never onboarded), so `{name}` was not searched; read_part by name "
                "searches one file")
    hits = sorted((t for t in terms if _matches(t, name)), key=lambda t: (not t["file"].endswith(SOURCE), t["file"], t.get("start") or 0))
    if not hits:  # FIND-miss: what was searched, and the closest names (LOOKUP-1)
        close = difflib.get_close_matches(name, sorted({t["name"] for t in terms} | {t["name"].rpartition(".")[2] for t in terms}), n=5)
        return (f"no definition named `{name}` among the {len(terms)} terms of the vocabulary (written {built})"
                + (f"; closest: {', '.join(f'`{c}`' for c in close)}" if close else ""))
    lines = [_line(t, decisions) for t in hits[:MAX_MATCHES]]  # FIND-hit: each definition's place, domain and decisions
    if len(hits) > MAX_MATCHES:
        lines.append(f"and {len(hits) - MAX_MATCHES} more definitions of `{name}`")
    return _bounded(f"`{name}` is defined at:\n" + "\n".join(lines))


def _matches(term: dict, name: str) -> bool:
    qual = term["name"]
    return qual == name or qual.rpartition(".")[2] == name or term["address"].endswith("." + name)


def _line(term: dict, decisions: dict[str, list[tuple[str, str]]]) -> str:
    where = f"{term['file']}:{term['start']}-{term['end']}" if term.get("start") and term.get("end") else term["file"]
    out = f"- {term['name']} ({term['kind']}) {where}" + (f", domain {term['domain']}" if term.get("domain") else "")
    found = _governing(term, decisions)
    if found:
        listed = "; ".join(f"{d} {_cut(h)}" for d, h in found[:MAX_DECISIONS])
        rest = found[MAX_DECISIONS:]
        out += f"\n  decisions: {listed}" + (f"; and {len(rest)} more: {', '.join(d for d, _ in rest)}" if rest else "")
    return out


def _governing(term: dict, decisions: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str]]:
    """The decisions whose shims import this definition, then its class, then its module (R-564: the definition's own
    first, so a module-wide decision never pushes them to the id list); each once, by id within its tier."""
    module = term["address"].removeprefix("sym:").removesuffix("." + term["name"])
    top = term["name"].split(".")[0]
    seen: dict[str, str] = {}
    for key in dict.fromkeys((f"{module}.{term['name']}", f"{module}.{top}", module)):  # FIND-order: own, class, module
        for did, head in sorted(decisions.get(key, []), key=lambda x: int(re.sub(r"\D", "", x[0]) or 0)):
            seen.setdefault(did, head)
    return list(seen.items())


def _cut(head: str) -> str:
    return head if len(head) <= HEAD_CHARS else head[:HEAD_CHARS - 1] + "…"


def _bounded(text: str) -> str:
    if len(text) <= MAX_ANSWER:
        return text
    cut = text[:MAX_ANSWER].rsplit("\n", 1)[0]
    return cut + f"\n(answer cut at {MAX_ANSWER} characters; find a qualified name, e.g. `Type.method`, for fewer)"


__all__ = ["DESCRIPTION", "Find", "current_terms", "decision_index", "domains_named", "find_answer", "load_vocabulary"]
