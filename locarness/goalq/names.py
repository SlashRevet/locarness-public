"""D-217, the names a start state reports missing: red as it must be, a name the model invented, a name that exists under another path, one the project has.

On a start state a compile or import error that names only symbols that are not there counts as red: that is what a goal on something the change adds is.
Several things look the same there and are told apart here, from the compiler's or interpreter's own messages (`checks.rust_missing`, `python_missing`),
never from a second reading of the rendered file:
- **what the change adds:** a name a stub's subject or consumer ends in (or a module on its path), **where the project does not have that path** on the start
  state (R-880: a stub's subject counts as "does not exist yet" only when the definition reader does not find it), or a name the request names and the
  project does not have: red as it must be;
- **a name the project has** under other paths (`rust_project::domain::parser::ParserKind` where `ParserKind` is at `rust_project::domain::profile::ParserKind`), a stub's own
  subject that exists among them (the reply never imported `group`): it goes back with the real path, even when the request names it;
- a private item the change does not make public goes back as private;
- any other: invented, and goes back by name.
"""
from __future__ import annotations

import re

from .checks import Missing
from .reply import Stub


def known(name: str, request: str, stubs: list[Stub]) -> bool:
    """Whether the request or a stub names this identifier."""
    if re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", request):
        return True
    return name in _segments(stubs)


def _segments(stubs: list[Stub]) -> set[str]:
    return {seg for s in stubs for path in (s.subject, s.consumer) for seg in re.split(r"::|\.", path) if seg}


def _paths(stubs: list[Stub]) -> list[str]:
    return [p for s in stubs for p in (s.subject, s.consumer) if p]


def stub_named(m: Missing, stubs: list[Stub]) -> bool:
    """A stub's own subject or consumer carries the name, and a path the message gives is that path or a part of it."""
    return bool(_stub_paths(m, stubs))


def _stub_paths(m: Missing, stubs: list[Stub]) -> list[str]:
    return [p for p in _paths(stubs) if m.name in re.split(r"::|\.", p) and (not m.path or p == m.path or p.startswith((m.path + "::", m.path + ".")))]


def change_adds(m: Missing, stubs: list[Stub], definitions) -> bool:
    """A stub names it and the project does not have the stub's path: what the change adds. A type the project has (the `IssueTable` of `IssueTable::new_method`)
    is not added by the change, whatever path the subject runs through."""
    named = _stub_paths(m, stubs)
    leaf = lambda p: re.split(r"::|\.", p)[-1]
    return bool(named) and not any(definitions.exists(p) for p in named) and (not definitions.paths_of(m.name) or any(leaf(p) == m.name for p in named))


def name_problems(missing: tuple[Missing, ...], request: str, stubs: list[Stub], definitions) -> list[str]:
    """One problem line per missing name that is not what a stub or the request says the change adds; `definitions.paths_of(name)` gives the paths the
    project has the name under, `definitions.exists(path)` whether it has a stub's own path."""
    out = []
    for m in missing:
        if change_adds(m, stubs, definitions):
            continue
        named = _stub_paths(m, stubs)
        where = [] if m.member else definitions.paths_of(m.name)
        if m.private:
            out.append(f"`{m.path or m.name}` is private in the project: a test cannot use it")
        elif where and m.path not in where:
            shown = " or ".join(f"`{p}`" for p in where[:3])
            out.append(f"`{m.path}` does not exist; `{m.name}` is at {shown}" if m.path else f"`{m.name}` is not in scope here; it is at {shown}")
        elif m.member and any(definitions.exists(p) for p in named):
            out.append(f"`{m.name}` is not found there, yet the project has `{next(p for p in named if definitions.exists(p))}`: call it on its own type")
        elif not known(m.name, request, stubs):
            out.append(f"`{m.name}` is not in the project and not in the request")
    return list(dict.fromkeys(out))


__all__ = ["change_adds", "known", "name_problems", "stub_named"]
