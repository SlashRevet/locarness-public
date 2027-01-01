"""LOOKUP-1's first form (D-123, R-520): a name lookup in a file never answers "none" with confidence.

`read_part(path, part)` by name parsed every file with Python's `ast`, so on a Rust file it answered "has no function, class,
or method named 'severity_to_str'; it has: none" while the function sat at line 1121 (L9 on RustProject, 2026-10-13). This module
answers for the languages it can read and, where it finds no definition, says what it searched and where the name occurs:

- Rust (`.rs`): a line that defines the name by Rust's keywords (`fn`, `struct`, `enum`, `trait`, `type`, `const`, `static`,
  `mod`, `macro_rules!`) or an `impl` of it; `Type.method` looks for the method inside an `impl` of `Type`; the span runs to the
  brace that closes the definition (strings, chars and comments skipped), or to its `;`.
- Any other file that is not Python: no definition reader; only the lines where the name occurs.

Python keeps `fileview._span_of` (its `ast`), unchanged.
"""
from __future__ import annotations

import ast
import re

RUST_KINDS = "fn, struct, enum, trait, impl, type, const, static, mod, macro_rules!"
C_EXTS = (".c", ".h", ".cc", ".cpp", ".hpp")
MAX_LINES_LISTED = 12
_C_KW = {"if", "for", "while", "switch", "else", "return", "sizeof", "typeof"}
_C_FN = re.compile(r"^(?:static\s+|inline\s+|extern\s+)*(?:const\s+)?(?:unsigned\s+|signed\s+)?(?:struct\s+|enum\s+)?[A-Za-z_][\w\s\*]+?\b([A-Za-z_]\w*)\s*\([^;]*$")

_RUST_DEF = r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:(?:default|async|const|unsafe|extern\s+\"[^\"]*\")\s+)*(?:fn|struct|enum|trait|type|const|static|mod|union)\s+{name}\b"
_RUST_MACRO = r"^\s*macro_rules!\s+{name}\b"
_RUST_IMPL = r"^\s*(?:unsafe\s+)?impl\b(?:\s*<[^>]*>)?\s+(?:[\w:<>, ]+\s+for\s+)?(?:[\w:]+::)?{name}\b"


def rust_span(text: str, name: str) -> tuple[int, int] | None:
    """1-based lines of the Rust definition `name` (or `Type.method`), None when no line defines it."""
    lines = text.splitlines()
    owner, _, member = name.rpartition(".")
    if owner:
        impl = _first(lines, _RUST_IMPL.format(name=re.escape(owner)), 0, len(lines))
        while impl is not None:
            end = _block_end(lines, impl)
            found = _first(lines, _RUST_DEF.format(name=re.escape(member)), impl + 1, end)
            if found is not None:
                return found + 1, _block_end(lines, found) + 1
            impl = _first(lines, _RUST_IMPL.format(name=re.escape(owner)), end + 1, len(lines))
        return None
    for pattern in (_RUST_DEF, _RUST_MACRO, _RUST_IMPL):
        found = _first(lines, pattern.format(name=re.escape(name)), 0, len(lines))
        if found is not None:
            return found + 1, _block_end(lines, found) + 1
    return None


_ANY_DEF = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:(?:default|async|const|unsafe|extern\s+\"[^\"]*\")\s+)*(fn|struct|enum|trait|type|const|static|mod|union)\s+([A-Za-z_]\w*)")
_ANY_MACRO = re.compile(r"^\s*macro_rules!\s+([A-Za-z_]\w*)")
_ANY_IMPL = re.compile(r"^\s*(?:unsafe\s+)?impl\b(?:\s*<[^>]*>)?\s+(?:[\w:<>, ]+\s+for\s+)?(?:[\w:]+::)?([A-Za-z_]\w*)")
_PUB = re.compile(r"^\s*pub\b")
_BODY_KINDS = ("fn", "struct", "enum", "union", "const", "static", "type")  # skipped after their own line (members: rust_members)
_MEMBER_KINDS = ("struct", "union", "enum")  # D-129: their fields or variants enter the vocabulary
MEMBER_KINDS = ("field", "variant")  # the kinds `rust_members` gives (a too-big file's pointer leaves them out, R-614)
_FIELD = re.compile(r"^\s*(?P<pub>pub(?:\([^)]*\))?\s+)?(?P<name>[a-z_][A-Za-z0-9_]*)\s*:(?!:)")
_VARIANT = re.compile(r"^\s*(?P<name>[A-Z][A-Za-z0-9_]*)\s*(?:[({,=]|$)")


def definitions(rel: str, text: str) -> list[tuple[str, str, int, int, bool]]:
    """Every definition a reader finds in the file, as (name, kind, first line, last line), 1-based: Python's top-level
    functions and classes and their methods (`Class.method`) by `ast`; Rust's items by its keywords, a function inside an
    `impl` as `Type.method` (D-126 point 1: the vocabulary's lines), each with its `private` mark (R-562: private names
    are kept, GameCodebase's decisions point at them): Python's `_x`, Rust's item without `pub` (a trait impl's method takes
    the trait's visibility, so it is not marked); dunders (`__init__`) left out; any other language: [] (no reader)."""
    if rel.endswith(".py"):
        return _py_definitions(text)
    if rel.endswith(".rs"):
        return rust_definitions(text)
    return c_definitions(text) if rel.endswith(C_EXTS) else []


def c_definitions(text: str) -> list[tuple[str, str, int, int, bool]]:
    """Top-level C/C++ function definitions with 1-based brace spans for `defs_line` and `read_part`."""
    lines, out, i = text.splitlines(), [], 0
    while i < len(lines):
        line = lines[i]
        if not line or line[0].isspace() or line.startswith(("#", "/", "*")):
            i += 1
            continue
        m = _C_FN.match(line)
        if m and m.group(1) not in _C_KW:
            name = m.group(1)
            j = i
            while j < min(len(lines), i + 6) and "{" not in _code_chars(lines[j]) and ";" not in _code_chars(lines[j]):
                j += 1
            if j < len(lines) and "{" in _code_chars(lines[j]):
                end = _block_end(lines, i)
                out.append((name, "function", i + 1, end + 1, line.startswith("static ")))
                i = end + 1
                continue
        i += 1
    return out


def c_span(text: str, name: str) -> tuple[int, int] | None:
    """1-based lines of the C/C++ function `name`, None if not defined."""
    for n, _k, a, b, _priv in c_definitions(text):
        if n == name:
            return a, b
    return None


def rust_definitions(text: str) -> list[tuple[str, str, int, int, bool]]:
    lines, out, owners, i = text.splitlines(), [], [], 0
    while i < len(lines):
        owners = [o for o in owners if o[1] >= i]
        if m := _ANY_IMPL.match(lines[i]):
            owners.append((m.group(1), _block_end(lines, i), " for " in _code_chars(lines[i])))
            i += 1
            continue
        m, mac = _ANY_DEF.match(lines[i]), _ANY_MACRO.match(lines[i])
        if m or mac:
            kind, name = (m.group(1), m.group(2)) if m else ("macro", mac.group(1))
            end = _block_end(lines, i)
            method = bool(owners) and kind == "fn"
            if not _dunder(name):  # DEFS-rust: every item with its span, a method under its type
                private = not _PUB.match(lines[i]) and not (method and owners[-1][2])  # R-562: Rust's privacy is `pub`
                out.append((f"{owners[-1][0]}.{name}" if method else name, "method" if method else ("function" if kind == "fn" else kind),
                            i + 1, end + 1, private))
                if kind in _MEMBER_KINDS:
                    out += rust_members(lines, i, end, kind, name, private)
            if kind in _BODY_KINDS:
                i = end + 1
                continue
        i += 1
    return out


def _py_definitions(text: str) -> list[tuple[str, str, int, int, bool]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    out = []
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not _dunder(n.name):
            out.append((n.name, "class" if isinstance(n, ast.ClassDef) else "function", *_py_lines(n), is_private(n.name)))
            if isinstance(n, ast.ClassDef):
                out += [(f"{n.name}.{m.name}", "method", *_py_lines(m), is_private(m.name) or is_private(n.name)) for m in n.body
                        if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not _dunder(m.name)]
    return out


def _dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__")


def is_private(name: str) -> bool:
    """A name's last part starts with `_` (R-562: kept in the vocabulary, marked)."""
    return name.rpartition(".")[2].startswith("_")


def _py_lines(n: ast.AST) -> tuple[int, int]:
    return min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])]), n.end_lineno or n.lineno


def occurrences(text: str, name: str) -> list[int]:
    """1-based lines where the name's last part occurs as a word."""
    word = re.compile(rf"\b{re.escape(name.rpartition('.')[2])}\b")
    return [n for n, line in enumerate(text.splitlines(), 1) if word.search(line)]


def not_found(rel: str, text: str, name: str) -> str:
    """The answer when no definition is found: what was searched, and where the name occurs (LOOKUP-1)."""
    lines = occurrences(text, name)
    searched = (f"{rel} has no definition named {name!r} by Rust's keywords ({RUST_KINDS}; searched its "
                f"{len(text.splitlines())} lines)" if rel.endswith(".rs") else
                f"names are read in Python and Rust files only, so {rel} was searched as text for {name!r}")
    if not lines:
        return f"{searched}; the name does not occur in it"
    shown = ", ".join(map(str, lines[:MAX_LINES_LISTED])) + (f" and {len(lines) - MAX_LINES_LISTED} more" if len(lines) > MAX_LINES_LISTED else "")
    return f"{searched}; the name occurs at line{'s' if len(lines) > 1 else ''} {shown} (read_part with a line range shows them)"


def rust_members(lines: list[str], start: int, end: int, kind: str, owner: str, owner_private: bool) -> list[tuple[str, str, int, int, bool]]:
    """D-129 (R-611, R-613): a struct's or union's named fields and an enum's variants as `Type.member`, read on the lines
    that start at the body's own depth (a nested type, a tuple variant's types and a struct-like variant's fields lie
    deeper); attributes and doc comments match nothing. A field without `pub` is private; a variant is as visible as its
    enum. A tuple struct has no field names: nothing."""
    rx, member = (_VARIANT, "variant") if kind == "enum" else (_FIELD, "field")
    out, depth, opened = [], 0, False
    for i in range(start, end + 1):
        code = _code_chars(lines[i])
        if opened and depth == 1 and i > start and (m := rx.match(code)):  # DEFS-members: the body's own lines only
            name = m.group("name")
            out.append((f"{owner}.{name}", member, i + 1, i + 1, owner_private if member == "variant" else not m.group("pub")))
        for ch in code:
            if ch in "{([":
                depth, opened = depth + 1, opened or ch == "{"
            elif ch in "})]":
                depth -= 1
        if not opened and depth == 0 and ";" in code:
            break  # `struct S;` or a tuple struct: no named members
    return out


def _first(lines: list[str], pattern: str, start: int, stop: int) -> int | None:
    rx = re.compile(pattern)
    return next((i for i in range(start, min(stop, len(lines))) if rx.match(lines[i])), None)


def _block_end(lines: list[str], start: int) -> int:
    """0-based line of the brace closing the block that opens at or after `start`, or of a `;` before any brace that is
    not inside brackets or parentheses (`-> [Color32; 6] {` opens a body; `const N: [u8; 2] = [0; 2];` ends at its `;`)."""
    depth, opened, nest = 0, False, 0
    for i in range(start, len(lines)):
        for ch in _code_chars(lines[i]):
            if ch in "([":
                nest += 1
            elif ch in ")]":
                nest -= 1
            elif ch == "{":
                depth, opened = depth + 1, True
            elif ch == "}":
                depth -= 1
                if opened and depth == 0:
                    return i
            elif ch == ";" and not opened and nest == 0:  # SPAN-semicolon: a `;` inside `[T; N]` or `(…)` ends nothing
                return i
    return start


_SKIP = re.compile(r'//.*$|/\*.*?\*/|r#*"[^"]*"#*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'')


def _code_chars(line: str) -> str:
    """The line without comments, string literals and char literals (a lifetime `'a` stays: it has no closing quote)."""
    return _SKIP.sub(" ", line)


def py_member_outline(source: str, start: int, end: int, limit: int = 24) -> str:
    """Compact method / nested-def line-range outline inside lines `start..end` of a Python file."""
    import ast
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return ""
    items: list[str] = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            a, b = n.lineno, getattr(n, "end_lineno", n.lineno) or n.lineno
            if a > start and b <= end:
                items.append(f"{n.name} {a}-{b}")
    if not items:
        return ""
    shown = ", ".join(items[:limit])
    more = f" and {len(items) - limit} more" if len(items) > limit else ""
    return f". Members inside {start}-{end}: {shown}{more}"


__all__ = ["C_EXTS", "MEMBER_KINDS", "RUST_KINDS", "c_definitions", "c_span", "definitions", "is_private", "not_found", "occurrences", "py_member_outline", "rust_definitions", "rust_members", "rust_span"]
