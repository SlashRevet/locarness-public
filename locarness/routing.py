"""Rule routing for Claude's session: which coding rules reach it at a tool call (D-093 S9, R-009; the trial R-142, R-162).

Today's routing is by place: the first Read or Edit of a file in a domain names the rules weighing on that domain. Its
pieces live here, moved unchanged out of `tools/decision_guard.py` (R-162), so the live hook and the offline replay of
the coding-functions trial (docs/EXPERIMENTS.md, R-161) run the same code. The trial's other router routes by what the
session is doing: the coding functions of docs/FUNCTIONS.toml (R-154). Neither router is wired into a live hook beyond
the moved pieces; the replay compares them offline.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Iterator, Protocol

_PATH_IN_COMMAND = re.compile(r"\b((?:locarness|bench|spikes|tests|tools)/[\w/.-]+\.py)\b")
_SYMBOL = re.compile(r"^[A-Za-z_]\w*$")


def subjects(data: dict, root: Path) -> tuple[list[str], list[str]]:
    """(paths, symbols) a tool call is about, paths relative to `root`."""
    tool, args = data.get("tool_name", ""), data.get("tool_input") or {}
    paths, symbols = [], []
    if tool in ("Read", "Edit", "Write") and args.get("file_path"):
        p = Path(args["file_path"])
        rel = p.relative_to(root).as_posix() if p.is_absolute() and p.is_relative_to(root) else p.as_posix()
        paths.append(rel)
    elif tool in ("Grep", "Glob"):
        pattern = args.get("pattern", "") or ""
        if _SYMBOL.match(pattern):
            symbols.append(pattern)
    elif tool in ("Bash", "mcp__terminal__run_in_terminal"):
        paths += _PATH_IN_COMMAND.findall(args.get("command", "") or "")
    return sorted(set(paths)), sorted(set(symbols))


def new_domains(paths: list[str], dmap, seen: set[str]) -> Iterator[tuple[str, str]]:
    """(path, domain tag) for each domain these paths enter for the first time this session; marks it in `seen`
    (D-093 S8: once per domain per session)."""
    for p in paths:
        for tag in dmap.of_path(p):
            if f"domain:{tag}" in seen:
                continue
            seen.add(f"domain:{tag}")
            yield p, tag


@dataclass(frozen=True)
class Function:
    """One coding function of docs/FUNCTIONS.toml and how an event is recognised as it."""

    tag: str
    rules: tuple[str, ...]
    events: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    paths: tuple[str, ...] = ()
    commands: tuple[re.Pattern, ...] = ()
    after_red: bool = False
    edit_shrinks: bool = False

    def matches(self, event, red_before: bool) -> bool:
        if event.kind != "tool":
            return event.kind in self.events
        tool, args = event.data.get("tool_name", ""), event.data.get("tool_input") or {}
        if tool in self.tools:
            return True
        if tool in ("Edit", "Write", "NotebookEdit"):
            path = args.get("file_path", "") or ""
            if any(fnmatch(path, g) for g in self.paths):
                return True
            old, new = args.get("old_string", "") or "", args.get("new_string", "") or ""
            return self.edit_shrinks and tool == "Edit" and len(new) * 2 < len(old)
        command = event.command
        return bool(command) and any(c.search(command) for c in self.commands) and (red_before or not self.after_red)


class FunctionMap:
    """docs/FUNCTIONS.toml read once: the functions, and the rules CLAUDE.md always loads (R-155)."""

    def __init__(self, root: Path):
        data = tomllib.loads((root / "docs" / "FUNCTIONS.toml").read_text(encoding="utf-8"))
        self.loaded: frozenset[str] = frozenset(data.get("loaded", []))
        self.place_rules: frozenset[str] = frozenset(data.get("place_rules", []))  # one axis per rule (R-170)
        self.whole_place: dict[str, tuple[str, ...]] = {rid: tuple(g) for rid, g in data.get("whole_place", {}).items()}
        self.functions = [Function(f["tag"], tuple(f.get("rules", [])), tuple(f.get("events", [])),
                                   tuple(f.get("tools", [])), tuple(f.get("paths", [])),
                                   tuple(re.compile(c) for c in f.get("commands", [])),
                                   f.get("after_red", False), f.get("edit_shrinks", False))
                          for f in data.get("function", [])]

    def of(self, event, red_before: bool) -> list[Function]:
        return [f for f in self.functions if f.matches(event, red_before)]

    def place_wide(self, path: str) -> list[str]:
        """R-661: the rules governing every file of the place `path` lies in, whatever their rank in its domains."""
        return [rid for rid, globs in self.whole_place.items() if any(fnmatch(path, g) for g in globs)]


class RuleRouter(Protocol):
    """Which rules apply to an event, without state (R-167); `red_before` says whether the session's previous test command
    was red. When a rule is surfaced is the delivery's job."""

    name: str

    def applicable(self, event, red_before: bool) -> list[str]: ...


class PlaceRouter:
    """Today's routing (D-093 S9): a file in a domain brings the rules weighing on that domain (the live guard's pieces)."""

    name = "place"

    def __init__(self, root: Path, fmap: FunctionMap | None = None):
        from .domains import DomainMap
        from .rules import read_weights

        self.root, self.dmap, self.weights = root, DomainMap(root), read_weights(root)
        self.fmap = fmap or FunctionMap(root)

    def applicable(self, event, red_before: bool) -> list[str]:
        from .rules import pushed

        if event.kind != "tool":
            return []
        paths, _ = subjects(event.data, self.root)
        ranked = [rid for p in paths for tag in self.dmap.of_path(p) for rid, _ in pushed(self.weights, tag)]
        return ranked + [rid for p in paths for rid in self.fmap.place_wide(p) if rid not in ranked]  # PLACE-whole (R-661)


class FunctionRouter:
    """The trial's routing (R-142, R-154): an activity of a coding function brings that function's rules."""

    name = "function"

    def __init__(self, fmap: FunctionMap):
        self.fmap = fmap

    def applicable(self, event, red_before: bool) -> list[str]:
        return [rid for f in self.fmap.of(event, red_before) for rid in f.rules]


class Restricted:
    """A router limited to one axis's rules (R-169): `keep` decides which rule ids pass."""

    def __init__(self, router: RuleRouter, keep, name: str):
        self.router, self.keep, self.name = router, keep, name

    def applicable(self, event, red_before: bool) -> list[str]:
        return [rid for rid in self.router.applicable(event, red_before) if self.keep(rid)]


class Union:
    """Several routers as one: a rule applies when any of them says so (R-169)."""

    def __init__(self, routers: list[RuleRouter], name: str):
        self.routers, self.name = routers, name

    def applicable(self, event, red_before: bool) -> list[str]:
        return [rid for r in self.routers for rid in r.applicable(event, red_before)]


def split_router(root: Path, fmap: FunctionMap) -> Union:
    """One axis per rule (R-169, R-170): `place_rules` by place, every other rule by function."""
    on_place = fmap.place_rules.__contains__
    return Union([Restricted(PlaceRouter(root, fmap), on_place, "place-axis"),
                  Restricted(FunctionRouter(fmap), lambda rid: not on_place(rid), "function-axis")], "split")


class SessionOnce:
    """Today's delivery: a rule is surfaced at its first application in a session, never again."""

    name = "once"

    def due(self, rid: str, index: int, last: dict[str, int]) -> bool:
        return rid not in last


class AtMoment:
    """The moment delivery (R-167): a rule is surfaced when it applies, unless it was surfaced in the session's last K calls."""

    def __init__(self, k: int):
        self.k, self.name = k, f"moment{k}"

    def due(self, rid: str, index: int, last: dict[str, int]) -> bool:
        return rid not in last or index - last[rid] > self.k


Trace = dict[str, list[tuple[int, str]]]  # session -> (event index, rule id) at every surfacing


def replay(events: list, combos: list[tuple[RuleRouter, object]]) -> dict[str, Trace]:
    """Each (router, delivery) pair over the same events, in order; keyed "<router>×<delivery>"."""
    traces: dict[str, Trace] = {f"{r.name}×{d.name}": {} for r, d in combos}
    last: dict[tuple[str, str], dict[str, int]] = {}
    red: dict[str, bool] = {}
    for i, e in enumerate(events):
        for r, d in combos:
            key = f"{r.name}×{d.name}"
            mine = last.setdefault((key, e.session), {})
            for rid in dict.fromkeys(r.applicable(e, red.get(e.session, False))):
                if d.due(rid, i, mine):
                    mine[rid] = i
                    traces[key].setdefault(e.session, []).append((i, rid))
        if e.red is not None:
            red[e.session] = e.red
    return traces
