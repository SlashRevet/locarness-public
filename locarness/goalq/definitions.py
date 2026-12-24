"""D-217, what the fill prompt tells the model about a subject: its signature, and the definitions of the types it takes and returns.

Not a reader of its own: the definitions come from `namespan.definitions` (D-123, D-126: Rust items by their keywords, Python's by `ast`), the module of
a Rust path from `onboard.uses` (the crate's `[lib]` folder). A subject that is not there is said to be new; a definition that is cut is said to be cut.
"""
from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from ..namespan import definitions
from ..onboard.uses import _module_file, rust_crates

TYPE_KINDS = ("struct", "enum", "trait", "type", "union", "class")
STD = {"Vec", "Option", "Result", "String", "Self", "Some", "None", "Ok", "Err", "Box", "Arc", "Rc", "HashMap", "BTreeMap", "HashSet", "BTreeSet", "Path", "PathBuf",
       "Mutex", "Cow", "Default", "Clone", "Debug", "Serialize", "Deserialize", "Any", "List", "Dict", "Optional", "Tuple", "Set", "Iterable", "Callable", "True", "False"}
MAX_TYPES = 8  # definitions given besides the signature
MAX_LINES = 60  # lines of one definition given; a longer one is cut and says so
HEADER_LINES = 8
MAX_METHODS = 40  # public functions given per type; more are cut and the count is said
_NAME = re.compile(r"\b[A-Z][A-Za-z0-9_]*\b")
_PUB_FN = re.compile(r"^\s*pub\s+(?:(?:async|const|unsafe|extern\s+\"[^\"]*\")\s+)*fn\b")  # `pub(crate)` is no part of what an integration test can call
_SELF = re.compile(r"\(\s*(?:&(?:\s*'\w+)?\s*(?:mut\s+)?|mut\s+)?self\b")
_DERIVE = re.compile(r"#\[derive\([^\]]*\)\]", re.S)


@dataclass(frozen=True)
class SubjectInfo:
    subject: str
    signature: str | None  # None: the subject does not exist on the start state
    types: tuple[str, ...] = field(default_factory=tuple)  # names of the types the signature (or the request, for a new subject) names


class Definitions:
    """The definitions of a project's tracked files (`files`, workspace-relative) under `root`, Rust or Python by the project's own files."""

    def __init__(self, root: Path, files: set[str], language: str, max_methods: int = MAX_METHODS):
        self.root, self.files, self.language, self.max_methods = Path(root), set(files), language, max_methods
        self._methods: dict[str, list[tuple[str, int, int]]] | None = None
        self._symbols: dict[str, list[str]] | None = None
        self.crates = rust_crates(self.root, self.files) if language == "rust" else {}
        self._defs: dict[str, list] = {}
        self._types: dict[str, str] | None = None

    def _file_defs(self, rel: str) -> list:
        if rel not in self._defs:
            self._defs[rel] = definitions(rel, (self.root / rel).read_text(errors="replace", encoding="utf-8"))
        return self._defs[rel]

    def locate(self, subject: str) -> tuple[str, str] | None:
        """(file, definition name) of a subject path, when its module is a file of the project: Rust `crate::a::b::Type::method`, Python `a.b.func`."""
        if self.language == "rust":
            seg = subject.split("::")
            hit = _module_file(self.crates[seg[0]], seg[1:], self.files) if seg[0] in self.crates else None
            return (hit[0], ".".join(seg[1 + hit[1]:])) if hit and seg[1 + hit[1]:] else None
        seg = subject.split(".")
        for k in range(len(seg) - 1, 0, -1):
            base = "/".join(seg[:k])
            for cand in (f"{base}.py", f"{base}/__init__.py"):
                if cand in self.files:
                    return cand, ".".join(seg[k:])
        return None

    def _span(self, rel: str, name: str) -> tuple[int, int] | None:
        return next(((a, b) for n, _k, a, b, _p in self._file_defs(rel) if n == name), None)

    def header(self, rel: str, span: tuple[int, int]) -> str:
        """A definition's signature: its first line to the line that opens the body (`{` or a trailing `:`), at most HEADER_LINES lines."""
        lines = (self.root / rel).read_text(errors="replace", encoding="utf-8").splitlines()[span[0] - 1:span[1]]
        out = []
        for line in lines[:HEADER_LINES]:
            out.append(line.rstrip())
            if line.rstrip().endswith(("{", ":", ";")) or "{" in line:
                break
        if self.language == "rust" and "{" in out[-1]:
            out[-1] = out[-1].split("{", 1)[0].rstrip()  # the body's brace is not part of the signature
        return "\n".join(out)

    def describe(self, subject: str, request: str) -> SubjectInfo:
        """The subject's signature when it exists on the start state, else None; the types to define: from the signature, or for a new subject the type its
        path names and every type of the project the request names."""
        place = self.locate(subject)
        span = self._span(*place) if place else None
        if span:
            sig = self.header(place[0], span)
            return SubjectInfo(subject, sig, self.type_names(sig))
        owner = place[1].rpartition(".")[0] if place else ""  # `IssueTable` of `...::IssueTable::facet_counts`: the type the change adds a method to
        return SubjectInfo(subject, None, tuple(dict.fromkeys([*self.type_names(owner), *self.type_names(request)])))

    def type_names(self, text: str) -> tuple[str, ...]:
        found = [n for n in dict.fromkeys(_NAME.findall(text)) if n not in STD]
        return tuple(n for n in found if n in self.type_index())

    def module_path(self, rel: str) -> str:
        """The path a test imports a file's items by: Rust `rust_project::domain::issue` for `app/src/domain/issue/mod.rs` (the crate's name, then the file's place under its
        source folder; `mod`, `lib` and `main` add nothing), Python `pkg.mod` for `pkg/mod.py`. '' when the file is in no crate."""
        if self.language == "python":
            parts = rel.removesuffix(".py").split("/")
            return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        hits = [(len(folder), name, folder) for name, folder in self.crates.items() if rel.startswith(folder.rstrip("/") + "/")]
        if not hits:
            return ""
        _n, crate, folder = max(hits)
        parts = rel[len(folder.rstrip("/")) + 1:].removesuffix(".rs").split("/")
        return "::".join([crate, *([] if parts[-1] in ("lib", "main") and len(parts) == 1 else parts[:-1] if parts[-1] == "mod" else parts)])

    @property
    def _sep(self) -> str:
        return "." if self.language == "python" else "::"

    def exists(self, path: str) -> bool:
        """Whether the start state has a definition at this path (a function, a type, a method `crate::m::Type::method`)."""
        place = self.locate(path)
        return bool(place and self._span(*place))

    def path_of(self, name: str) -> str:
        """A type's full path as a test imports it (`rust_project::domain::issue::Issue`), from the file the reader found its definition in."""
        mod = self.module_path(self.type_index()[name])
        return f"{mod}{self._sep}{name}" if mod else name

    def paths_of(self, name: str) -> list[str]:
        """Every importable path of a public top-level type or function of this name, over the project's files in path order (a private item is no path)."""
        if self._symbols is None:
            self._symbols = {}
            for rel in sorted(f for f in self.files if f.endswith(".rs" if self.language == "rust" else ".py")):
                mod = self.module_path(rel)
                for n, kind, _a, _b, private in self._file_defs(rel):
                    if "." not in n and not private and kind in (*TYPE_KINDS, "function", "const", "static"):
                        self._symbols.setdefault(n, []).append(f"{mod}{self._sep}{n}" if mod else n)
        return self._symbols.get(name, [])

    def type_index(self) -> dict[str, str]:
        """type name -> the file that defines it (the first, in path order), over the project's source files of this language."""
        if self._types is None:
            suffix = ".rs" if self.language == "rust" else ".py"
            self._types = {}
            for rel in sorted(f for f in self.files if f.endswith(suffix)):
                for name, kind, _a, _b, _p in self._file_defs(rel):
                    if kind in TYPE_KINDS and "." not in name:
                        self._types.setdefault(name, rel)
        return self._types

    def _lines(self, rel: str) -> list[str]:
        return (self.root / rel).read_text(errors="replace", encoding="utf-8").splitlines()

    def _body(self, name: str) -> str:
        """The definition of a type as the file has it; one longer than MAX_LINES is cut and says how much."""
        rel = self.type_index()[name]
        a, b = self._span(rel, name)
        lines = self._lines(rel)[a - 1:b]
        shown = lines[:MAX_LINES]
        return "\n".join(shown) + (f"\n{self._mark} … ({len(lines) - len(shown)} more lines of {name} are not shown)" if len(lines) > len(shown) else "")

    @property
    def _mark(self) -> str:
        return "#" if self.language == "python" else "//"

    def derive_line(self, rel: str, first: int) -> str:
        """Rust: the `#[derive(..)]` attributes right above a type (a test needs to know whether `Debug` and `PartialEq` are there), one line; else ''."""
        lines, block, i = self._lines(rel), [], first - 2
        while i >= 0 and lines[i].strip() and not lines[i].strip().endswith((";", "}")):
            block.insert(0, lines[i].strip())
            i -= 1
        return " ".join(re.sub(r"\s+", " ", m) for m in _DERIVE.findall(" ".join(block))) if self.language == "rust" else ""

    def _method_index(self) -> dict[str, list[tuple[str, int, int]]]:
        """type name -> (file, first line, last line) of its public functions: Rust's `pub fn` in inherent impls (a trait impl's method has no `pub`, its
        trait is the type's derive or impl), Python's methods without a leading `_`; every file, in path order, each in source order."""
        if self._methods is None:
            self._methods = {}
            for rel in sorted(f for f in self.files if f.endswith(".rs" if self.language == "rust" else ".py")):
                lines = self._lines(rel)
                for name, kind, a, b, private in self._file_defs(rel):
                    owner, _, member = name.partition(".")
                    if kind == "method" and member and "." not in member and (_PUB_FN.match(lines[a - 1]) if self.language == "rust" else not private):
                        self._methods.setdefault(owner, []).append((rel, a, b))
        return self._methods

    def methods(self, name: str) -> tuple[list[str], int]:
        """(the signatures of the type's public functions, how many are not shown): those without a `self` parameter first (the ways to make one), then the
        rest; signature lines only, no body, no doc comment."""
        sigs = [textwrap.dedent(self.header(rel, (a, b))) for rel, a, b in self._method_index().get(name, ())]
        ordered = [x for x in sigs if not _SELF.search(x)] + [x for x in sigs if _SELF.search(x)]
        return ordered[:self.max_methods], max(0, len(ordered) - self.max_methods)

    def type_definition(self, name: str) -> str:
        """A type as the prompt shows it: its full path as a test imports it, its derive line, the definition as the file has it, then its public functions,
        constructors first."""
        derive = self.derive_line(self.type_index()[name], self._span(self.type_index()[name], name)[0])
        shown, left = self.methods(name)
        tail = f"\n{self._mark} public functions of {name}:\n" + "\n".join(shown) if shown else ""
        tail += f"\n{self._mark} … ({left} more public functions of {name} are not shown)" if left else ""
        return f"{self._mark} {self.path_of(name)}\n" + (derive + "\n" if derive else "") + self._body(name) + tail

    def related(self, names: tuple[str, ...], depth: int = 2) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """(the types to define, the types left out): those named, then, round by round up to `depth`, the types the definitions already chosen name (L2's
        `IssueTable` holds `Issue`, which holds `Severity`: a test builds all three), at most MAX_TYPES shown."""
        out, frontier = list(names), list(names)
        for _ in range(depth):
            new = [m for n in frontier for m in self.type_names(self._body(n)) if m not in out]
            out += list(dict.fromkeys(new))
            frontier = new
        return tuple(out[:MAX_TYPES]), tuple(out[MAX_TYPES:])


__all__ = ["Definitions", "SubjectInfo"]
