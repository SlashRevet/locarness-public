"""VIEW-1 (D-072): the file view, what the model sees of the workspace's files and how a read is answered.

The run's prompt shows files under "Current files" and the `read_file` action answers with a file's text;
both go through one `FileView`, so the policy "what does the model see of a file" lives in one place and a
variant is a class, never a flag inside the loop (CLAUDE.md "Structure").

Views (chosen by `RunConfig.file_view`):
    clipped   today's behaviour (D-012..D-060): files under the shown roots, each clipped to `file_clip`
              characters; a read answers with the whole text, which the step history then clips to
              `result_clip` (the read loop's cause, read in full on 2026-10-06; D-072)
    whole     the model never receives a truncated copy of what it asked for: a read answers with the
              whole file once and pins it under "Current files" for the rest of the run (the history
              shows that read as one line); a file above the cap is answered with its size and its
              top-level names; `read_part(path, part)` answers a line range or one function or class
              by name; read answers stay whole in the history, everything else is clipped as before.
    edited    D-096 (dark): the whole view, and a file the run itself edited is shown and answered whole up to twice
              the cap in every prompt shape but the last resort (R-558), there too once the model has read it (R-551);
              in the last resort, or above twice the cap, its pointer names the run's edits by line
"""
from __future__ import annotations

import ast
import difflib
import re
from pathlib import Path
from typing import Callable

from .actions import Action
from .namespan import C_EXTS, MEMBER_KINDS, c_span, definitions, not_found, rust_span
from .run_types import StepView
from .sandbox import clip
from .workspace import dir_entries, files_under, read_text

MAX_LISTED = 20  # entries named when a missed read lists its directory
MAX_DEFS_LISTED = 40  # definitions a too-big file's pointer names with their lines (D-126 point 3); the rest counted
LAST_RESORT_FILES = 3  # the prompt's last shape shows this many files (run_prompt.build); D-096 cuts own edits back only there (R-558)
_RANGE = re.compile(r"^\s*(\d+)\s*-\s*(\d+)\s*$")
READ_PART = Action("read_part", "show a part of a workspace file: `part` is a line range like `12-40` or the name of a function or class",
                   {"path": "string", "part": "string"})


class FileView:
    """The interface: one object per run, built once the workspace and the shown roots are known."""

    name = ""

    def __init__(self, ws: Path, roots: list[str], cfg):
        self.ws, self.roots, self.cfg = ws, roots, cfg

    def shown(self, file_clip: int, max_files: int | None = None) -> str:
        """The "Current files" section of the prompt."""
        raise NotImplementedError

    def read(self, rel: str, p: Path) -> str:
        """The answer to `read_file` for the workspace path `rel` (resolved to `p`, already checked)."""
        raise NotImplementedError

    def actions(self) -> list[Action]:
        """Extra actions this view offers (added to the step schema)."""
        return []

    def handle(self, name: str, args: dict, p: Path | str) -> str | None:
        """Answer one of the view's own actions (`p`: the checked path, or the refusal text); None otherwise."""
        return None

    def keep(self, action: str, result: str) -> str:
        """The result as the step history keeps it (today: clipped to `result_clip`)."""
        return clip(result, self.cfg.result_clip)

    def collapse(self, step: StepView, latest: bool) -> str | None:
        """A one-line stand-in for a step in the history, or None to render it as usual. Never for the latest
        step: the answer to a read is the content, and a pointer instead of content makes the model ask again
        (READ-2, D-056; seen again in VIEW-1's first run, D-072)."""
        return None

    def on_resume(self, steps: list[StepView]) -> None:
        """Rebuild the view's state from the stored steps after a restart."""

    def on_write(self, rel: str, before: str | None) -> None:
        """The run wrote `rel`, whose text before the write was `before` (None: a new file)."""

    def inventory(self) -> str:
        """INV-1 (D-084): the files under `cfg.list_roots`, named but never shown, so the model knows which tests exist.
        Read in full (pl-regress3-r1 E08 and E19): "check what other tests exist" looped on `run_tests` because the
        prompt showed one of the workspace's test files and nothing named the others."""
        lines = []
        for root in self.cfg.list_roots:
            names = [p.relative_to(self.ws).as_posix() for p in files_under(self.ws, [root]) if p.name != "__init__.py"]
            if names:
                shown = self.shown_above()
                lines.append(f"Files in {root}/ (read_file shows one): " + ", ".join(n + (" (shown above)" if n in shown else "") for n in names))
        return "\n".join(lines)

    def shown_above(self) -> set[str]:
        """The listed paths the current files section shows, as the inventory marks them: the show roots."""
        return set(self.roots)


class ClippedView(FileView):
    """Today's view: every file under the roots, clipped per file; a read answers with the whole text."""

    name = "clipped"

    def shown(self, file_clip: int, max_files: int | None = None) -> str:
        listing, shown = [], []
        for i, p in enumerate(files_under(self.ws, self.roots)):
            rel = p.relative_to(self.ws)
            text = read_text(p)
            if text is None:
                continue
            if max_files is not None and i >= max_files:
                listing.append(str(rel))
                continue
            shown.append(f"## {rel}\n```\n{clip(text, file_clip)}\n```")
        if listing:
            shown.append("Not shown (use read_file): " + ", ".join(listing))
        return "\n\n".join(shown) or "(no files yet)"

    def read(self, rel: str, p: Path) -> str:
        text = read_text(p) if p.is_file() else None
        if text is not None:
            return text
        miss = f"no such text file: {rel}" + (" (binary file — cannot be read as text; do not re-read)" if p.is_file() else "")
        return f"{miss}. {listing(self.ws, p.parent)}" if self.cfg.list_dir_on_miss else miss


class WholeView(ClippedView):
    """VIEW-1 (D-072): the model never receives a truncated copy of what it asked for."""

    name = "whole"

    def __init__(self, ws: Path, roots: list[str], cfg):
        super().__init__(ws, roots, cfg)
        self.cap = cfg.file_clip  # a file up to this many characters is shown and answered whole
        self.pinned: list[str] = []  # workspace-relative paths read so far, shown whole from then on
        self.ranking = None  # D-116 (FEED-1): set by the run; orders the files when the view must cut, never otherwise

    def shown(self, file_clip: int, max_files: int | None = None) -> str:
        """Files under the roots and the pinned ones, each whole or, above the cap, listed by size and names:
        nothing the model sees here is ever a cut copy (D-072)."""
        paths = [p.relative_to(self.ws).as_posix() for p in files_under(self.ws, self.roots)]
        paths += [rel for rel in self.pinned if rel not in paths and (self.ws / rel).is_file()]
        cutting = max_files is not None and self.ranking is not None
        if cutting:  # FEED-1-cut: under a cut the ranking says which files are whole; under budget the path order stays
            sizes = {rel: (self.ws / rel).stat().st_size for rel in paths if (self.ws / rel).is_file()}
            paths = self.ranking.order(paths, self.pinned, sizes)
        shown, listing, big = [], [], []
        for i, rel in enumerate(paths):
            text = read_text(self.ws / rel)
            if text is None:
                continue
            if len(text) > self._limit(rel, max_files):
                big.append(self._too_big(rel, text))
            elif max_files is not None and i >= max_files and rel not in self.pinned:
                listing.append(rel)
            elif cutting and self.ranking.is_other(rel) and rel not in self.pinned:
                listing.append(rel)  # FEED-1-other: an asset or a doc is never whole while source files are cut
            else:
                shown.append(f"## {rel}\n```\n{text}\n```")
        if listing:
            shown.append("Not shown (use read_file): " + ", ".join(listing))
        shown += [f"## {b.split(' has ', 1)[0]}\n{b}" for b in big]
        return "\n\n".join(shown) or "(no files yet)"

    def read(self, rel: str, p: Path) -> str:
        text = read_text(p) if p.is_file() else None
        if text is None:
            return super().read(rel, p)
        if len(text) > self._limit(rel, None):
            return self._too_big(rel, text)
        if rel not in self.pinned:
            self.pinned.append(rel)
        return text

    def _limit(self, rel: str, max_files: int | None) -> int:
        """The most characters `rel` may have to be shown or answered whole in the prompt shape that shows `max_files`
        files (None: every file; a read's answer)."""
        return self.cap

    def _too_big(self, rel: str, text: str) -> str:
        return (f"{rel} has {len(text.splitlines())} lines ({len(text)} chars), too big to show whole; "
                f"use read_part with a line range (`12-40`) or a name" + defs_line(rel, text))

    def shown_above(self) -> set[str]:
        """D-101: with `inventory_marks_read`, also the files a read pinned, shown whole from then on; without it the
        line calls a shown file unshown (R-191: every E08 prompt after the first read of a test file)."""
        return super().shown_above() | (set(self.pinned) if self.cfg.inventory_marks_read else set())

    def actions(self) -> list[Action]:
        return [READ_PART]

    def handle(self, name: str, args: dict, p: Path | str) -> str | None:
        if name != READ_PART.name:
            return None
        if isinstance(p, str):
            return p
        text = read_text(p) if p.is_file() else None
        if text is None:
            return f"no such text file: {args['path']}" + (" (binary file — cannot be read as text; do not re-read)" if p.is_file() else "")
        return read_part(args["path"], text, args["part"], self.cap, numbered=self.cfg.numbered_parts)

    def keep(self, action: str, result: str) -> str:
        """The result as the step history keeps it. Reads are whole (VIEW-1); test results are code-built digests,
        bounded by construction (D-083); everything else is clipped to `result_clip`."""
        return result if action in ("read_file", READ_PART.name, "run_tests", "done", "read_ref", "find_symbol", "grep") else clip(result, max(self.cfg.result_clip, 8000) if action.startswith(("c_", "run_")) else self.cfg.result_clip)

    def collapse(self, step: StepView, latest: bool) -> str | None:
        path = step.args.get("path", "")
        if latest or step.action != "read_file" or path not in self.pinned or step.result.startswith("no such"):
            return None
        return f"[{step.n}] read_file {path} -> shown whole under Current files"

    def on_resume(self, steps: list[StepView]) -> None:
        for s in steps:
            path = s.args.get("path", "")
            if s.action == "read_file" and path and not s.result.startswith(("no such", f"{path} has ")) and path not in self.pinned:
                self.pinned.append(path)


def defs_line(rel: str, text: str) -> str:
    """D-126 point 3 (R-554, R-560): a file too big to show names its definitions with their lines, so one `read_part`
    reaches the right one; Python and Rust alike (a too-big Rust file named none before); "" where no reader knows the
    language. Items only: a struct's fields and an enum's variants stay out (R-614, D-129), so they never push the
    file's functions out of the bounded list; `find` and `read_part` by name reach them."""
    defs = [d for d in definitions(rel, text) if d[1] not in MEMBER_KINDS]  # DEFS-items: the pointer lists items, not members
    if not defs:
        return ""
    shown = ", ".join(f"{n} {a}-{b}" for n, _, a, b, _ in defs[:MAX_DEFS_LISTED])  # DEFS-pointer: the pointer names the definitions
    more = f" and {len(defs) - MAX_DEFS_LISTED} more (read_part by name)" if len(defs) > MAX_DEFS_LISTED else ""
    return f". Definitions: {shown}{more}"


class EditedView(WholeView):
    """D-096 (dark, `file_view="edited"`): the model keeps sight of what it has just written. A file the run itself
    edited is shown and answered whole up to twice the cap in every prompt shape but the last resort (R-558: on a real
    project every prompt cuts files, and a file that fits is read whole, R-554), and there too once the model has read it
    (R-551: a pin is never contradicted by a pointer, D-101); an unread own edit in the last resort, or one above twice the
    cap, gets a pointer naming where the run's edits are, so one `read_part` reaches them. Files the run did not edit keep
    the cap."""

    name = "edited"

    def __init__(self, ws: Path, roots: list[str], cfg):
        super().__init__(ws, roots, cfg)
        self.edited: dict[str, str | None] = {}  # workspace-relative path -> its text before the run's first write

    def on_write(self, rel: str, before: str | None) -> None:
        self.edited.setdefault(rel, before)

    def _limit(self, rel: str, max_files: int | None) -> int:
        last_resort = max_files is not None and max_files <= LAST_RESORT_FILES
        if rel in self.edited and (not last_resort or rel in self.pinned):  # R-558: whole in every shape but the last resort; R-551: a read one in every shape
            return 2 * self.cap  # EDITED-whole: an own edit stays whole up to twice the cap
        return self.cap

    def _too_big(self, rel: str, text: str) -> str:
        places = edited_places(rel, self.edited[rel], text) if rel in self.edited else ""
        return super()._too_big(rel, text) + places

    def on_resume(self, steps: list[StepView]) -> None:
        super().on_resume(steps)
        for s in steps:
            if s.action in ("write_file", "append_file", "replace") and (path := s.args.get("path")):
                self.edited.setdefault(path, None)  # the text before is gone after a restart: whole up to the cap, no places


def edited_places(rel: str, before: str | None, text: str) -> str:
    """Where the run's edits are in the file's current text: the changed line ranges, and for Python the top-level
    definitions they fall in (`. The run's own edits: lines 88-95, 140-162 (in dependents 140-170)`); "" without them."""
    ranges = changed_ranges(before or "", text) if before is not None else []
    if not ranges:
        return ""
    out = ". The run's own edits: lines " + ", ".join(f"{a}-{b}" for a, b in ranges)  # EDITED-places: the pointer names the edits
    if rel.endswith(".py"):
        spans = _top_level_spans(text)
        hit = [f"{n} {a}-{b}" for n, a, b in spans if any(a <= e and s <= b for s, e in ranges)]
        out += f" (in {', '.join(hit)})" if hit else ""
    return out


def changed_ranges(before: str, after: str, join: int = 3) -> list[tuple[int, int]]:
    """The 1-based line ranges of `after` that differ from `before` (an insertion or a change; a pure deletion marks the
    line after it), ranges closer than `join` lines merged."""
    out: list[tuple[int, int]] = []
    ops = difflib.SequenceMatcher(None, before.splitlines(), after.splitlines(), autojunk=False).get_opcodes()
    for tag, _, _, j1, j2 in ops:
        if tag == "equal":
            continue
        a, b = j1 + 1, max(j2, j1 + 1)
        if out and a - out[-1][1] <= join:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def _top_level_spans(source: str) -> list[tuple[str, int, int]]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    return [(n.name, *_lines(n)) for n in tree.body if isinstance(n, _DEFS)]


_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def top_level_names(source: str) -> list[str]:
    """A module's top-level functions and classes in order, a class with its public methods as
    `Class(method, method)`; [] when the source does not parse."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    out = []
    for n in tree.body:
        if isinstance(n, ast.ClassDef):
            methods = [m.name for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("_")]
            out.append(f"{n.name}({', '.join(methods)})" if methods else n.name)
        elif isinstance(n, _DEFS):
            out.append(n.name)
    return out


GUTTER = "│ "  # D-121: between a numbered line's number and its text; never part of the file


def read_part(rel: str, text: str, part: str, cap: int, numbered: bool = False) -> str:
    """A line range (`12-40`, 1-based, inclusive) or a top-level function or class by name, with its place named; with
    `numbered` (D-121, dark) each line carries its number in a gutter (`168│ out.push(…)`), the cap read on the file's text."""
    lines = text.splitlines()
    note = ""
    if m := _RANGE.match(part):
        a, b = int(m.group(1)), int(m.group(2))
        if not 1 <= a <= len(lines) or b < a:
            return f"{rel} has {len(lines)} lines; `{part}` is not a range inside it"
        if b > len(lines):  # VIEW-1-range: a range past the end answers the lines that exist (L3 on RustProject: a refusal cost a step)
            note, b = f"{rel} has {len(lines)} lines, so `{part}` ends there; ", len(lines)
    else:
        sym = re.sub(r"^(?:async\s+)?(?:def|class|fn)\s+", "", part.strip()).split("(")[0]
        span = _span_of(text, sym) if rel.endswith(".py") else rust_span(text, sym) if rel.endswith(".rs") else c_span(text, sym) if rel.endswith(C_EXTS) else None
        if span is None and not rel.endswith(".py"):  # LOOKUP-1 (D-123): never "none" from a reader that cannot read the file
            return not_found(rel, text, part)
        if span is None:
            return f"{rel} has no function, class, or method named {part!r}; it has: {', '.join(top_level_names(text)) or 'none'}"
        a, b = span
    body = "\n".join(lines[a - 1:b])
    if len(body) > cap:
        return f"{note}lines {a}-{b} of {rel} are {len(body)} chars, more than the {cap} the view shows at once; ask for a smaller range"
    if numbered:
        body = "\n".join(f"{n}{GUTTER}{line}" for n, line in enumerate(lines[a - 1:b], a))
    return f"{note}lines {a}-{b} of {rel}:\n{body}"


def _span_of(source: str, name: str) -> tuple[int, int] | None:
    """Lines of a top-level function or class, or of a method (`Class.method` or the bare method name,
    first class that has it); decorators included. None when there is no such definition."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    cls, _, member = name.rpartition(".")
    for n in tree.body:
        if not isinstance(n, _DEFS):
            continue
        if n.name == name:
            return _lines(n)
        if isinstance(n, ast.ClassDef) and (not cls or n.name == cls):
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name == member:
                    return _lines(m)
    return None


def _lines(n: ast.AST) -> tuple[int, int]:
    start = min([n.lineno] + [d.lineno for d in n.decorator_list])
    return start, n.end_lineno or n.lineno


def listing(ws: Path, d: Path) -> str:
    """A missed read's directory listing (D-067, `list_dir_on_miss`): the visible entries, at most MAX_LISTED."""
    rel = d.relative_to(ws).as_posix() if d.is_relative_to(ws) else str(d)
    entries = dir_entries(ws, d)
    if entries is None:
        return f"no such directory: {rel}"
    shown = ", ".join(entries[:MAX_LISTED]) + (", …" if len(entries) > MAX_LISTED else "")
    return f"Files in {rel}: {shown or '(empty)'}"


VIEWS: dict[str, Callable[..., FileView]] = {ClippedView.name: ClippedView, WholeView.name: WholeView, EditedView.name: EditedView}


def make_view(name: str, ws: Path, roots: list[str], cfg) -> FileView:
    if name not in VIEWS:
        raise ValueError(f"unknown file view {name!r}; known: {sorted(VIEWS)}")
    return VIEWS[name](ws, roots, cfg)


__all__ = ["GUTTER", "READ_PART", "VIEWS", "ClippedView", "EditedView", "FileView", "WholeView", "changed_ranges", "edited_places", "listing",
           "make_view", "read_part", "top_level_names"]
