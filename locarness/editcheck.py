"""D-098: pre-edit Python syntax/top-level-NameError refusals and post-edit AST hints (`missing_methods`, `undefined_names`)."""
from __future__ import annotations

import ast
import builtins
import posixpath
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .hints import ANCHORED_REGEX, DROPPED_CODE, VARARG_SIG_CHANGE, anchored_regex_match as _anchored_regex_match, dropped_code as _dropped_code, run_pluggable_hints, vararg_sig_changed as _vararg_sig_changed
from .run_types import EDITS

SYNTAX = "EDIT-SYNTAX"
MISSING_METHOD = "EDIT-MISSING-METHOD"
UNDEFINED_NAME = "EDIT-UNDEFINED-NAME"
LANDED = ("replaced in ", "replaced lines ", "wrote ", "appended ")  # the result lines of an edit that was applied
_GUTTER_RE = re.compile(r"^\s*\d+│ ?")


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


def _stmt_bound(stmt: ast.AST) -> set[str]:
    """All names bound inside a top-level statement (stores, except-as, lambda/def args, nested imports/defs)."""
    bound: set[str] = set()
    for n in ast.walk(stmt):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            bound.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bound.add(n.name)
        elif isinstance(n, ast.arg):
            bound.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            bound.update(a.asname or a.name.split(".")[0] for a in n.names)
    return bound


def _is_type_checking(stmt: ast.AST) -> bool:
    if not isinstance(stmt, ast.If):
        return False
    t = stmt.test
    return (isinstance(t, ast.Name) and t.id == "TYPE_CHECKING") or (isinstance(t, ast.Attribute) and t.attr == "TYPE_CHECKING")


def _top_level_undef(source: str) -> list[tuple[str, int]]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    mod_def = set(dir(builtins)) | {"__name__", "__file__", "__all__", "__doc__", "__package__", "__annotations__"}
    out: list[tuple[str, int]] = []
    for stmt in tree.body:
        if _is_type_checking(stmt):
            continue
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            mod_def.add(stmt.name)
        elif hasattr(ast, "TypeAlias") and isinstance(stmt, ast.TypeAlias):
            mod_def.add(stmt.name.id)
        elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
            mod_def.update(a.asname or a.name.split(".")[0] for a in stmt.names)
        else:
            bound = _stmt_bound(stmt)
            local_ok = mod_def | bound
            skip_ids = set(id(x) for x in ast.walk(stmt.annotation)) if isinstance(stmt, ast.AnnAssign) and stmt.annotation is not None else set()
            for n in ast.walk(stmt):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and id(n) not in skip_ids and n.id not in local_ok:
                    out.append((n.id, n.lineno))
            mod_def.update(bound)
    return out


def _top_level_name_error(before: str | None, after: str, path: str) -> Finding | None:
    old_bad = {n for n, _ in _top_level_undef(before)} if before else set()
    for name, lineno in _top_level_undef(after):
        if name not in old_bad:
            return Finding(SYNTAX, f"{path}:{lineno} uses undefined `{name}` at module top level (would raise NameError on import; use `replace` inside a function)")
    return None


def refusal(before: str | None, after: str, path: str) -> Finding | None:
    """R-090: refuse edits that leave a parsing Python file unparseable or with a new import-time NameError."""
    if not path.endswith(".py") or (before is not None and syntax_error(before, path)):
        return None
    return syntax_error(after, path) or _top_level_name_error(before, after, path)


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


def _apply_replace_lines(path: str, args: dict, before: str | None) -> tuple[str | None, str]:
    """Replace 1-based inclusive line span `start_line..end_line` with `new` (strips accidental `N│ ` gutters)."""
    if before is None:
        return None, f"no such file: {path}"
    bl = before.splitlines(keepends=True)
    n = len(bl)
    a, b = int(args["start_line"]), int(args["end_line"])
    if a < 1 or b < a or b > n:
        return None, f"{path} has {n} lines; invalid line range {a}-{b} (must be 1 <= start_line <= end_line <= {n})"
    eol = "\r\n" if (bl and bl[0].endswith("\r\n")) else "\n"
    trailing_eol = bl[b - 1].endswith(("\n", "\r\n")) or b < n
    raw_new = args["new"]
    if raw_new == "":
        rep = ""
    else:
        nl = [_GUTTER_RE.sub("", ln) if _GUTTER_RE.match(ln) else ln for ln in raw_new.splitlines()]
        rep = eol.join(nl) + (eol if (nl and trailing_eol) else "")
    return "".join(bl[: a - 1]) + rep + "".join(bl[b:]), f"replaced lines {a}-{b} in {path}"


def apply_edit(name: str, args: dict, before: str | None) -> tuple[str | None, str]:
    """The text an edit (`replace`, `replace_lines`, `append_file`, `write_file`) leaves, with its result line; `None` and the error line
    when it cannot land. One source for the loop and the offline replay (R-109)."""
    path = args["path"]
    if name == "replace_lines":
        return _apply_replace_lines(path, args, before)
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


def vararg_sig_changed(before: str | None, after: str, path: str) -> list[Finding]:
    return _vararg_sig_changed(before, after, path, Finding)


def anchored_regex_match(after: str, path: str) -> list[Finding]:
    return _anchored_regex_match(after, path, Finding)


def dropped_code(before: str | None, after: str, path: str) -> list[Finding]:
    return _dropped_code(before, after, path, Finding)


def edit_hints(before: str | None, after: str, path: str, *, ws=None) -> list[Finding]:
    """All post-edit non-blocking AST & external `.locarness/hints.toml` hints."""
    return missing_methods(before, after, path) + undefined_names(before, after, path) + run_pluggable_hints(before, after, path, Finding, ws=ws)


__all__ = ["ANCHORED_REGEX", "DROPPED_CODE", "LANDED", "MISSING_METHOD", "SYNTAX", "UNDEFINED_NAME", "VARARG_SIG_CHANGE", "FileStates", "Finding",
           "Replay", "anchored_regex_match", "apply_edit", "dropped_code", "edit_hints", "missing_methods", "refusal", "replay_edits", "syntax_error", "undefined_names", "vararg_sig_changed"]
