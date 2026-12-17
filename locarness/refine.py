"""REFINE-1, the request extender (R-157, R-159, R-175): facts about the project gathered by code, one fresh model call that
returns the request with what it leaves open, and code's checks on that answer.

The facts are what code can read without a model: the project's conventions (its spec), every public definition's header
line and docstring first sentence, and the test files' test names. The model may only point at them; a fact whose source
or backticked names do not hold in the workspace is moved to the assumptions (PRIN-11: verify, never trust). The owner's
words are kept verbatim (SIM-1). Read only; the call itself is the caller's (a `ChatModel`).
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

FACT_BUDGET_CHARS = 6000  # 2,000 tokens at OUT-1's 3.0 chars per token (R-175)
MAX_TOKENS = 2048
_REQUEST_WORD = re.compile(r"[a-z]{3,}")
_TICKED = re.compile(r"`([A-Za-z_][\w.]*)`")

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["request", "facts", "readings", "assumptions", "questions"],
    "properties": {
        "request": {"type": "string"},
        "facts": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["text", "source"],
            "properties": {"text": {"type": "string"}, "source": {"type": "string"}}}},
        "readings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["meaning", "based_on"],
            "properties": {"meaning": {"type": "string"}, "based_on": {"type": "array", "items": {"type": "integer"}}}}},
        "assumptions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["text"],
            "properties": {"text": {"type": "string"}}}},
        "questions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["text", "options"],
            "properties": {"text": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}}}}},
    },
}

SYSTEM = """You prepare a short request for a code change in a repository so that it can be worked on precisely.
You are given the request and facts about the repository, each with its source. You do not write code.

Reply with one JSON object:
- "request": the request exactly as given, word for word.
- "facts": what in the repository the change must fit, each with "source", the file it comes from. Use only the given
  facts; put names of functions, classes and files in backticks.
- "readings": what the request can mean here, one entry per meaning, with "based_on", the numbers of the facts it rests on.
- "assumptions": what the change needs that the facts do not settle: your best guess for each, stated plainly.
- "questions": what only the person asking can decide, each with its options."""


@dataclass(frozen=True)
class Fact:
    source: str
    text: str


def _first_sentence(doc: str | None) -> str:
    text = " ".join((doc or "").split())
    return text.split(". ")[0].rstrip(".") if text else ""


def _definitions(node: ast.AST, prefix: str = "") -> list[str]:
    """Header lines of a module's or class's public definitions, each with its docstring's first sentence."""
    out = []
    for child in getattr(node, "body", []):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and not child.name.startswith("_"):
            ret = f" -> {ast.unparse(child.returns)}" if child.returns is not None else ""
            line = f"def {prefix}{child.name}({ast.unparse(child.args)}){ret}"
        elif isinstance(child, ast.ClassDef) and not child.name.startswith("_"):
            bases = f"({', '.join(ast.unparse(b) for b in child.bases)})" if child.bases else ""
            line = f"class {child.name}{bases}"
            out += [f"{line}: {_first_sentence(ast.get_docstring(child))}".rstrip(": ")]
            out += _definitions(child, f"{child.name}.")
            continue
        else:
            continue
        out.append(f"{line}: {_first_sentence(ast.get_docstring(child))}".rstrip(": "))
    return out


def code_facts(ws: Path, package: str) -> list[Fact]:
    """One fact per module of the package (its docstring and public definitions) and per test file (its test names)."""
    facts = []
    for path in sorted((ws / package).rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        lines = [_first_sentence(ast.get_docstring(tree))] + _definitions(tree)
        if any(lines):
            facts.append(Fact(path.relative_to(ws).as_posix(), "\n".join(x for x in lines if x)))
    for path in sorted((ws / "tests").glob("test_*.py")):
        names = re.findall(r"^\s*def (test_\w+)", path.read_text(encoding="utf-8"), re.M)
        if names:
            facts.append(Fact(path.relative_to(ws).as_posix(), "tests: " + ", ".join(names)))
    return facts


def _words(text: str) -> set[str]:
    return {w.rstrip("s") for w in _REQUEST_WORD.findall(text.lower().replace("_", " "))}


def fact_sheet(ws: Path, package: str, spec: str, request: str, budget: int = FACT_BUDGET_CHARS) -> list[Fact]:
    """The spec first, then the code facts sharing a word with the request, then the rest, cut whole at the budget."""
    want = _words(request)
    facts = code_facts(ws, package)
    ranked = sorted(facts, key=lambda f: -len(want & _words(f.source + " " + f.text)))
    out, used = [Fact("SPEC.md", spec.strip())], len(spec)
    for f in ranked:
        if used + len(f.text) > budget:
            continue
        out.append(f)
        used += len(f.text)
    return out


def messages(request: str, facts: list[Fact]) -> list[dict]:
    sheet = "\n\n".join(f"[{i}] {f.source}\n{f.text}" for i, f in enumerate(facts, 1)) or "(none)"
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Request: {request}\n\nFacts:\n{sheet}"}]


def check(answer: dict, request: str, ws: Path, given: dict[str, str] | None = None) -> tuple[dict, list[str]]:
    """The answer with every fact that does not hold moved to the assumptions, and the problems found (R-175). `given`
    holds sources that are not workspace files (the spec), by name."""
    problems = [] if answer.get("request") == request else ["the request was not kept verbatim"]
    kept, moved = [], []
    for fact in answer.get("facts", []):
        source = fact.get("source", "")
        path = ws / source
        text = (given or {}).get(source) or (path.read_text(encoding="utf-8") if source and path.is_file() else None)
        names = [n.split(".")[-1] for n in _TICKED.findall(fact.get("text", ""))]
        if text is not None and all(n in text for n in names):
            kept.append(fact)
        else:
            moved.append({"text": fact.get("text", "") + f" (stated as a fact from {fact.get('source', '')!r}; not found there)"})
    if moved:
        problems.append(f"{len(moved)} facts did not hold and became assumptions")
    return {**answer, "facts": kept, "assumptions": answer.get("assumptions", []) + moved}, problems
