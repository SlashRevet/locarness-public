"""The register of what exists (D-085 step 3): derived from the code and the decision shims, never hand-written.

What a session must not lose sight of: the moment hooks that are registered, the run-config flags with their
defaults (dark mechanisms are flags that default off), the bench options, each decision's state, and the id
vocabulary the project cites (anchors). On 2026-10-07 the session answered about cross-file changes without
knowing the contract hook existed dark since D-068; this is the text the SessionStart hook injects so that
cannot recur. Everything here is read from files; nothing is remembered.
"""
from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .decision_graph import SHIM_DIR

_DREF = re.compile(r"\bD-\d{3}\b")
_STATE = re.compile(r'^STATE = "(\w+)"', re.M)
_SHIM_TITLE = re.compile(r'^"""(D-\d{3}) \((\d{4}-\d{2}-\d{2})\) · (.*)"""$', re.M)
_ANCHOR = re.compile(r"\b(PRIN-\d+|MAP-\d+)\b")


@dataclass(frozen=True)
class HookEntry:
    name: str
    module: str
    summary: str  # the module docstring's first line
    decisions: tuple[str, ...]


@dataclass(frozen=True)
class Flag:
    name: str
    default: str
    comment: str
    decisions: tuple[str, ...]


def hooks_registered(root: Path) -> list[HookEntry]:
    """Every class decorated `@register("name")` under locarness/ (read from the AST, so a regex in a docstring or a
    string is never mistaken for a hook), with its module's first docstring line and the decisions it cites."""
    out = []
    for py in sorted((root / "locarness").glob("*.py")):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        doc = ast.get_docstring(tree) or ""
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                for dec in node.decorator_list:
                    if (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name) and dec.func.id == "register"
                            and dec.args and isinstance(dec.args[0], ast.Constant)):
                        out.append(HookEntry(str(dec.args[0].value), py.stem, doc.splitlines()[0] if doc else "",
                                             tuple(sorted(set(_DREF.findall(doc))))))
    return out


def config_flags(root: Path, module: str = "locarness/run_types.py", cls: str = "RunConfig") -> list[Flag]:
    """The dataclass's fields with their defaults and the comment on the same line (where the decision and the
    'dark' / 'default since' words live)."""
    source = (root / module).read_text(encoding="utf-8")
    lines = source.splitlines()
    tree = ast.parse(source)
    out = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == cls:
            for item in node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    line = lines[item.lineno - 1]
                    comment = line.split("#", 1)[1].strip() if "#" in line else ""
                    default = ast.unparse(item.value) if item.value is not None else ""
                    out.append(Flag(item.target.id, default, comment, tuple(sorted(set(_DREF.findall(comment))))))
    return out


def decision_states(root: Path) -> dict[str, tuple[str, str, str]]:
    """D-### -> (state, date, title) from the committed shims; empty when the shims are not built."""
    out = {}
    for shim in sorted((root / SHIM_DIR / "decisions").glob("d_*.py")) if (root / SHIM_DIR / "decisions").is_dir() else []:
        text = shim.read_text(encoding="utf-8")
        head, state = _SHIM_TITLE.search(text), _STATE.search(text)
        if head and state:
            out[head.group(1)] = (state.group(1), head.group(2), head.group(3))
    return out


def anchors(root: Path) -> dict[str, list[str]]:
    """The id vocabulary a session may cite: principle and map ids from PLAN.md, benchmark items from items.toml."""
    plan = (root / "docs" / "PLAN.md").read_text(encoding="utf-8") if (root / "docs" / "PLAN.md").is_file() else ""
    items = (root / "bench" / "spreadsheet" / "items.toml").read_text(encoding="utf-8") if (root / "bench" / "spreadsheet" / "items.toml").is_file() else ""
    found = sorted(set(_ANCHOR.findall(plan)), key=lambda a: (a.split("-")[0], int(a.split("-")[1])))
    return {"PRIN": [a for a in found if a.startswith("PRIN")], "MAP": [a for a in found if a.startswith("MAP")],
            "items": sorted(set(re.findall(r'^id = "(E\d{2})"', items, re.M)))}


_PLAN_ID = re.compile(r"\*\*([A-Z]{2,}-\d+[a-z]?)\b([^*\n]*)\*\*")
_RANK = {"adopted": 5, "measured": 4, "live": 3, "dark": 2, "withdrawn": 1}  # live (R-045): on, not measured


_SELF = {"register.py", "governing.py", "decision_graph.py"}  # the context mechanism talks about the plan; it does not read itself


# the citation form a built mechanism uses: the id, then its decision in parentheses ("BREAK-1 (D-051): ...")
_CITED = re.compile(r"\b([A-Z]{2,}-\d+[a-z]?) \(D-\d{3}")


def _docstrings(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return []
    return [ast.get_docstring(n) or "" for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]


def _cited_in_code(root: Path) -> str:
    """Every docstring of the library and the bench, joined: a built mechanism cites its id in a docstring
    ("VIEW-1 (D-072): the file view ...", "GREEN-1 (D-086): ..."). In tests/ and spikes/ only the citation form
    `ID (D-###` counts (R-049): BREAK-1 lives in tests/ and NAIVE-1 in spikes/, but a passing mention there
    ("TEST-2 is the next step") is not a build. Tools are not evidence."""
    parts = []
    for r in ("locarness", "bench"):
        for py in sorted((root / r).rglob("*.py")) if (root / r).is_dir() else []:
            if "__pycache__" in py.parts or "spreadsheet" in py.parts or py.name in _SELF:
                continue
            parts += _docstrings(py)
    for r in ("tests", "spikes"):
        for py in sorted((root / r).rglob("*.py")) if (root / r).is_dir() else []:
            if "__pycache__" not in py.parts:
                parts += [m.group(1) for doc in _docstrings(py) for m in _CITED.finditer(doc)]
    return "\n".join(parts)


# a head's "checked against …" / "checked: …" clause, up to its closing parenthesis: ids it checked, not ids it builds (R-074)
_CHECKED = re.compile(r"\bchecked\b(?: against)?[^)]*", re.I)


def _ruled_heads(log: str) -> dict[str, str]:
    """{head line without its "checked against" clause: state} for every ruled decision."""
    heads = {}
    for entry in re.split(r"(?=^\*\*D-\d{3}\*\* · )", log, flags=re.M):
        m = re.search(r"\*State:\*\s*(\w+)", entry)
        if m and entry.startswith("**D-") and m.group(1).lower() != "draft":  # a draft is not ruled (R-001, R-074)
            heads[_CHECKED.sub("", entry.splitlines()[0])] = m.group(1).lower()
    return heads


def planned_measures(root: Path) -> list[tuple[str, str, str]]:
    """(id, title, state) for every bold item id in PLAN.md (D-087). "withdrawn" when the plan line says not adopted or
    closed; otherwise the `*State:*` of a decision whose head names the id (not a draft, not inside its "checked against"
    clause, R-074); otherwise "built" when the code cites the id
    (every built mechanism does, in a docstring); otherwise "planned": designed, decided, not built. Derived, never listed."""
    plan = (root / "docs" / "PLAN.md").read_text(encoding="utf-8") if (root / "docs" / "PLAN.md").is_file() else ""
    log = (root / "docs" / "DECISIONS.md").read_text(encoding="utf-8") if (root / "docs" / "DECISIONS.md").is_file() else ""
    heads = _ruled_heads(log)
    code = _cited_in_code(root)
    out, seen = [], set()
    spans = [(pid, span) for span in re.findall(r"\*\*([^*\n]+)\*\*", plan) for pid in re.findall(r"\b([A-Z]{2,}-\d+[a-z]?)\b", span)
             if re.match(r"[A-Z]{2,}-\d", span)]  # a bold span that opens with an id names every id in it (`**MAP-7 VOCAB-1 …**`)
    for pid, span in spans:
        title = re.sub(r"^(?:[A-Z]{2,}-\d+[a-z]?\s*)+", "", span).strip(" :·.")
        if pid in seen or pid.startswith(("PRIN-", "D-")):
            continue
        seen.add(pid)
        low = title.lower()
        marked = [s for head, s in heads.items() if re.search(rf"\b{re.escape(pid)}\b", head)]
        if "not adopted" in low or "closed" in low:
            state = "withdrawn"
        elif marked:
            state = max(marked, key=lambda s: _RANK.get(s, 0))
        else:
            state = "built" if re.search(rf"\b{re.escape(pid)}\b", code) else "planned"
        out.append((pid, title[:70], state))
    return out


def false_marks(root: Path) -> list[tuple[str, str, list[str]]]:
    """R-102, R-120: (id, state, decisions) for every planned measure that a ruled decision's head gives a state although
    no code cites it, i.e. a head naming a measure it does not build (D-098's head named STAMP-1, which then read "live"
    while unbuilt). A withdrawn measure is not a false mark: the plan line says so itself."""
    log = (root / "docs" / "DECISIONS.md").read_text(encoding="utf-8") if (root / "docs" / "DECISIONS.md").is_file() else ""
    heads, code, out = _ruled_heads(log), _cited_in_code(root), []
    for pid, _, state in planned_measures(root):
        named = lambda text: re.search(rf"\b{re.escape(pid)}\b", text)  # noqa: E731
        if state in ("planned", "built", "withdrawn") or named(code):
            continue
        out.append((pid, state, [h.split(" · ")[0].strip("*") for h in heads if named(h)]))
    return out


def planned_line(root: Path) -> str:
    """One line naming the planned, unbuilt measures (D-087): what a session must check before adding a mechanism."""
    measures = planned_measures(root)
    named, untouched = planned_names(measures, _newest_mention(root, [p for p, _, s in measures if s == "planned"]))
    rest = "; untouched phases: " + ", ".join(f"{fam} ({n})" for fam, n in untouched) if untouched else ""
    return (f"[PLANNED, NOT BUILT] {', '.join(named)}{rest}. Before adding a mechanism for a failure class, name the planned "
            "measure it replaces or say none (D-087; a 'none' lists what was checked, from planned_measures, never from this "
            "line): build the planned one, dark and screened on its item, never a narrower patch beside it.")


def planned_names(measures: list[tuple[str, str, str]], newest: dict[str, int]) -> tuple[list[str], list[tuple[str, int]]]:
    """Which planned ids a session is told by name, and which are only counted. A planned id is named, uncapped, when its
    family (the id's prefix, LOOP in LOOP-3) has a member that is built, adopted, dark or measured, or when a decision
    mentions it (`newest` > 0, VOCAB-1 since D-072); the most recently decided-about first. The rest, planned ids of
    families nobody has touched or discussed, are counted per family. A cap hid LOOP-3 behind "+64 more" until D-090 was
    built beside it (D-087's own class, 2026-10-08)."""
    touched = {pid.split("-")[0] for pid, _, s in measures if s not in ("planned", "withdrawn")}
    planned = [pid for pid, _, s in measures if s == "planned"]
    def tell(p: str) -> bool:
        return p.split("-")[0] in touched or newest.get(p, 0) > 0
    named = sorted((p for p in planned if tell(p)), key=lambda p: (-newest.get(p, 0), p))
    counts = Counter(p.split("-")[0] for p in planned if not tell(p))
    return named, sorted(counts.items())


def _newest_mention(root: Path, ids: list[str]) -> dict[str, int]:
    """id -> the number of the newest decision whose text mentions it (0 when none does)."""
    log = (root / "docs" / "DECISIONS.md").read_text(encoding="utf-8") if (root / "docs" / "DECISIONS.md").is_file() else ""
    entries = [(int(e[4:7]), e) for e in re.split(r"(?=^\*\*D-\d{3}\*\* · )", log, flags=re.M) if e.startswith("**D-")]
    return {pid: max((n for n, e in entries if re.search(rf"\b{re.escape(pid)}\b", e)), default=0) for pid in ids}


FLAG_COMMENT_WIDTH = 70  # R-632: a flag's comment in the register, cut; the whole comment stays on the field's line in code


def _flag_line(f: Flag) -> str:
    """One flag as `name = default  # comment`, the comment cut to FLAG_COMMENT_WIDTH so the register stays bounded by
    construction however many flags exist (R-632); its decision ids lead the comment, so they survive the cut."""
    comment = f.comment if len(f.comment) <= FLAG_COMMENT_WIDTH else f.comment[:FLAG_COMMENT_WIDTH - 1].rstrip() + "…"  # REGISTER-cut
    return f"  {f.name} = {f.default}" + (f"  # {comment}" if comment else "")


def render_register(root: Path) -> str:
    """The text the SessionStart hook injects: hooks, flags, states, anchors; bounded by what exists."""
    states = decision_states(root)
    hook_lines = [f"  {h.name} ({h.module}.py): {h.summary}" + (f" [{', '.join(h.decisions)}]" if h.decisions else "")
                  for h in hooks_registered(root)]
    flag_lines = [_flag_line(f) for f in config_flags(root)]
    bench_lines = [_flag_line(f) for f in config_flags(root, "bench/runner.py", "BenchOptions")]
    by_state: dict[str, list[str]] = {}
    for did, (state, _, _) in states.items():
        by_state.setdefault(state, []).append(did)
    state_lines = [f"  {state}: {', '.join(ids)}" for state, ids in sorted(by_state.items()) if state != "unmarked"]
    anc = anchors(root)
    newest = max(states) if states else "(no shims)"
    return "\n".join([
        f"REGISTER of what exists (derived by code, D-085; {len(states)} decisions, newest {newest}):",
        "Moment hooks (opt-in by name unless a decision says default):", *hook_lines,
        "RunConfig flags (a mechanism that defaults off is dark; the comment names its decision):", *flag_lines,
        "BenchOptions:", *bench_lines,
        "Decision states (from `*State:*` markers; unmarked ones are not listed):", *(state_lines or ["  (none marked)"]),
        planned_line(root),
        "Anchors you may cite (PRIN-3): " + ", ".join(anc["PRIN"] + anc["MAP"]) + "; items " + ", ".join(anc["items"]),
        "Lookups: `graphify explain \"D_083\"` (a decision node), `uv run python tools/decision_graph.py check`, docs/RULE_MOMENTS.md.",
    ])


__all__ = ["FLAG_COMMENT_WIDTH", "Flag", "HookEntry", "anchors", "config_flags", "decision_states", "false_marks", "hooks_registered", "planned_line", "planned_measures",
           "render_register"]
