"""Public-signature contracts by static analysis (CONTRACT-1; D-055's order, "a contract check after
acceptance", fixed in D-064): which public symbols a Python source exposes, which edits break their
callers, and where those callers are. Pure `ast` over source text; only `callers` reads files.

Compatibility rule (E15's request): adding a parameter or a dataclass field WITH a default keeps every
existing caller working, so it is not a change. Neither is a new symbol, a changed body or docstring, or
a new default on an existing parameter. The failure class this targets is E06's: one edit broke every
caller while the visible tests stayed green (docs/EXPERIMENTS.md).
"""
from __future__ import annotations

import ast
import warnings
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .workspace import is_hidden, read_text

SKIPPED_DIRS = {"tests_proof"}  # PROVE-1 proofs are not workspace code; hidden dirs and __pycache__ too
NOT_WORKSPACE = ("tests_regress/", "tests_proof/")  # proofs are goals and regression rules, not the workspace the model edits
MAX_FILES = 6  # caller files named in one line; the rest are counted
SITE_TEXT = 120  # chars of a caller's source line


@dataclass(frozen=True)
class Param:
    name: str
    has_default: bool
    kind: str  # "positional", "keyword_only", "vararg", "kwarg"


@dataclass(frozen=True)
class Signature:
    name: str  # dotted for members: "Class.method", "Class.field"
    kind: str  # "function", "method", "field", "class"
    params: tuple[Param, ...] = ()
    returns: str | None = None
    arity: int | None = None  # values a function returns when every `return` is a tuple literal of one length (D-089)


@dataclass(frozen=True)
class Change:
    name: str
    kind: str  # "removed", "param_removed", "param_added_required", "param_reordered", "return_changed"
    detail: str


@dataclass(frozen=True)
class Site:
    path: str
    line: int
    text: str


def _parse_py(source: str) -> ast.Module | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            return ast.parse(source)
    except SyntaxError:
        return None


# -- public signatures --------------------------------------------------------------------------------
def public_signatures(source: str) -> dict[str, Signature]:
    """The source's public top-level functions and classes, the classes' public methods and their
    dataclass fields, in source order. A source that does not parse has none."""
    if (tree := _parse_py(source)) is None:
        return {}
    out: dict[str, Signature] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _public(node.name):
            out[node.name] = _function(node, node.name, "function")
        elif isinstance(node, ast.ClassDef) and _public(node.name):
            out[node.name] = Signature(node.name, "class")
            out.update(_members(node))
    return out


def constructors(source: str) -> dict[str, tuple[Param, ...]]:
    """D-207 (a): what each top-level class of the source takes when it is called: its `__init__` (self dropped) when it has one,
    else the fields of a dataclass or NamedTuple. A class with neither is absent: nothing is known about what it takes."""
    if (tree := _parse_py(source)) is None:
        return {}
    out: dict[str, tuple[Param, ...]] = {}
    for node in (n for n in tree.body if isinstance(n, ast.ClassDef)):
        init = next((n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
        if init is not None:
            out[node.name] = _params(init.args, drop_self=True)
        elif _has_init_fields(node):
            fields = [f for n in node.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and (f := _field(node.name, n))]
            out[node.name] = tuple(param for f in fields for param in f.params)
    return out


def _public(name: str) -> bool:
    return not name.startswith("_")


def _function(node: ast.FunctionDef | ast.AsyncFunctionDef, name: str, kind: str) -> Signature:
    returns = ast.unparse(node.returns) if node.returns is not None else None
    return Signature(name, kind, _params(node.args, drop_self=kind == "method"), returns, _arity(node))


def _arity(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> int | None:
    """How many values the function returns, when every value-returning `return` of its own body is a tuple
    literal of the same length; None when it returns nothing, a name, or tuples of different lengths."""
    lengths = {len(r.value.elts) if isinstance(r.value, ast.Tuple) else None for r in _returns(fn)}
    return lengths.pop() if len(lengths) == 1 else None


def _returns(fn: ast.AST) -> list[ast.Return]:
    """The `return <value>` statements of one function, not of the functions nested in it."""
    out: list[ast.Return] = []
    for child in ast.iter_child_nodes(fn):
        if isinstance(child, ast.Return) and child.value is not None:
            out.append(child)
        elif not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            out += _returns(child)
    return out


def _params(a: ast.arguments, drop_self: bool) -> tuple[Param, ...]:
    positional = a.posonlyargs + a.args
    first_default = len(positional) - len(a.defaults)  # defaults belong to the last positional params
    out = [Param(p.arg, i >= first_default, "positional") for i, p in enumerate(positional)]
    if drop_self and out and out[0].name in ("self", "cls"):
        out = out[1:]
    if a.vararg:
        out.append(Param(a.vararg.arg, True, "vararg"))
    out += [Param(p.arg, d is not None, "keyword_only") for p, d in zip(a.kwonlyargs, a.kw_defaults)]
    if a.kwarg:
        out.append(Param(a.kwarg.arg, True, "kwarg"))
    return tuple(out)


def _members(cls: ast.ClassDef) -> dict[str, Signature]:
    out: dict[str, Signature] = {}
    takes_fields = _has_init_fields(cls)
    for node in cls.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _public(node.name):
            name = f"{cls.name}.{node.name}"
            out[name] = _function(node, name, "method")
        elif takes_fields and isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if field := _field(cls.name, node):
                out[field.name] = field
    return out


def _has_init_fields(cls: ast.ClassDef) -> bool:
    """Annotated class attributes are constructor parameters only in a dataclass or a NamedTuple."""
    decorators = [d.func if isinstance(d, ast.Call) else d for d in cls.decorator_list]
    names = [ast.unparse(d).rsplit(".", 1)[-1] for d in decorators + cls.bases]
    return "dataclass" in names or "NamedTuple" in names


def _field(cls_name: str, node: ast.AnnAssign) -> Signature | None:
    """One dataclass field as a one-parameter signature; None for a ClassVar or `field(init=False)`."""
    if "ClassVar" in ast.unparse(node.annotation):
        return None
    has_default = node.value is not None
    if isinstance(node.value, ast.Call) and ast.unparse(node.value.func).rsplit(".", 1)[-1] == "field":
        kw = {k.arg: k.value for k in node.value.keywords}
        if isinstance(kw.get("init"), ast.Constant) and kw["init"].value is False:
            return None
        has_default = "default" in kw or "default_factory" in kw  # a bare field() is still required
    name = node.target.id
    return Signature(f"{cls_name}.{name}", "field", (Param(name, has_default, "positional"),))


# -- changes ------------------------------------------------------------------------------------------
def signature_changes(before: dict[str, Signature], after: dict[str, Signature]) -> list[Change]:
    """The edits that can break an existing caller. A removed class is one change, not one per member."""
    gone = [n for n in before if n not in after]
    gone_classes = {n for n in gone if before[n].kind == "class"}
    out = [Change(n, "removed", f"{before[n].kind} {n} no longer exists")
           for n in gone if n in gone_classes or n.split(".")[0] not in gone_classes]
    for name, old in before.items():
        if name in after and old.kind != "field":
            out += _param_changes(name, old.params, after[name].params)
            if change := _return_change(name, old, after[name]):
                out.append(change)
    return out + _field_changes(before, after)


def _return_change(name: str, old: Signature, new: Signature) -> Change | None:
    """A changed number of returned values (from the body, whatever the annotation says: D-068's recorded limit,
    E15's `parse_ref`), else a changed return annotation; None when neither is known to differ."""
    if old.arity and new.arity and old.arity != new.arity:
        return Change(name, "return_changed", f"now returns {new.arity} values (was {old.arity})")
    if old.returns and new.returns and old.returns != new.returns:
        return Change(name, "return_changed", f"returns {new.returns}, was {old.returns}")
    return None


def _param_changes(name: str, old: tuple[Param, ...], new: tuple[Param, ...]) -> list[Change]:
    old_names, new_names = {p.name for p in old}, {p.name for p in new}
    out = [Change(name, "param_removed", f"parameter {p.name} removed") for p in old if p.name not in new_names]
    out += [Change(name, "param_added_required", f"new parameter {p.name} has no default")
            for p in new if p.name not in old_names and not p.has_default and p.kind in ("positional", "keyword_only")]
    if detail := _reorder(old, new):
        out.append(Change(name, "param_reordered", detail))
    return out


def _reorder(old: tuple[Param, ...], new: tuple[Param, ...]) -> str | None:
    """Why existing positional calls would bind differently, or None. Removals are reported on their own."""
    old_pos = [p.name for p in old if p.kind == "positional"]
    new_pos = [p.name for p in new if p.kind == "positional"]
    kept_old, kept_new = [n for n in old_pos if n in new_pos], [n for n in new_pos if n in old_pos]
    if kept_old != kept_new:
        return f"positional order is now ({', '.join(kept_new)}), was ({', '.join(kept_old)})"
    now_keyword = [p.name for p in new if p.kind == "keyword_only" and p.name in old_pos]
    if now_keyword:
        return f"{', '.join(now_keyword)} became keyword-only"
    inserted = [n for i, n in enumerate(new_pos) if n not in old_pos and set(new_pos[i + 1:]) & set(old_pos)]
    if inserted:
        return f"new {', '.join(inserted)} inserted before existing positional parameters"
    return None


def _field_changes(before: dict[str, Signature], after: dict[str, Signature]) -> list[Change]:
    """New required fields, and a changed field order (a dataclass's positional constructor order)."""
    out = [Change(n, "param_added_required", f"new field {s.params[0].name} has no default")
           for n, s in after.items() if s.kind == "field" and n not in before and not s.params[0].has_default]
    for cls in [n for n, s in before.items() if s.kind == "class" and n in after]:
        if detail := _reorder(_fields_of(before, cls), _fields_of(after, cls)):
            out.append(Change(cls, "param_reordered", f"fields: {detail}"))
    return out


def _fields_of(signatures: dict[str, Signature], cls: str) -> tuple[Param, ...]:
    return tuple(s.params[0] for n, s in signatures.items() if s.kind == "field" and n.startswith(cls + "."))


def call_target(change: Change, signatures: dict[str, Signature]) -> str:
    """The symbol whose calls a change affects: a field's class (its constructor), else the symbol."""
    sig = signatures.get(change.name)
    return change.name.rsplit(".", 1)[0] if sig is not None and sig.kind == "field" else change.name


# -- callers ------------------------------------------------------------------------------------------
def callers(ws: Path, name: str, exclude: set[str]) -> list[Site]:
    """Every call of `name`'s last dotted component (`f(...)`, `x.f(...)`) and every `from m import f` in
    the workspace's Python files except `exclude` (workspace-relative paths); sorted by path, then line.
    A file that does not parse contributes no sites."""
    base = name.rsplit(".", 1)[-1]
    out: list[Site] = []
    for p in sorted(ws.rglob("*.py")):
        rel = p.relative_to(ws).as_posix()
        if rel in exclude or is_hidden(ws, p) or SKIPPED_DIRS & set(Path(rel).parts):
            continue
        if (source := read_text(p)) is not None and base in source:
            out += _sites(rel, source, base)
    return out


def caller_files(ws: Path, name: str, exclude: set[str]) -> list[tuple[str, int]]:
    """The workspace files that call `name`, with their call counts, most first (ties by path); regression and proof
    folders are not the workspace the model edits and are left out (MAP-9, D-089)."""
    counts = Counter(s.path for s in callers(ws, name, exclude) if not s.path.startswith(NOT_WORKSPACE))
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def files_text(ranked: list[tuple[str, int]], max_files: int = MAX_FILES) -> str:
    """`path (n), path (n), +k more`: one bounded line of caller files."""
    text = ", ".join(f"{path} ({n})" for path, n in ranked[:max_files])
    return text + (f", +{len(ranked) - max_files} more" if len(ranked) > max_files else "")


def _sites(rel: str, source: str, base: str) -> list[Site]:
    if (tree := _parse_py(source)) is None:
        return []
    lines = source.splitlines()
    found = sorted({n.lineno for n in ast.walk(tree) if _uses(n, base)})
    return [Site(rel, n, lines[n - 1].strip()[:SITE_TEXT]) for n in found]


def _uses(node: ast.AST, base: str) -> bool:
    if isinstance(node, ast.Call):
        f = node.func
        return (isinstance(f, ast.Name) and f.id == base) or (isinstance(f, ast.Attribute) and f.attr == base)
    return isinstance(node, ast.ImportFrom) and any(a.name == base for a in node.names)


# -- construction sites (D-203 step 4) ----------------------------------------------------------------
@dataclass(frozen=True)
class ConstructionSite:
    line: int
    guards: tuple[str, ...]  # the enclosing `if` tests, outermost first; an `else` branch is `not (test)`


def construction_sites(source: str, name: str, literal: str | None = None) -> list[ConstructionSite]:
    """Where `name(...)` is called in the source, with the `if` tests it sits under (code facts, no inference). With
    `literal`, only the calls that pass that string as an argument (`Token("REF", …)`). A source that does not parse has
    none. Only `if` tests count: a loop, a `with` or a `try` around the call adds none."""
    if (tree := _parse_py(source)) is None:
        return []
    out: list[ConstructionSite] = []
    _collect(tree, (), lambda call: _constructs(call, name, literal), out)
    return sorted(out, key=lambda s: s.line)


def _constructs(call: ast.Call, name: str, literal: str | None) -> bool:
    f = call.func
    if not ((isinstance(f, ast.Name) and f.id == name) or (isinstance(f, ast.Attribute) and f.attr == name)):
        return False
    return literal is None or any(isinstance(a, ast.Constant) and a.value == literal for a in [*call.args, *(k.value for k in call.keywords)])


def _collect(node: ast.AST, guards: tuple[str, ...], hit, out: list[ConstructionSite]) -> None:
    if isinstance(node, ast.If):
        test = ast.unparse(node.test)
        _collect(node.test, guards, hit, out)
        for child in node.body:
            _collect(child, guards + (test,), hit, out)
        for child in node.orelse:
            _collect(child, guards + (f"not ({test})",), hit, out)
        return
    if isinstance(node, ast.Call) and hit(node):
        out.append(ConstructionSite(node.lineno, guards))
    for child in ast.iter_child_nodes(node):
        _collect(child, guards, hit, out)
