"""MAP-9 (D-055, D-085, D-088): the mini-map, where the task's names live, built by code before step 1.

Read in full three times on E19 (pl-inv2): the model asked "check if there are any other test files that might
reference these methods", re-read files it already saw, and LOOP-5 ended it. The question has a deterministic
answer the harness can give before the model asks it: for every name the request mentions in backticks, where it
is defined (or that it is new), and which files use it, test files included, each with a count. One bounded line
per name; the model never sees a graph. The neighbourhood comes from the harness's own AST walk (`contracts.py`),
deterministic and fresh per run; graphify stays the repository-wide source (D-085).

Opt-in as the hook `minimap` (`bench.run --hooks prove,minimap`); dark until screened on E19 alone (D-088). The second
source (D-092), the edited files' public names in every prompt's tail, is opt-in beside it: `--cfg
minimap_sources='["request","edited"]'`; dark until screened on E15.
"""
from __future__ import annotations

import builtins
import keyword
import re
from pathlib import Path

from .contracts import MAX_FILES, caller_files, files_text, public_signatures
from .hooks import Hook, HookContext, register
from .workspace import files_under, read_text

HEADING = "Where the task's names live (derived from the workspace by code; a new name has no caller yet):"
EDITED_HEADING = "Where the names of the files you edited live (derived from the workspace by code, every step):"
MAX_NAMES = 8
_BACKTICK = re.compile(r"`([^`\n]+)`")
_IDENT = re.compile(r"[A-Za-z_]\w*")
_PROSE_SYM = re.compile(r"\b(?:[A-Z][a-z]+[A-Z]\w*|[a-z][a-z0-9]*_[a-z0-9_]+)\b")
_BUILTINS = set(dir(builtins)) | set(keyword.kwlist) | {"self", "cls", "ref", "src", "args", "kwargs"}


def request_names(request: str) -> list[str]:
    """The names a request mentions in backticks (plus unbackticked CamelCase/snake_case symbols when sparse),
    in order of first mention. Builtins, keywords and all-caps constants are skipped."""
    out: list[str] = []
    for span in _BACKTICK.findall(request):
        for ident in _IDENT.findall(span):
            called = f"{ident}(" in span
            if ident in _BUILTINS or ident.isupper() or len(ident) < 3:
                continue
            if called or "_" in ident or ident[0].isupper() or f".{ident}" in span or f"{ident}." in span:
                if ident not in out:
                    out.append(ident)
    if len(out) < MAX_NAMES:
        for ident in _PROSE_SYM.findall(request):
            if ident not in _BUILTINS and not ident.isupper() and len(ident) >= 4 and ident not in out:
                out.append(ident)
    return out


def definitions(ws: Path, roots: list[str]) -> dict[str, set[str]]:
    """name -> files under the roots that define it publicly (top-level functions and classes, public methods, fields)."""
    out: dict[str, set[str]] = {}
    for p in files_under(ws, roots):
        if p.suffix != ".py" or (source := read_text(p)) is None:
            continue
        rel = p.relative_to(ws).as_posix()
        for qualified in public_signatures(source):
            for part in qualified.split("."):
                out.setdefault(part, set()).add(rel)
    return out


def map_line(ws: Path, name: str, defined_in: set[str]) -> str:
    """`- name: defined in … · used by: file (n), … · +k more` or `- name: new in this item · named in: … · no other caller`."""
    used = files_text(caller_files(ws, name, exclude=set()))
    if defined_in:
        where = "defined in " + ", ".join(sorted(defined_in))
        return f"- {name}: {where}" + (f" · used by: {used}" if used else " · no caller")
    return f"- {name}: new in this item" + (f" · named in: {used} · no other caller" if used else " · no caller yet")


def minimap_lines(ws: Path, request: str, roots: list[str]) -> list[str]:
    """The mini-map for one item: at most MAX_NAMES lines, the request's names in order of mention."""
    defs = definitions(ws, roots)
    names = request_names(request)[:MAX_NAMES]
    return [map_line(ws, n, defs.get(n, set())) for n in names]


def edited_lines(ws: Path, edited: list[str]) -> list[str]:
    """D-092: every public name the edited Python files define, each with the map's own line, the most-called first, at
    most MAX_NAMES lines and "+k more" above. Read from the workspace as it is now: a renamed or removed name is gone, a
    new one appears ("no caller")."""
    defined: dict[str, set[str]] = {}
    for rel in edited:
        if rel.endswith(".py") and (source := read_text(ws / rel)) is not None:
            for qualified in public_signatures(source):
                defined.setdefault(qualified.split(".")[-1], set()).add(rel)
    calls = {n: sum(k for _, k in caller_files(ws, n, exclude=set())) for n in defined}
    ranked = sorted(defined, key=lambda n: (-calls[n], n))
    lines = [map_line(ws, n, defined[n]) for n in ranked[:MAX_NAMES]]
    return lines + ([f"+{len(ranked) - MAX_NAMES} more"] if len(ranked) > MAX_NAMES else [])


class RequestNames:
    """MAP-9's first source (D-088): the names the request mentions, mapped once, before step 1."""

    def __init__(self, ctx: HookContext, roots: list[str]):
        self.lines = minimap_lines(ctx.ws, ctx.request, roots)

    def before_steps(self) -> str:
        return "\n".join([HEADING, *self.lines]) if self.lines else ""

    def tail(self) -> str:
        return ""


class EditedFiles:
    """MAP-9's second source (D-092): the edited files' public names, rebuilt from the workspace for every prompt's tail."""

    def __init__(self, ctx: HookContext):
        self.ctx = ctx
        self.shown = 0  # prompts that carried the edited files' map (the report)

    def before_steps(self) -> str:
        return ""

    def tail(self) -> str:
        lines = edited_lines(self.ctx.ws, self.ctx.edited())
        if not lines:
            return ""
        self.shown += 1
        return "\n".join([EDITED_HEADING, *lines]) + "\n\n"


SOURCES = {"request": lambda ctx, cfg: RequestNames(ctx, cfg.write_roots), "edited": lambda ctx, cfg: EditedFiles(ctx)}


@register("minimap")
class MiniMap(Hook):
    """The hook: the configured sources (`RunConfig.minimap_sources`, default the request alone), each at its moment."""

    name = "minimap"

    def __init__(self, ctx: HookContext, cfg):
        unknown = sorted(set(cfg.minimap_sources) - set(SOURCES))
        if unknown:
            raise ValueError(f"minimap_sources: unknown {unknown}; known {sorted(SOURCES)}")
        # D-108: on a project the contract reader cannot read (no Python) the map would call every name new: no lines at all
        self.sources = [SOURCES[s](ctx, cfg) for s in cfg.minimap_sources] if ctx.lang.contracts_live else []  # LANG-minimap: inert without a reader
        self.lines = next((s.lines for s in self.sources if isinstance(s, RequestNames)), [])

    def before_steps(self) -> str:
        return "\n\n".join(text for s in self.sources if (text := s.before_steps()))

    def tail(self) -> str:
        return "".join(s.tail() for s in self.sources)

    def report(self) -> dict:
        shown = [s.shown for s in self.sources if isinstance(s, EditedFiles)]
        return {"names": len(self.lines)} | ({"edited_prompts": shown[0]} if shown else {})


__all__ = ["EDITED_HEADING", "HEADING", "MAX_FILES", "MAX_NAMES", "EditedFiles", "MiniMap", "RequestNames", "SOURCES", "definitions",
           "edited_lines", "map_line", "minimap_lines", "request_names"]
