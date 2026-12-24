"""D-216 amendment (R-865): the source files a test file uses, so a test group's decision also touches them.

A group's decision touched only the file its tests sit in, so in a project that keeps its tests apart from its code (RustProject: `tests/`
beside `app/src/`) a session editing `extractor.rs` was told nothing about the tests that pin it. A test file uses a source file when:
- Rust: a `use` path (braces expanded) or an inline `crate_name::path` names the module file (`rust_project::features::issues::extractor::extract` is
  `app/src/features/issues/extractor.rs`, the longest prefix that is a file or a `mod.rs`); or the test file imports a name that a source file
  defines or `impl`s (`ViewerState` is `impl`ed in `navigation.rs`, which no path names). A crate is a `Cargo.toml` with its `[lib]` path.
- Python: `import a.b` and `from a.b import c` resolved to the project's own files (a package is its `__init__.py`; `from a import b` also
  tries `a/b.py`), relative imports by their level.
A Rust file that holds its own unit tests counts only the text from its `#[cfg(test)]` on, so what its code imports is not what its tests use.
Text only, over tracked files, no graph: the graph is optional (a project without graphify has none) and a test group must not depend on it. The
Rust name index follows the keyword list of `namespan.RUST_KINDS` and is built once per run. Bounded: at most `MAX_USED` files a group.
"""
from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path, PurePosixPath

MAX_USED = 12
_USE = re.compile(r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+([^;]+);")
_DEF = re.compile(r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:(?:async|const|unsafe|extern\s+\"[^\"]*\")\s+)*(?:fn|struct|enum|trait|type|const|static|union)\s+(\w+)")
_IMPL = re.compile(r"(?m)^\s*(?:unsafe\s+)?impl(?:\s*<[^>]*>)?\s+(?:[\w:<>, ]+?\s+for\s+)?([\w:]+)")


# -- Rust -----------------------------------------------------------------------------------------------
def expand_use(tree: str) -> list[list[str]]:
    """The paths of one `use` tree with its braces expanded: `a::{b, c::{d, e}}` is `a::b`, `a::c::d`, `a::c::e`; `as` aliases dropped."""
    tree = re.sub(r"\s+", " ", tree.strip())
    if "{" not in tree:
        path = [seg.strip() for seg in re.sub(r"\s+as\s+\w+$", "", tree).split("::") if seg.strip()]
        return [path] if path else []
    head, _, rest = tree.partition("{")
    prefix = [seg for seg in head.strip().rstrip(":").split("::") if seg]
    body, depth, parts, cur = rest[: rest.rindex("}")], 0, [], ""
    for ch in body:
        depth += ch == "{"
        depth -= ch == "}"
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    return [prefix + sub for part in [*parts, cur] if part.strip() for sub in expand_use(part)]


def rust_crates(root: Path, files: set[str]) -> dict[str, str]:
    """crate name -> the source folder of its library (`app/src` for a `[lib] path = "app/src/lib.rs"`), from every tracked Cargo.toml."""
    out = {}
    for f in sorted(files):
        if PurePosixPath(f).name != "Cargo.toml":
            continue
        try:
            data = tomllib.loads((root / f).read_text(errors="replace", encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            continue
        here = PurePosixPath(f).parent
        lib = data.get("lib") or {}
        name = (lib.get("name") or (data.get("package") or {}).get("name") or "").replace("-", "_")
        entry = here / (lib.get("path") or "src/lib.rs")
        if name and str(entry) in files:
            out[name] = str(entry.parent)
    return out


def _module_file(folder: str, segments: list[str], files: set[str]) -> tuple[str, int] | None:
    """(the file, how many segments it took) of the longest prefix of `segments` that is a module file under `folder`: `a/b.rs` or `a/b/mod.rs`."""
    for k in range(len(segments), 0, -1):
        base = "/".join([folder, *segments[:k]]) if folder not in ("", ".") else "/".join(segments[:k])
        for cand in (f"{base}.rs", f"{base}/mod.rs"):
            if cand in files:
                return cand, k
    return None


def _crate_of(rel: str, crates: dict[str, str]) -> str | None:
    """The crate a source file belongs to (the one whose source folder holds it); None for a test file outside every crate."""
    hit = [(len(folder), name) for name, folder in crates.items() if rel.startswith(folder.rstrip("/") + "/")]
    return max(hit)[1] if hit else None


def rust_names(source: str) -> set[str]:
    """The names a Rust file defines or `impl`s: functions, types, traits, constants, and the type of every `impl` block."""
    return set(_DEF.findall(source)) | {m.rsplit("::", 1)[-1] for m in _IMPL.findall(source)}


def rust_name_index(root: Path, files: set[str]) -> dict[str, set[str]]:
    """name -> the Rust files that define or `impl` it, over every tracked `.rs` file (built once per run)."""
    index: dict[str, set[str]] = {}
    for f in sorted(files):
        if f.endswith(".rs"):
            try:
                names = rust_names((root / f).read_text(errors="replace", encoding="utf-8"))
            except OSError:
                continue
            for n in names:
                index.setdefault(n, set()).add(f)
    return index


def rust_used(rel: str, source: str, files: set[str], crates: dict[str, str], index: dict[str, set[str]]) -> list[str]:
    """The source files a Rust file uses (see the module text), never itself, in path order, at most MAX_USED."""
    own = _crate_of(rel, crates)
    source = source[source.index("#[cfg(test)]"):] if "#[cfg(test)]" in source else source  # unit tests inside a source file: only their module uses what the tests use
    paths = [p for tree in _USE.findall(source) for p in expand_use(tree)]
    inline = [seg.split("::") for seg in re.findall(r"\b(?:%s)(?:::\w+)+" % "|".join(map(re.escape, [*crates, "crate"])), source)] if crates else []
    found: set[str] = set()
    names: set[str] = set()
    for path, imported in [(p, True) for p in paths] + [(p, False) for p in inline]:  # an inline path names modules; only a `use` names an item
        crate = path[0] if path[0] in crates else (own if path[0] == "crate" else None)
        if crate and (hit := _module_file(crates[crate], path[1:], files)):
            found.add(hit[0])
        if imported and crate and len(path) > 1 and path[-1] not in ("self", "*"):
            names.add(path[-1])
    for n in names:
        found |= index.get(n, set())
    return sorted(found - {rel})[:MAX_USED]


# -- Python ---------------------------------------------------------------------------------------------
def _py_module(parts: list[str], files: set[str]) -> str | None:
    base = "/".join(parts)
    return next((c for c in (f"{base}.py", f"{base}/__init__.py") if c in files), None)


def python_used(rel: str, source: str, files: set[str]) -> list[str]:
    """The project files a Python file imports, by `ast`; never itself."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split(".")
                found |= {f for k in range(len(parts), 0, -1) if (f := _py_module(parts[:k], files))}
        elif isinstance(node, ast.ImportFrom):
            base = list(PurePosixPath(rel).parent.parts)
            if node.level:
                base = base[: max(len(base) - (node.level - 1), 0)]
            mod = (node.module or "").split(".") if node.module else []
            head = (base if node.level else []) + [m for m in mod if m]
            if head and (f := _py_module(head, files)):
                found.add(f)
            found |= {f for a in node.names if (f := _py_module([*head, a.name], files))}
    return sorted(found - {rel})[:MAX_USED]


__all__ = ["MAX_USED", "expand_use", "python_used", "rust_crates", "rust_name_index", "rust_names", "rust_used"]
