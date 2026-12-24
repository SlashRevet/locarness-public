"""ONBOARD-1 unit 5, the test source (D-107, R-062): what a test pins was once wanted on purpose (E06's proof showed it).

Every test file is one candidate, "pinned by N tests" (D-216; a candidate per test function was 110 for a small Rust project and
9,912 for GameCodebase, not a list a person can read). Each test is "this test pins X": for Python by the AST (the function's name, its
docstring's first line, the messages of its assertions, a `D-###` it names), for Rust by the `#[test]` attribute and the function name.
Test files are those under the shape's test directories, Python files named `test_*.py` or `*_test.py`, and every
Rust file carrying `#[test]`.
"""
from __future__ import annotations

import ast
import re
import warnings
from pathlib import Path

from .shape import Shape
from .uses import python_used, rust_crates, rust_name_index, rust_used

_RUST_TEST = re.compile(r"#\[test\]\s*(?:#\[[^\]]*\]\s*)*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)", re.S)
_DREF = re.compile(r"\bD-\d{3}\b")


def test_files(shape: Shape) -> list[str]:
    """Files that are tests by place or name; a Rust file is also one when it carries `#[test]` (see `rust_test_files`)."""
    tests = tuple(f"{d}/" for d in shape.test_dirs)
    return [f for f in shape.files if (f.startswith(tests) and Path(f).suffix in (".py", ".rs"))
            or (f.endswith(".py") and (Path(f).name.startswith("test_") or f.endswith("_test.py")))]


def rust_test_files(root: Path, shape: Shape) -> list[str]:
    """Every `.rs` file with a `#[test]` attribute: Rust keeps unit tests inside the source files (RustProject: 70 of 110)."""
    out = []
    for f in shape.files:
        if f.endswith(".rs"):
            try:
                if "#[test]" in (root / f).read_text(errors="replace", encoding="utf-8"):
                    out.append(f)
            except OSError:
                continue
    return out


def python_tests(path: str, source: str) -> list[tuple[str, str]]:
    """(qualified name, what it pins) per `test_*` function, module level or in a class."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)  # a foreign test file's bad escape is its own business
            tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            parent = next((c.name for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and node in c.body), None)
            doc = (ast.get_docstring(node) or "").split("\n")[0]
            msgs = [a.msg.value for a in ast.walk(node) if isinstance(a, ast.Assert) and isinstance(a.msg, ast.Constant) and isinstance(a.msg.value, str)]
            refs = sorted(set(_DREF.findall(doc + " ".join(msgs))))
            body = "; ".join(x for x in [doc, *msgs] if x) + (f" (names {', '.join(refs)})" if refs else "")
            out.append((f"{parent}.{node.name}" if parent else node.name, body))
    return out


def rust_tests(source: str) -> list[str]:
    return _RUST_TEST.findall(source)


TITLE_NAMES = 150  # characters of the test names in a group's title: the title is the door's line (D-216)
BODY_NAMES = 1800  # characters of the group's body that list the tests, the rest counted


def _names(names: list[str], budget: int) -> str:
    """The names that fit in `budget` characters, then how many were left out."""
    shown, used = [], 0
    for n in names:
        if shown and used + len(n) + 2 > budget:
            break
        shown.append(n)
        used += len(n) + 2
    return ", ".join(shown) + (f", … (+{len(names) - len(shown)} more)" if len(shown) < len(names) else "")


def group_finding(path: str, tests: list[tuple[str, str]], uses: tuple[str, ...] = ()):
    """D-216: one candidate per test file, "pinned by N tests: a, b, c": its title is what the door says for it once it is confirmed,
    its body lists every test with what it pins (bounded; the tests left out are counted). Its place is the file."""
    from .inventory import Finding
    listed, used = [], 0
    for name, what in tests:
        line = f"- {name}" + (f": {what}" if what else "")
        if listed and used + len(line) > BODY_NAMES:
            break
        listed.append(line)
        used += len(line) + 1
    rest = len(tests) - len(listed)
    title = f"pinned by {len(tests)} test{'s' * (len(tests) != 1)}: " + _names([n.rsplit(".", 1)[-1] for n, _ in tests], TITLE_NAMES)
    body = "\n".join(listed) + (f"\n… and {rest} more tests" if rest else "")
    return Finding("test", title, body, path, (path, *uses), units=len(tests))  # D-216 amendment: it also touches the source files the tests use


def test_findings(root: Path, shape: Shape):
    """One finding per test file (D-216), in file order; a file without a test function gives none. Each also touches the source files its
    tests use (`uses.py`, R-865), so the door names the group at those files too."""
    found = []
    files = set(shape.files)
    crates = rust_crates(root, files)
    names = rust_name_index(root, files) if crates else {}
    tests_here = set(test_files(shape)) | set(rust_test_files(root, shape))
    for f in sorted(tests_here):
        try:
            source = (root / f).read_text(errors="replace", encoding="utf-8")
        except OSError:
            continue
        tests = python_tests(f, source) if f.endswith(".py") else [(name, "") for name in rust_tests(source)]
        if tests:
            used = python_used(f, source, files) if f.endswith(".py") else rust_used(f, source, files, crates, names)
            found.append(group_finding(f, tests, tuple(u for u in used if u not in tests_here)))
    return found


__all__ = ["group_finding", "python_tests", "rust_test_files", "rust_tests", "test_files", "test_findings"]
