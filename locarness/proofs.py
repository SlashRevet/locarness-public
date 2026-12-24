"""PROVE-1 proofs (D-064): an item's goals, each proven by a unittest method under `tests_proof/`.

A proof file is a unittest module `tests_proof/test_*.py`; every test method is one goal, its first
docstring line is the goal's stated sentence. This module reads the goals from the files and the goals'
statuses from the output of `PROOF_CMD`. The `prove` hook (`prove.py`) and the benchmark's proof check
(`bench/proofs.py`) both use it.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

PROOF_DIR = "tests_proof"
PROOF_CMD = f"python3 -m unittest discover -s {PROOF_DIR} -t . -v"
REGRESS_DIR = "tests_regress"  # PROVE-1b (D-080): earlier items' proofs, run as regression proofs
REGRESS_CMD = f"python3 -m unittest discover -s {REGRESS_DIR} -t . -v"
# unittest -v prints a method's docstring line before " ... ok", so the status may sit on the next line.
# A method whose subtests fail gets no status line of its own, so it never reads as "ok".
STATUS = re.compile(r"^(test\w+) \([\w.]+\)(?:\n[^\n]*?)? \.\.\. (ok|FAIL|ERROR|skipped[^\n]*)$", re.M)


@dataclass(frozen=True)
class Goal:
    name: str  # the test method's name, e.g. "test_g1_examples_both_ways"
    sentence: str  # the first docstring line: the request's sentence it proves ("" if none)


def goals(path: Path) -> list[Goal]:
    """The goals of one proof file: its classes' test methods, in file order."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [
        Goal(fn.name, _first_line(ast.get_docstring(fn)))
        for cls in tree.body if isinstance(cls, ast.ClassDef)
        for fn in cls.body if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test")
    ]


def goals_in(ws: Path, folder: str = PROOF_DIR, glob: str = "test_*.py") -> list[Goal]:
    """The goals of every proof file installed in the workspace folder, in sorted file order (D-108: a Rust goals file by its
    `///` sentences when the glob names `.rs` files)."""
    return [g for f in sorted((ws / folder).glob(glob)) for g in goals_of(f)]


def goals_of(path: Path) -> list[Goal]:
    """The goals of one proof file, Python or Rust by its suffix (D-124: an item's own goals file)."""
    return goals_rs(path) if path.suffix == ".rs" else goals(path)


_RS_TEST = re.compile(r"((?:^[ \t]*///[^\n]*\n)*)[ \t]*#\[test\]\s*\n(?:[ \t]*#\[[^\n]*\]\s*\n)*[ \t]*(?:pub )?fn (\w+)", re.M)


def goals_rs(path: Path) -> list[Goal]:
    """D-108: the goals of one Rust goals file: every `#[test] fn`, its sentence the `///` line(s) right above it."""
    out = []
    for doc, name in _RS_TEST.findall(path.read_text(encoding="utf-8")):
        lines = [l.strip()[3:].strip() for l in doc.strip().splitlines() if l.strip().startswith("///")]
        out.append(Goal(name, lines[0] if lines else ""))
    return out


def parse_statuses(output: str) -> dict[str, str]:
    """method name -> "ok" / "FAIL" / "ERROR" / "skipped ..." from `PROOF_CMD`'s output; absent: no result."""
    return {name: status for name, status in STATUS.findall(output)}


def _first_line(doc: str | None) -> str:
    lines = (doc or "").strip().splitlines()
    return lines[0].strip() if lines else ""


__all__ = ["Goal", "PROOF_CMD", "PROOF_DIR", "REGRESS_CMD", "REGRESS_DIR", "STATUS", "goals", "goals_in", "goals_of", "goals_rs", "parse_statuses"]
