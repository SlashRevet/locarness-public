"""ONBOARD-1 unit 4 (D-107): the vocabulary's derived half, the project's public symbols as addresses.

PLAN §11's vocabulary measure (the locked terms; not built here, only this half of its data) has two sources: the names
an item states, and the symbols code derives from the workspace (public ones; since R-562 private ones too, marked
`private`, because `find` must reach them; MAP-7's prompt section will show the public ones). The initial run records the second for the whole
project: from the graph's symbol nodes (any language graphify parses: a
function node is labelled `name()`, a method `.name()`, a class by its name, a private one starts with `_`), and for
Python files from `contracts.public_signatures` as well, which knows the kind. Each term is an address (PRIN-3):
`sym:<module>.<Name>` with its file and the proposed domain. Written as `.locarness/vocabulary.json`; the prompt section
that shows terms to the model is a later, measured build.

D-126 point 1 (MAP-4's refresh, R-522): every term carries its lines where a reader knows them (`namespan.definitions`:
Python and Rust; the graph's start line otherwise), and after an accepted commit `refresh_vocabulary` re-derives the terms
of the files the commit touched, so the vocabulary is never older than the code.
"""
from __future__ import annotations

import json
import warnings
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from ..contracts import public_signatures
from ..namespan import definitions, is_private
from .domains import Proposal

VOCAB_FILE = Path(".locarness") / "vocabulary.json"


@dataclass(frozen=True)
class Term:
    address: str  # sym:sheet.refs.parse_ref
    name: str
    file: str
    kind: str  # class, function, method, field, symbol (when the graph alone knows it); Rust's own kinds since D-126;
    # D-129: variant (Rust), heading (a document's), key (a data file's)
    domain: str | None
    start: int | None = None  # D-126: the definition's first and last line, 1-based; None where no reader knows them
    end: int | None = None
    private: bool = False  # R-562: a name starting with `_`; recorded for `find`, MAP-7's locked terms show public ones


def _module(path: str) -> str:
    return path.rsplit(".", 1)[0].replace("/", ".")


def graph_terms(graph: dict, files: set[str], proposal: Proposal) -> list[Term]:
    """Public symbols from the graph's nodes of `files`: the file node itself and `_`-names are left out."""
    nodes = {n["id"]: n for n in graph["nodes"] if n.get("source_file") in files}
    owner = {l["target"]: nodes[l["source"]]["label"] for l in graph.get("links", [])
             if l.get("relation") == "method" and l.get("source") in nodes and l.get("target") in nodes}
    out = []
    for n in nodes.values():
        f, label = n["source_file"], n["label"]
        if label == Path(f).name:
            continue  # the file node
        name = label.lstrip(".").removesuffix("()")
        if name.startswith("__") and name.endswith("__"):
            continue  # dunders are not the project's names; private ones are kept and marked (R-562)
        kind = "method" if label.startswith(".") else ("function" if label.endswith("()") else _graph_kind(f, n.get("file_type", "")))
        qual = f"{owner[n['id']]}.{name}" if n["id"] in owner else name
        start = int(loc[1:]) if (loc := n.get("source_location", "")).startswith("L") and loc[1:].isdigit() else None
        out.append(Term(f"sym:{_module(f)}.{qual}", qual, f, kind, proposal.tag_of(f), start, private=is_private(qual)))
    first: dict[str, Term] = {}
    for t in sorted(set(out), key=lambda t: (t.file, t.address, t.start or 0)):  # VOCAB-stable: one term per address, its earliest line
        first.setdefault(t.address, t)
    return list(first.values())


CLASS_LANGUAGES = (".py", ".rs", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".c", ".h", ".cpp", ".hpp", ".cs", ".rb",
                   ".php", ".swift", ".lua", ".vue")  # where a graph node that is no function is a class (or a type)
KEY_FILES = (".json", ".toml", ".yaml", ".yml")


def _graph_kind(path: str, file_type: str) -> str:
    """D-129 (R-611): what a graph node that is neither a function nor a method is: a class in a source file, a heading in
    a document, a key in a data file, else a symbol the graph alone knows (never `class` for a markdown heading)."""
    suffix = Path(path).suffix.lower()
    if suffix in CLASS_LANGUAGES:
        return "class"
    if file_type == "document" or suffix in (".md", ".rst", ".txt"):
        return "heading"
    return "key" if suffix in KEY_FILES else "symbol"  # KIND-honest: a doc's or a data file's name is not a class


def python_terms(root: Path, files: set[str], proposal: Proposal) -> list[Term]:
    """The Python files' public signatures (kinds known), unreadable files skipped."""
    out = []
    for f in sorted(x for x in files if x.endswith(".py")):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)  # a foreign file's bad escape is its own business
                sigs = public_signatures((root / f).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError, UnicodeDecodeError):
            continue
        out += [Term(f"sym:{_module(f)}.{s.name}", s.name, f, s.kind, proposal.tag_of(f)) for s in sigs.values()]
    return out


def vocabulary(root: Path, graph: dict | None, files: set[str], proposal: Proposal) -> list[Term]:
    """Graph terms and Python terms merged by address; the Python kind wins where both know the symbol; lines added."""
    by_addr = {t.address: t for t in (graph_terms(graph, files, proposal) if graph else [])}
    by_addr.update({t.address: t for t in python_terms(root, files, proposal)})
    for f in sorted(x for x in files if x.endswith((".py", ".rs"))):  # R-562: every definition a reader finds, private ones too
        for t in file_terms(root, f, proposal.tag_of(f)):
            by_addr.setdefault(t.address, t)
    return with_lines(root, sorted(by_addr.values(), key=lambda t: (t.file, t.address)))


def with_lines(root: Path, terms: list[Term]) -> list[Term]:
    """Each term's first and last line from its file's reader (`namespan.definitions`), where the reader knows the name."""
    spans: dict[str, dict[str, tuple[int, int]]] = {}
    out = []
    for t in terms:
        if t.file not in spans:
            text = _read(root / t.file)
            spans[t.file] = {n: (a, b) for n, _, a, b, _ in definitions(t.file, text)} if text is not None else {}
        a, b = spans[t.file].get(t.name, (t.start, t.end))
        out.append(replace(t, start=a, end=b))
    return out


def file_terms(root: Path, rel: str, domain: str | None) -> list[Term]:
    """The terms of one file derived by code alone (no graph): its readers' definitions, Python's fields from its
    public signatures as well."""
    text = _read(root / rel)
    if text is None:
        return []
    out = {f"sym:{_module(rel)}.{n}": Term(f"sym:{_module(rel)}.{n}", n, rel, k, domain, a, b, private)
           for n, k, a, b, private in definitions(rel, text)}
    if rel.endswith(".py"):
        for t in python_terms(root, {rel}, _Fixed(domain)):
            out.setdefault(t.address, t)
    return sorted(out.values(), key=lambda t: t.address)


def refresh_vocabulary(root: Path, files: list[str]) -> int | None:
    """MAP-4's refresh (R-522, D-126 point 1): the terms of `files` re-derived from the code as it is now, added, changed
    and removed names alike; a file keeps the domain its terms had (else its folder's, else none). None when the project
    has no vocabulary (never onboarded); otherwise the number of terms that changed."""
    path = root / VOCAB_FILE
    if not path.is_file():
        return None
    old = [Term(**d) for d in json.loads(path.read_text(encoding="utf-8"))]
    new = refreshed_terms(root, old, files)
    write_vocabulary(root, new)
    return len(set(map(_key, new)) ^ set(map(_key, old)))


def refreshed_terms(root: Path, old: list[Term], files: list[str]) -> list[Term]:
    """MAP-4's refresh without the write: `old` with the terms of `files` re-derived from the code as it is now; a file
    keeps the domain its terms had (else its folder's, else none). Shared by the refresh after a commit and by `find`'s
    answers over a run's own edits (R-568, R-604)."""
    touched = set(files)
    keep = [t for t in old if t.file not in touched]
    domains = {t.file: t.domain for t in old}
    folders = {str(Path(t.file).parent): t.domain for t in old if t.domain}
    fresh = [t for f in sorted(touched) for t in file_terms(root, f, domains.get(f) or folders.get(str(Path(f).parent)))]
    new = sorted(keep + fresh, key=lambda t: (t.file, t.address))  # VOCAB-refresh: the touched files' terms re-derived
    return new


def _key(t: Term) -> tuple:
    return t.address, t.kind, t.start, t.end, t.private


class _Fixed:
    """A proposal stand-in that gives every file one domain (the refresh keeps a file's domain)."""

    def __init__(self, domain: str | None):
        self.domain = domain

    def tag_of(self, path: str) -> str | None:
        return self.domain


def _read(p: Path) -> str | None:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def write_vocabulary(root: Path, terms: list[Term]) -> Path:
    path = root / VOCAB_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([asdict(t) for t in terms], indent=0) + "\n", encoding="utf-8")
    return path


__all__ = ["VOCAB_FILE", "Term", "file_terms", "graph_terms", "python_terms", "refresh_vocabulary", "refreshed_terms", "vocabulary", "with_lines", "write_vocabulary"]
