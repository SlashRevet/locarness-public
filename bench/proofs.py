"""PROVE-1 proofs for benchmark items (D-064): one unittest module per item under
bench/<project>/proofs/<item>.py, one test method per stated goal, the goal sentence as the docstring.

Fairness (D-044 c): a proof uses only facts and examples the request states; nothing from a hidden test.
Soundness, checked by `bench.check`: every proof method fails on the item's start state (or it proves
nothing about the item, like ACCEPT-0) and passes on the reference after the item.

Regression proofs (PROVE-1b, D-080): an item's workspace also gets every earlier item's proof file under
tests_regress/, minus the goals a later request overrides (D-082: `supersedes` in items.toml, e.g. E13
makes `&` an operator, so E01's "any other character raises" ends there). `bench.check` proves every
regression set green on its item's start state, so an undeclared supersession is found offline.
"""
from __future__ import annotations

import ast
import shutil
from collections.abc import Iterable
from pathlib import Path

from bench.kit import Item, Project
from locarness.proofs import PROOF_CMD, PROOF_DIR, REGRESS_CMD, REGRESS_DIR, goals_in, parse_statuses
from locarness.proofs import goals as goals_of
from locarness.sandbox import run_in_sandbox


def proof_file(project: Project, item: Item) -> Path | None:
    p = project.root / "proofs" / f"{item.id}.py"
    return p if p.exists() else None


def goals(path: Path) -> list[str]:
    """The goal method names of a proof file, in file order."""
    return [g.name for g in goals_of(path)]


def other_goals(path: Path, keep: Iterable[str]) -> frozenset[str]:
    """D-209: the goals of a proof file that are not in `keep`: what a share of the file leaves out."""
    return frozenset(goals(path)) - frozenset(keep)


def goals_text(path: Path, keep: Iterable[str]) -> str:
    """D-209 (R-769): a slice's share of the item's proof file: only the goals in `keep`, and the imports they do not use dropped
    (a proof file imports at its top the names of every slice, among them one a later slice creates, so a share that kept them
    could not even be imported). Every other line verbatim. The one text of a share: the goals test under tests/ and the `prove`
    hook's copy under tests_proof/ (`install_share`). A share that cuts no goal is the file itself, not pruned: this is where
    the border sits, so whole-item installs and the regression proofs (`install`, D-082's `drop`) are byte-identical to before."""
    text = path.read_text()
    left_out = other_goals(path, keep)
    return prune_imports(_without(text, left_out)) if left_out else text


def prune_imports(text: str) -> str:
    """The module without the top-level imported names that nothing left in it uses. A name is used when any `Name` of the module
    is it: a kept method or a module-level statement (`REF = ErrorValue("#REF!")`). `from __future__` and `import *` stay; a
    statement with some names unused is rewritten with the used ones, with none used it goes; every other line stays verbatim."""
    tree = ast.parse(text)
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    lines = text.splitlines(keepends=True)
    changes: dict[tuple[int, int], str] = {}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)) and not (isinstance(node, ast.ImportFrom) and node.module == "__future__"):
            keep = [a for a in node.names if a.name == "*" or (a.asname or a.name).split(".")[0] in used]
            if len(keep) != len(node.names):
                node.names = keep
                changes[(node.lineno, node.end_lineno or node.lineno)] = ast.unparse(node) + "\n" if keep else ""
    for (first, last), new in sorted(changes.items(), reverse=True):
        lines[first - 1:last] = [new] if new else []
    return "".join(lines)


def install_share(path: Path, ws: Path, keep: Iterable[str], folder: str = PROOF_DIR) -> None:
    """D-209: a slice's share of the proof file (`goals_text`) into the workspace's proof folder, where the `prove` hook reads it."""
    d = ws / folder
    d.mkdir(exist_ok=True)
    (d / "__init__.py").write_text("")
    (d / f"test_{path.stem}.py").write_text(goals_text(path, keep))


def install(path: Path, ws: Path, folder: str = PROOF_DIR, drop: frozenset[str] = frozenset()) -> None:
    """Copy one proof file into the workspace's proof folder (or the regression folder), where the `prove` hook
    reads it; `drop` names goals left out (superseded, D-082)."""
    d = ws / folder
    d.mkdir(exist_ok=True)
    (d / "__init__.py").write_text("")
    text = path.read_text()
    (d / f"test_{path.stem}.py").write_text(_without(text, drop) if drop else text)  # unittest discover only finds test*.py


def _without(text: str, names: frozenset[str]) -> str:
    """The proof file's text with the named test methods removed; every other line stays verbatim."""
    cut: set[int] = set()
    for cls in ast.parse(text).body:
        if isinstance(cls, ast.ClassDef):
            for fn in cls.body:
                if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name in names:
                    first = min([fn.lineno] + [d.lineno for d in fn.decorator_list])
                    cut.update(range(first, (fn.end_lineno or fn.lineno) + 1))
    return "".join(line for i, line in enumerate(text.splitlines(keepends=True), 1) if i not in cut)


def superseded(project: Project, item: Item) -> dict[str, frozenset[str]]:
    """Earlier goals overridden by a request up to and including `item`: proof-file stem -> goal names (D-082)."""
    out: dict[str, set[str]] = {}
    for it in project.items:
        if it.n <= item.n:
            for entry in it.supersedes:
                stem, _, name = entry.partition(":")
                out.setdefault(stem, set()).add(name)
    return {stem: frozenset(names) for stem, names in out.items()}


def install_regression_proofs(project: Project, item: Item, ws: Path) -> list[str]:
    """PROVE-1b (D-080): every earlier item's proof file goes under tests_regress/, minus the goals a request up to
    `item` supersedes (D-082); the `prove` hook runs them as regression proofs. Returns the installed names."""
    gone = superseded(project, item)
    names = []
    for earlier in project.items:
        if earlier.n < item.n and (path := proof_file(project, earlier)) is not None:
            install(path, ws, REGRESS_DIR, drop=gone.get(earlier.id, frozenset()))
            names.append(path.name)
    return names


def results(ws: Path) -> dict[str, str] | None:
    """(method -> status, raw output) after running the proofs; None when nothing ran (import error or nothing discovered)."""
    r = run_in_sandbox(PROOF_CMD, ws, timeout=120)
    found = parse_statuses(r.output)
    return (found, r.output) if found else None


def check_proofs(project: Project, work: Path) -> tuple[int, list[str]]:
    """(number of proof files checked, problems). Empty problems means every proof is sound."""
    problems: list[str] = []
    n = 0
    for item in project.items:
        path = proof_file(project, item)
        if path is None:
            continue
        n += 1
        names = goals(path)
        if not names:
            problems.append(f"{item.id}: proof file has no test methods")
            continue
        ws = work / f"{item.id}-proof"
        project.make_workspace(item, ws)
        install(path, ws)
        before = (results(ws) or ({}, ""))[0]
        for name in names:
            if before.get(name) == "ok":
                problems.append(f"{item.id}: proof {name} passes on the start state, so it proves nothing")
        shutil.rmtree(ws / "sheet")
        project.build_stage(item.n, ws)
        after = results(ws)
        if after is None:
            problems.append(f"{item.id}: no proof ran on the reference (import error or nothing discovered)")
            continue
        statuses, output = after
        for name in names:
            if statuses.get(name) != "ok":
                problems.append(f"{item.id}: proof {name} fails on the reference ({statuses.get(name, 'no result')})\n{output[-1200:]}")
    return n, problems


def check_supersessions(project: Project) -> list[str]:
    """D-082: every `supersedes` entry names a goal of an earlier item's proof file."""
    problems: list[str] = []
    for it in project.items:
        for entry in it.supersedes:
            stem, _, name = entry.partition(":")
            earlier = project.by_id.get(stem)
            path = proof_file(project, earlier) if earlier is not None else None
            if earlier is None or earlier.n >= it.n or path is None:
                problems.append(f"{it.id}: supersedes {entry!r}, which is not an earlier item with a proof file")
            elif name not in goals(path):
                problems.append(f"{it.id}: supersedes {entry!r}, but {stem}'s proof file has no goal {name}")
    return problems


def check_regression_proofs(project: Project, work: Path) -> list[str]:
    """D-082: an item's regression proofs are green on its start state. A red one is an earlier rule a later request
    changed without a `supersedes` entry (or a stage bug); in a run it would refuse `done` on right work."""
    problems: list[str] = []
    for item in project.items:
        ws = work / f"{item.id}-regress"
        project.make_workspace(item, ws)
        if not install_regression_proofs(project, item, ws):
            continue
        statuses = parse_statuses(run_in_sandbox(REGRESS_CMD, ws, timeout=120).output)
        red = [g.name for g in goals_in(ws, REGRESS_DIR) if statuses.get(g.name) != "ok"]
        if red:
            problems.append(f"{item.id}: regression proofs red on the start state (a superseded rule not declared?): {', '.join(red)}")
    return problems


__all__ = ["PROOF_CMD", "PROOF_DIR", "check_proofs", "check_regression_proofs", "check_supersessions", "goals", "install",
           "goals_text", "install_regression_proofs", "install_share", "other_goals", "proof_file", "prune_imports", "results", "superseded"]
