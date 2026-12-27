"""D-098 (R-081, R-089, R-090): what an edit would leave in a Python file, found by code before or right after it lands.

Two findings only, the ones the offline study found harmful (EXPERIMENTS.md, R-081): a file that no longer parses
(refused before it is written, R-090: no broken state the model can misread, E13's `'"":` read as correct five times),
and a method the edit took out of its class while the class still calls it (E16 `pl-history-r1`, `-r2`). Not reported,
by the same study: a name used before it is defined (work in progress) and a method removed and no longer called (a
rewrite). Each finding carries a code for counting (R-083: the store and the summary, never the prompt). The method
finding is a hint (R-095, R-096): a class that can get members from outside its own body is not checked.
"""
from __future__ import annotations

import ast
import builtins
import posixpath
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .run_types import EDITS

SYNTAX = "EDIT-SYNTAX"
MISSING_METHOD = "EDIT-MISSING-METHOD"
UNDEFINED_NAME = "EDIT-UNDEFINED-NAME"
VARARG_SIG_CHANGE = "EDIT-VARARG-SIG"
DROPPED_CODE = "EDIT-DROPPED-CODE"
LANDED = ("replaced in ", "wrote ", "appended ")  # the result lines of an edit that was applied


@dataclass(frozen=True)
class Finding:
    code: str  # counted per step, never shown to the model (R-083)
    text: str  # what the model reads


def syntax_error(source: str, path: str) -> Finding | None:
    """The parse error of `source` with its line, column and the line's text, or None when it parses."""
    try:
        ast.parse(source)
        return None
    except SyntaxError as e:
        lines = source.splitlines()
        text = lines[e.lineno - 1].strip() if e.lineno and 0 < e.lineno <= len(lines) else ""
        return Finding(SYNTAX, f"{path} would not parse: {e.msg} at line {e.lineno}, column {e.offset}: {text}")


def refusal(before: str | None, after: str, path: str) -> Finding | None:
    """R-090: an edit that would leave a parsing Python file unparseable is not applied. A file that already failed to
    parse takes any edit, since the model may be repairing it."""
    if not path.endswith(".py") or (before is not None and syntax_error(before, path)):
        return None
    return syntax_error(after, path)


def _leading_ws(line: str) -> str:
    return line[: len(line) - len(line.lstrip(" \t"))]


def _replace_unique_indent(before: str, old: str, new: str) -> str | None:
    """When `old` occurs 0 times verbatim but matches a unique span in `before` modulo a
    uniform leading-whitespace shift across all non-blank lines, apply `new` shifted by the
    same delta and preserve the matched span's line endings. Returns None otherwise."""
    ol = old.splitlines()
    if not ol or not any(x.strip() for x in ol):
        return None
    bl = before.splitlines(keepends=True)
    want = [x.strip() for x in ol]
    hits = [k for k in range(len(bl) - len(ol) + 1) if [x.strip() for x in bl[k : k + len(ol)]] == want]
    if len(hits) != 1:
        return None
    k = hits[0]
    span = bl[k : k + len(ol)]
    pairs = [(_leading_ws(f), _leading_ws(o)) for f, o in zip(span, ol) if o.strip()]
    first_f, first_o = pairs[0]
    if all(f == o for f, o in pairs):
        shift = lambda s: s
    elif first_f != first_o and first_f.endswith(first_o) and all(f == first_f[: len(first_f) - len(first_o)] + o for f, o in pairs):
        pad = first_f[: len(first_f) - len(first_o)]
        shift = lambda s: (pad + s) if s.strip() else s
    elif first_f != first_o and first_o.endswith(first_f) and all(o == first_o[: len(first_o) - len(first_f)] + f for f, o in pairs):
        cut = first_o[: len(first_o) - len(first_f)]
        nl_check = new.splitlines()
        if not all((not x.strip()) or x.startswith(cut) for x in nl_check):
            return None
        shift = lambda s: s[len(cut) :] if s.strip() else s
    else:
        return None
    eol = "\r\n" if span[0].endswith("\r\n") else "\n"
    trailing_eol = span[-1].endswith(("\n", "\r\n"))
    rebuilt = [shift(line) for line in new.splitlines()]
    rep = eol.join(rebuilt) + (eol if (rebuilt and trailing_eol) else "")
    return "".join(bl[:k]) + rep + "".join(bl[k + len(ol) :])


def apply_edit(name: str, args: dict, before: str | None) -> tuple[str | None, str]:
    """The text an edit (`replace`, `append_file`, `write_file`) leaves, with its result line; `None` and the error line
    when it cannot land. One source for the loop and the offline replay (R-109)."""
    path = args["path"]
    if name == "replace":
        if before is None:
            return None, f"no such file: {path}"
        count = before.count(args["old"])
        if count != 1:
            if count == 0 and (reindented := _replace_unique_indent(before, args["old"], args["new"])) is not None:
                return reindented, f"replaced in {path} (auto-aligned indentation)"
            return None, f"`old` occurs {count} times in {path}; it must occur exactly once"
        return before.replace(args["old"], args["new"]), f"replaced in {path}"
    if name == "append_file":
        return (before or "") + args["content"], f"appended {len(args['content'].splitlines())} lines to {path}"
    return args["content"], f"wrote {path} ({len(args['content'].splitlines())} lines)"


def missing_methods(before: str | None, after: str, path: str) -> list[Finding]:
    """Methods the edit took out of a top-level class while the class still calls them through `self`.

    A hint, not a verdict (R-096): only a class whose members this file alone defines is checked, and a method an in-file
    base still has is not missing (R-095)."""
    if before is None or not path.endswith(".py"):
        return []
    try:
        old, new = ast.parse(before), ast.parse(after)
    except SyntaxError:
        return []
    had = {c.name: _methods(c) for c in old.body if isinstance(c, ast.ClassDef)}
    classes = {c.name: c for c in new.body if isinstance(c, ast.ClassDef)}
    patched = _patched(new)
    out = []
    for cls in (c for c in classes.values() if c.name in had and not _opaque(c, classes, patched)):
        gone = had[cls.name] - _members(cls) - _inherited(cls, classes)
        for caller, name, line in _self_calls(cls):
            if name in gone:
                out.append(Finding(MISSING_METHOD, f"{cls.name} seems to no longer have {name}; {caller} (line {line}) "
                                                   f"still calls self.{name}; {_where(new, name)}"))
                gone.discard(name)
    return out


def _opaque(cls: ast.ClassDef, classes: dict[str, ast.ClassDef], patched: set[str], seen: frozenset = frozenset()) -> bool:
    """R-095, R-096: the class (or an in-file base) can get members from outside this file's class bodies."""
    if cls.name in seen:
        return True  # a base cycle is not something to judge
    bases = [b.id if isinstance(b, ast.Name) else None for b in cls.bases]
    return (any(b is None or (b not in classes and b != "object") for b in bases)  # a base outside the file
            or bool(cls.decorator_list)  # a class decorator
            or bool(cls.keywords)  # metaclass= and other class keywords
            or bool(_methods(cls) & {"__getattr__", "__getattribute__"})  # attributes made on demand
            or cls.name in patched  # setattr / assignment on the class at module level
            or any(_opaque(classes[b], classes, patched, seen | {cls.name}) for b in bases if b in classes))


def _inherited(cls: ast.ClassDef, classes: dict[str, ast.ClassDef], seen: frozenset = frozenset()) -> set[str]:
    """The members of the class's in-file bases, transitively (R-095: a method moved up into a base is not missing)."""
    names: set[str] = set()
    for b in (b.id for b in cls.bases if isinstance(b, ast.Name) and b.id in classes and b.id not in seen):
        names |= _members(classes[b]) | _inherited(classes[b], classes, seen | {cls.name})
    return names


def _patched(tree: ast.Module) -> set[str]:
    """Names of classes the module's top-level statements give attributes: `setattr(X, ...)` or `X.attr = ...`."""
    out: set[str] = set()
    for top in (s for s in tree.body if not isinstance(s, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))):
        for x in ast.walk(top):
            if (isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "setattr" and x.args
                    and isinstance(x.args[0], ast.Name)):
                out.add(x.args[0].id)
            elif isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) and isinstance(x.value, ast.Name):
                out.add(x.value.id)
    return out


@dataclass
class Replay:
    """What D-098's checks say now about a recorded run's edits (R-106): every finding with its step and path."""
    edits: int = 0  # recorded edits of .py files that landed, replayed
    unreproduced: list[int] = field(default_factory=list)  # steps recorded as landed that no longer apply here
    findings: list[tuple[int, str, Finding]] = field(default_factory=list)


class FileStates:
    """A recorded run's files as its landed edits left them, step by step (R-106, R-115): the start state is read lazily."""

    def __init__(self, read_start: Callable[[str], str | None]):
        self._read, self._files = read_start, {}

    def get(self, path: str) -> str | None:
        path = posixpath.normpath(path)
        return self._files[path] if path in self._files else self._read(path)

    def landed(self, step: dict) -> tuple[str, str | None, str | None] | None:
        """Apply a recorded edit that landed and return (path, before, after); `after` is None when it no longer applies.
        None for any other step (an action that is no edit, or an edit answered with an error or "nothing changed")."""
        if step["action"] not in EDITS or not str(step.get("result", "")).startswith(LANDED):
            return None
        path = posixpath.normpath(step["args"]["path"])
        before = self.get(path)
        after, _ = apply_edit(step["action"], step["args"], before)
        if after is not None:
            self._files[path] = after
        return path, before, after


def replay_edits(read_start: Callable[[str], str | None], steps: Iterable[dict]) -> Replay:
    """Apply a run's recorded edits that landed, in order, to its start state (`read_start(path)`, None for a missing
    file) and check each `.py` state. A recorded edit that the refusal would stop now still landed then, so the replay
    keeps it: the states are the run's own."""
    states, out = FileStates(read_start), Replay()
    for step in steps:
        if (edit := states.landed(step)) is None:
            continue
        path, before, after = edit
        if after is None:
            out.unreproduced.append(step["n"])
            continue
        if path.endswith(".py"):
            out.edits += 1
            if bad := refusal(before, after, path):
                out.findings.append((step["n"], path, bad))
            out.findings.extend((step["n"], path, f) for f in missing_methods(before, after, path))
    return out


def _methods(cls: ast.ClassDef) -> set[str]:
    return {m.name for m in cls.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _members(cls: ast.ClassDef) -> set[str]:
    """Methods, class attributes and attributes assigned through `self` anywhere in the class."""
    names = _methods(cls) | {t.id for m in cls.body if isinstance(m, (ast.Assign, ast.AnnAssign))
                            for t in ast.walk(m) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)}
    return names | {x.attr for x in ast.walk(cls) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name)
                    and x.value.id == "self" and isinstance(x.ctx, (ast.Store, ast.Del))}


def _self_calls(cls: ast.ClassDef) -> list[tuple[str, str, int]]:
    """(method, attribute, line) for every `self.<attribute>` read inside the class's methods, in order."""
    return [(m.name, x.attr, x.lineno) for m in cls.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
            for x in ast.walk(m) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name)
            and x.value.id == "self" and isinstance(x.ctx, ast.Load)]


def _where(tree: ast.Module, name: str) -> str:
    """Where a definition called `name` now sits, so one edit can move it back."""
    for top in tree.body:
        if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef)) and top.name == name:
            return f"it is now at module level (line {top.lineno})"
        for inner in ast.walk(top):
            if inner is not top and isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef)) and inner.name == name:
                return f"it is now inside {getattr(top, 'name', 'another block')} (line {inner.lineno})"
    return "no definition found in this file"


def _defined_names(tree: ast.Module) -> set[str]:
    names = set(dir(builtins)) | {"__name__", "__file__", "__all__", "__doc__", "__package__", "__annotations__"}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, ast.alias):
            names.add(n.asname or n.name.split(".")[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            names.update(n.names)
    return names


def _undef_in(source: str) -> list[tuple[str, int]]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    defined = _defined_names(tree)
    ann_ids: set[int] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.arg) and n.annotation is not None:
            ann_ids.update(id(x) for x in ast.walk(n.annotation))
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.returns is not None:
            ann_ids.update(id(x) for x in ast.walk(n.returns))
        elif isinstance(n, ast.AnnAssign) and n.annotation is not None:
            ann_ids.update(id(x) for x in ast.walk(n.annotation))
    seen: set[str] = set()
    out: list[tuple[str, int]] = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and id(n) not in ann_ids:
            if n.id not in defined and n.id not in seen:
                seen.add(n.id)
                out.append((n.id, n.lineno))
    return out


def undefined_names(before: str | None, after: str, path: str) -> list[Finding]:
    """Non-blocking hint for newly introduced undefined names (missing imports / typos) in Python files."""
    if not path.endswith(".py"):
        return []
    old_undef = {name for name, _ in _undef_in(before)} if before else set()
    fresh = [(name, ln) for name, ln in _undef_in(after) if name not in old_undef][:3]
    return [Finding(UNDEFINED_NAME, f"{path}:{ln} uses `{name}` which is not defined or imported in this file") for name, ln in fresh]


def _vararg_sigs(tree: ast.Module) -> dict[str, tuple[list[str], str]]:
    return {
        n.name: ([a.arg for a in n.args.args], n.args.vararg.arg)
        for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.args.vararg is not None
    }


def vararg_sig_changed(before: str | None, after: str, path: str) -> list[Finding]:
    """Warn when a `*vararg` function gains a leading positional param or a call leaves `*vararg` empty / puts it last."""
    if not path.endswith(".py"):
        return []
    try:
        new = ast.parse(after)
        old = ast.parse(before) if before else None
    except SyntaxError:
        return []
    old_sigs = _vararg_sigs(old) if old else {}
    new_sigs = _vararg_sigs(new)
    out: list[Finding] = []
    for name, (nargs, nv) in new_sigs.items():
        if not nargs:
            continue
        calls = [c for c in ast.walk(new) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == name]
        if not calls:
            continue
        oargs, ov = old_sigs.get(name, (nargs, nv))
        if len(nargs) > len(oargs):
            lns = ", ".join(str(c.lineno) for c in calls[:6])
            osig = ", ".join(oargs + [f"*{ov}"])
            nsig = ", ".join(nargs + [f"*{nv}"])
            out.append(Finding(VARARG_SIG_CHANGE, f"{path}: `{name}` signature changed from ({osig}) to ({nsig}) — update call sites at lines {lns} to pass `{nargs[0]}` as the 1st argument (or make `{nargs[0]}` keyword-only after `*{nv}`)."))
            continue
        p0 = nargs[0]
        bad = [
            c.lineno for c in calls
            if not any(isinstance(a, ast.Starred) for a in c.args) and (
                len(c.args) <= len(nargs)
                or (len(c.args) > len(nargs) and ((isinstance(c.args[-1], ast.Name) and c.args[-1].id == p0) or (isinstance(c.args[-1], ast.Attribute) and c.args[-1].attr == p0)))
            )
        ]
        if bad:
            lns = ", ".join(str(ln) for ln in bad[:6])
            nsig = ", ".join(nargs + [f"*{nv}"])
            out.append(Finding(VARARG_SIG_CHANGE, f"{path}: call to `{name}({nsig})` at line(s) {lns} has `{p0}` missing or in the wrong slot (leaving `*{nv}` empty or passing `{p0}` last)."))
    return out


def _isinstance_types(node: ast.AST) -> set[str]:
    types: set[str] = set()
    for c in ast.walk(node):
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "isinstance" and len(c.args) >= 2:
            arg = c.args[1]
            elts = arg.elts if isinstance(arg, ast.Tuple) else [arg]
            for e in elts:
                if isinstance(e, ast.Name):
                    types.add(e.id)
                elif isinstance(e, ast.Attribute):
                    types.add(e.attr)
    return types


def dropped_code(before: str | None, after: str, path: str) -> list[Finding]:
    """Non-blocking warning when an edit drops existing top-level defs/classes or `isinstance` branches in a function."""
    if before is None or not path.endswith(".py"):
        return []
    try:
        old, new = ast.parse(before), ast.parse(after)
    except SyntaxError:
        return []
    out: list[Finding] = []
    old_top = {n.name: n for n in old.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    new_top = {n.name: n for n in new.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    gone_defs = sorted(k for k in old_top if k not in new_top and not k.startswith("_"))
    if gone_defs:
        out.append(Finding(DROPPED_CODE, f"{path}: edit removed previously existing definition(s): {', '.join(gone_defs[:6])} — restore them unless intentionally deleted (prefer surgical `replace` over full-file `write_file`)."))
    for name, ofn in old_top.items():
        if name in new_top and isinstance(ofn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lost = sorted(_isinstance_types(ofn) - _isinstance_types(new_top[name]))
            if lost:
                out.append(Finding(DROPPED_CODE, f"{path}: `{name}` dropped previously handled `isinstance` branch(es): {', '.join(lost[:6])} — restore them unless intentionally removed."))
    return out[:2]


def edit_hints(before: str | None, after: str, path: str) -> list[Finding]:
    """All post-edit non-blocking AST hints (removed methods still called + undefined names + vararg sig drift + dropped code)."""
    return missing_methods(before, after, path) + undefined_names(before, after, path) + vararg_sig_changed(before, after, path) + dropped_code(before, after, path)


__all__ = ["DROPPED_CODE", "LANDED", "MISSING_METHOD", "SYNTAX", "UNDEFINED_NAME", "VARARG_SIG_CHANGE", "FileStates", "Finding", "Replay",
           "apply_edit", "dropped_code", "edit_hints", "missing_methods", "refusal", "replay_edits", "syntax_error", "undefined_names", "vararg_sig_changed"]
