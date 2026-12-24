"""D-203: the slicer's first form. Code cuts an item into slices from its goals and its start state, no model call.

The four steps of the decision, each a function here:
1. goals to files: a goal (a proof method) is read with `ast`; the names it calls resolve to the files defining them
   (`minimap.definitions`, the same name-to-file table MAP-9 builds; the `find` hook's vocabulary is a file a benchmark
   workspace does not have);
2. slices: goals whose files overlap are one slice, and a goal overlapping no other joins the slice it imports from (R-709);
   slices are ordered by the import graph;
3. kept contracts: a public function defined outside every slice's write roots and called from inside this one's;
4. the path: where a checked value is made (`contracts.construction_sites`), stated as a code fact and nothing more.

The reach of a goal is the files defining the names it calls directly. "What it evaluates through" (D-203 step 1's
parenthesis) is not followed: one level would pull `refs.py` into a write root and lose the contract it should keep.
Setup methods (`setUp`) are not goals and are not read. The slice's request is its write roots and its goals' own
sentences; the slice's acceptance test is not written (R-706). Library only: nothing is printed or written here.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, replace
from pathlib import Path

from .contracts import Param, caller_files, constructors, construction_sites, public_signatures
from .minimap import definitions, map_line
from .proofs import goals as proof_goals
from .workspace import files_under, read_text


@dataclass(frozen=True)
class GoalReach:
    name: str
    sentence: str
    files: frozenset[str]  # project files defining the names the goal calls
    calls: frozenset[str]  # every name the goal calls (`f(...)`, `x.f(...)`)
    literals: frozenset[str]  # string constants in the goal's body, its docstring left out
    unresolved: tuple[tuple[str, str], ...]  # (name, module): called, imported from the project, defined nowhere in the start state
    signal: bool = False  # D-207 (c): the goal names its own change: an unresolved name, or a class built with arguments it does not take


@dataclass(frozen=True)
class Kept:
    name: str
    file: str
    line: str  # `map_line` plus the return arity when it is known


@dataclass(frozen=True)
class SliceSpec:
    id: str
    title: str
    goals: tuple[str, ...]
    sentences: tuple[str, ...]
    write_roots: tuple[str, ...]
    kept: tuple[Kept, ...]
    paths: tuple[str, ...]  # path lines, one per construction site of a checked value
    signal: bool = False  # D-208: any of the slice's goals carries a change signal (D-207 (c))


@dataclass(frozen=True)
class Split:
    parent: str
    slices: tuple[SliceSpec, ...]
    unresolved: tuple[tuple[str, str, str], ...]  # (goal, name, module)
    notes: tuple[str, ...]  # what the code could not decide (an import cycle between slices)


# -- 1. goals to files --------------------------------------------------------------------------------
def goal_reaches(ws: Path, proof: Path, roots: list[str]) -> list[GoalReach]:
    """Each goal of the proof file, in file order, with the project files its called names are defined in. D-207: a class the
    goal builds only the way its constructor already allows reaches nothing (a); a name the proof imports from a project module
    and the start state lacks reaches that module's file (b); either misfit marks the goal as carrying a change signal (c)."""
    tree = ast.parse(proof.read_text(encoding="utf-8"), filename=str(proof))
    defs = definitions(ws, roots)
    imported = _project_imports(tree, {Path(r).name for r in roots})
    takes = class_constructors(ws, roots)
    sentences = {g.name: g.sentence for g in proof_goals(proof)}
    out = []
    for fn in _goal_functions(tree, set(sentences)):
        calls = _called(fn)
        unresolved = tuple(sorted((c, imported[c]) for c in calls if c in imported and c not in defs))
        fitting, misfit = _constructions_judged(fn, takes)
        files = frozenset(f for c in calls - fitting for f in defs.get(c, ())) | frozenset(_module_file(ws, m) for _, m in unresolved)
        out.append(GoalReach(fn.name, sentences[fn.name], files, frozenset(calls), frozenset(_literals(fn)), unresolved, bool(unresolved or misfit)))
    return out


def class_constructors(ws: Path, roots: list[str]) -> dict[str, tuple[Param, ...]]:
    """Class name -> what its constructor takes, for the project classes defined once (a name defined twice is not judged)."""
    found: dict[str, list[tuple[Param, ...]]] = {}
    for p in files_under(ws, roots):
        if p.suffix == ".py" and (source := read_text(p)) is not None:
            for name, params in constructors(source).items():
                found.setdefault(name, []).append(params)
    return {name: ps[0] for name, ps in found.items() if len(ps) == 1}


def _constructions_judged(fn: ast.FunctionDef, takes: dict[str, tuple[Param, ...]]) -> tuple[set[str], bool]:
    """(the classes the goal builds only with arguments their constructor takes, whether it builds one with arguments it does not).
    The arguments counted are the positional plus the keyword ones; a class built with `*args` or `**kwargs` anywhere in the
    goal is not judged: its file is reached as before and it is no signal."""
    counts: dict[str, list[int | None]] = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and (name := _callee(node)) in takes:
            starred = any(isinstance(a, ast.Starred) for a in node.args) or any(k.arg is None for k in node.keywords)
            counts.setdefault(name, []).append(None if starred else len(node.args) + len(node.keywords))
    judged = {c: ns for c, ns in counts.items() if None not in ns}
    fits = {c: all(_takes_count(takes[c], n) for n in ns) for c, ns in judged.items()}
    return {c for c, ok in fits.items() if ok}, not all(fits.values())


def _callee(call: ast.Call) -> str | None:
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def _takes_count(params: tuple[Param, ...], n: int) -> bool:
    """n arguments lie between the required and the total number of parameters (any number above, with `*args` or `**kwargs`)."""
    required = sum(1 for p in params if not p.has_default)
    open_ended = any(p.kind in ("vararg", "kwarg") for p in params)
    return required <= n and (open_ended or n <= len(params))


def _module_file(ws: Path, module: str) -> str:
    """D-207 (b): the file of a project module, `sheet.ast` -> `sheet/ast.py`, whether or not it exists yet; a package
    that exists as a folder is its `__init__.py`."""
    path = module.replace(".", "/")
    return f"{path}/__init__.py" if (ws / path).is_dir() else f"{path}.py"


def _goal_functions(tree: ast.Module, names: set[str]) -> list[ast.FunctionDef]:
    return [fn for cls in tree.body if isinstance(cls, ast.ClassDef) for fn in cls.body
            if isinstance(fn, ast.FunctionDef) and fn.name in names]


def _project_imports(tree: ast.Module, packages: set[str]) -> dict[str, str]:
    """name -> module for every `from <package>.<module> import name` of the proof file."""
    return {a.asname or a.name: node.module for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in packages for a in node.names}


def _called(fn: ast.FunctionDef) -> set[str]:
    out = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name):
                out.add(f.id)
            elif isinstance(f, ast.Attribute):
                out.add(f.attr)
    return out


def _literals(fn: ast.FunctionDef) -> set[str]:
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    return {n.value for stmt in body for n in ast.walk(stmt) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


# -- 2. slices ----------------------------------------------------------------------------------------
def group_goals(reaches: list[GoalReach], graph: dict[str, set[str]]) -> tuple[list[list[GoalReach]], list[str]]:
    """Slice formation. Goals whose files overlap, directly or through a third goal, form one slice; a goal reaching no file is a
    slice of its own. Then R-709: a goal whose files overlap no other goal's joins the slice whose files it imports from (see
    `_join_lone_goals`). Groups and the goals in them keep the proof file's order; the notes say where a choice was needed."""
    groups: list[list[GoalReach]] = []
    for r in reaches:
        hit = [g for g in groups if r.files & _files_of(g)]
        merged = [r] + [x for g in hit for x in g]
        groups = [g for g in groups if g not in hit] + [sorted(merged, key=reaches.index)]
    return _join_lone_goals(sorted(groups, key=lambda g: reaches.index(g[0])), graph, reaches)


def _join_lone_goals(groups: list[list[GoalReach]], graph: dict[str, set[str]], reaches: list[GoalReach]) -> tuple[list[list[GoalReach]], list[str]]:
    """R-709 (amending D-203 steps 1 and 2): a lone goal (one that reaches files and shares none) joins the slice it imports the
    most files from. Imports from none: it stays a slice of its own. Imports from several: the slice it imports the most files
    from, a tie to the earlier slice (first goal in the proof file); that is an open choice and the note names it. A slice a
    lone goal joined can be joined in turn, so a chain of lone goals ends as one slice."""
    root = list(range(len(groups)))

    def find(i: int) -> int:
        while root[i] != i:
            i = root[i]
        return i

    notes: list[str] = []
    for i, g in enumerate(groups):
        if len(g) != 1 or not g[0].files or g[0].signal:  # D-207 (c): a goal that names its own change stays a slice of its own
            continue
        imported = set().union(*(graph.get(f, set()) for f in g[0].files)) - g[0].files
        counts = {j: len(imported & _files_of(other)) for j, other in enumerate(groups) if j != i and find(j) != find(i)}
        counts = {j: n for j, n in counts.items() if n}
        if counts:
            target = min(counts, key=lambda j: (-counts[j], j))
            if len(counts) > 1:
                notes.append(f"{g[0].name} imports from {len(counts)} slices; joined the one with the most imported files, a tie to the earlier")
            root[find(i)] = find(target)
    merged: dict[int, list[GoalReach]] = {}
    for i, g in enumerate(groups):
        merged.setdefault(find(i), []).extend(g)
    return sorted((sorted(g, key=reaches.index) for g in merged.values()), key=lambda g: reaches.index(g[0])), notes


def _files_of(group: list[GoalReach]) -> frozenset[str]:
    return frozenset(f for r in group for f in r.files)


def import_graph(ws: Path, roots: list[str]) -> dict[str, set[str]]:
    """file -> the project files it imports (`from .x import y`, `from . import x`, `from pkg.x import y`), by `ast`."""
    files = {p.relative_to(ws).as_posix() for p in files_under(ws, roots) if p.suffix == ".py"}
    graph: dict[str, set[str]] = {}
    for rel in sorted(files):
        tree = _parse(read_text(ws / rel))
        graph[rel] = {t for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for t in _targets(rel, node, files)}
    return graph


def _parse(source: str | None) -> ast.Module:
    try:
        return ast.parse(source or "")
    except SyntaxError:
        return ast.Module(body=[], type_ignores=[])


def _targets(rel: str, node: ast.ImportFrom, files: set[str]) -> set[str]:
    base = Path(rel).parent
    for _ in range(max(node.level - 1, 0)):
        base = base.parent
    module = Path(*node.module.split(".")) if node.module else Path()
    folder = base / module if node.level else module
    found = {str(folder.with_suffix(".py"))} | {str(folder / a.name) + ".py" for a in node.names}
    return (found & files) - {rel}


def order_slices(groups: list[list[GoalReach]], graph: dict[str, set[str]]) -> tuple[list[list[GoalReach]], bool]:
    """A slice whose files import another's files comes after it. Among the slices ready at once the earlier goal goes first.
    Slices that import each other cannot be ordered: they follow in goal order and the flag says so."""
    files = [_files_of(g) for g in groups]
    before = [{j for j in range(len(groups)) if j != i and any(graph.get(f, set()) & files[j] for f in files[i])} for i in range(len(groups))]
    order: list[int] = []
    cyclic = False
    while len(order) < len(groups):
        ready = [i for i in range(len(groups)) if i not in order and before[i] <= set(order)]
        if not ready:
            cyclic, ready = True, [i for i in range(len(groups)) if i not in order]
        order.append(ready[0])
    return [groups[i] for i in order], cyclic


# -- 3. kept contracts --------------------------------------------------------------------------------
def kept_contracts(ws: Path, roots: list[str], slice_files: frozenset[str], all_files: frozenset[str]) -> list[Kept]:
    """Public top-level functions defined in a project file outside every slice's write roots and called from this slice's
    files; most-called inside the slice first. The line is MAP-9's own plus the return arity when the body shows it."""
    out: list[tuple[int, Kept]] = []
    for p in files_under(ws, roots):
        rel = p.relative_to(ws).as_posix()
        if p.suffix != ".py" or rel in all_files or (source := read_text(p)) is None:
            continue
        for name, sig in public_signatures(source).items():
            inside = sum(n for f, n in caller_files(ws, name, exclude=set()) if f in slice_files) if sig.kind == "function" else 0
            if inside:
                tail = f" · returns {sig.arity} values; keep it" if sig.arity else ""
                out.append((inside, Kept(name, rel, map_line(ws, name, {rel}) + tail)))
    return [k for _, k in sorted(out, key=lambda t: (-t[0], t[1].name))]


# -- 4. the path --------------------------------------------------------------------------------------
def project_classes(ws: Path, roots: list[str]) -> set[str]:
    return {name for p in files_under(ws, roots) if p.suffix == ".py" and (src := read_text(p)) is not None
            for name, sig in public_signatures(src).items() if sig.kind == "class"}


def path_lines(ws: Path, slice_files: frozenset[str], goals: list[GoalReach], classes: set[str]) -> list[str]:
    """One line per place in the slice's files that makes a value its goals check: a project class the goals call, or a project
    class made with a string one of the goals states (`Token("REF", …)`). Code facts only; what they imply is the model's."""
    called = set().union(*(g.calls for g in goals)) & classes if goals else set()
    literals = set().union(*(g.literals for g in goals)) if goals else set()
    wanted = [(c, None) for c in sorted(called)] + [(c, lit) for c in sorted(classes - called) for lit in sorted(literals)]
    out = []
    for rel in sorted(slice_files):
        source = read_text(ws / rel) or ""
        for name, literal in wanted:
            for site in construction_sites(source, name, literal):
                out.append((rel, site.line, path_line(name, literal, rel, site.line, site.guards)))
    return [text for _, _, text in sorted(out, key=lambda t: t[:2])]


def path_line(name: str, literal: str | None, rel: str, line: int, guards: tuple[str, ...]) -> str:
    label = f'{name}("{literal}")' if literal is not None else name
    under = "only under " + ", ".join(f"`{g}`" for g in guards) if guards else "under no enclosing `if`"
    return f"{label} values are made at {rel}:{line}, {under}."


# -- the split ----------------------------------------------------------------------------------------
def plan_split(ws: Path, proof: Path, parent_id: str, parent_title: str, roots: list[str]) -> Split:
    """The code slicer: the item's goals and start state in, the ordered slices out (D-203 steps 1 to 4)."""
    reaches = goal_reaches(ws, proof, roots)
    graph = import_graph(ws, roots)
    grouped, joined = group_goals(reaches, graph)
    groups, cyclic = order_slices(grouped, graph)
    all_files = frozenset().union(*(_files_of(g) for g in groups)) if groups else frozenset()
    classes = project_classes(ws, roots)
    slices = tuple(_slice(ws, roots, parent_id, parent_title, i, g, all_files, classes) for i, g in enumerate(groups))
    unresolved = tuple((r.name, n, m) for r in reaches for n, m in r.unresolved)
    return Split(parent_id, slices, unresolved, (*joined, *(("slices import each other; ordered by goal",) if cyclic else ())))


def _slice(ws: Path, roots: list[str], parent_id: str, parent_title: str, i: int, group: list[GoalReach],
           all_files: frozenset[str], classes: set[str]) -> SliceSpec:
    files = _files_of(group)
    return SliceSpec(f"{parent_id}{chr(ord('a') + i)}", f"{parent_title}: {', '.join(sorted(files)) or 'no file reached'}",
                     tuple(g.name for g in group), tuple(g.sentence for g in group), tuple(sorted(files)),
                     tuple(kept_contracts(ws, roots, files, all_files)), tuple(path_lines(ws, files, group, classes)),
                     any(g.signal for g in group))


def split_with_roots(ws: Path, proof: Path, split: Split, final: dict[str, tuple[str, ...]], parent_title: str, roots: list[str]) -> Split:
    """D-208 part 4: the split with each slice's write roots given (slice id -> files), its title, kept contracts and path lines
    computed from those roots, not from the files the goals reached: a contract is a function outside EVERY slice's final
    roots, and a path line is a construction site inside this slice's. Goals, sentences, ids and signals are the split's own."""
    reaches = {r.name: r for r in goal_reaches(ws, proof, roots)}
    all_files = frozenset().union(*(frozenset(v) for v in final.values())) if final else frozenset()
    classes = project_classes(ws, roots)
    out = []
    for s in split.slices:
        files = frozenset(final[s.id])
        out.append(replace(s, title=f"{parent_title}: {', '.join(sorted(files)) or 'no file reached'}", write_roots=tuple(sorted(files)),
                           kept=tuple(kept_contracts(ws, roots, files, all_files)),
                           paths=tuple(path_lines(ws, files, [reaches[n] for n in s.goals], classes))))
    return replace(split, slices=tuple(out))
