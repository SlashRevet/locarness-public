"""D-128 (R-566, R-593…R-598): a project's own codification, recognised by its shape and only read.

A project that codified its decisions keeps them as generated shims (`_decision_graph/decisions/d_###.py`: a docstring head,
type-checking imports of the code each decision governs; the shape this repository's and GameCodebase's `decision_graph.py`
write) and may keep its code families (`_decision_graph/families.py`: `class DOM_xx` with `NAME`, after the imports of its
member modules). Onboarding treated both as code: the shims, which import what they govern, clustered with that code and
named domains `decisions…`, and GameCodebase's 69 families agreed with the proposal at chance (EXPERIMENTS 2026-10-14). Here
they are read as what they are: decisions with the files they govern, and named domains. Nothing in the project is
written (R-598): Locarness builds its own records from them, each citing the shim it came from.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

CODIFIED_DIR = Path("_decision_graph")
SHIMS = CODIFIED_DIR / "decisions"
FAMILIES = CODIFIED_DIR / "families.py"
_FROM = re.compile(r"^\s+from ([\w.]+) import ([\w, ]+)$", re.M)
_IMPORT = re.compile(r"^\s+import ([\w.]+)$", re.M)
_ID = re.compile(r"\bD-\d+\b")


@dataclass(frozen=True)
class Shim:
    id: str  # the project's own id, e.g. D-044
    head: str  # the shim's docstring head, its id left out
    files: tuple[str, ...]  # the project files its imports name


@dataclass(frozen=True)
class Family:
    id: str  # DOM_01
    name: str  # fivem-turn-pipeline
    files: tuple[str, ...]


def codified_files(shape_files: list[str]) -> set[str]:
    """The project files that are its codification, not its code (left out of the domain proposal and the vocabulary)."""
    prefix = CODIFIED_DIR.as_posix() + "/"
    return {f for f in shape_files if f.startswith(prefix)}


def read_shims(root: Path, files: set[str]) -> list[Shim]:
    """Every decision shim with the files its imports name (those that exist in the project); [] without shims."""
    folder = root / SHIMS
    if not folder.is_dir():
        return []
    out = []
    for f in sorted(folder.glob("d_*.py")):
        text = f.read_text(errors="replace", encoding="utf-8")
        doc = re.search(r'"""(.*?)(?:"""|\n)', text, re.S)
        head = doc.group(1).strip().splitlines()[0] if doc and doc.group(1).strip() else ""
        did = m.group(0) if (m := _ID.search(head)) else "D-" + f.stem.split("_", 1)[1]
        out.append(Shim(did, re.sub(rf"^{re.escape(did)}\s*", "", head), _governed(text, files)))  # CODIFIED-shims: decisions with their files
    return out


def read_families(root: Path, files: set[str]) -> list[Family]:
    """The codified families with their member files, in the file's order; [] without a families file."""
    path = root / FAMILIES
    if not path.is_file():
        return []
    out, pending, current = [], [], None
    for line in path.read_text(errors="replace", encoding="utf-8").splitlines():
        if m := re.match(r"\s+import ([\w.]+)\s*$", line):
            pending.append(m.group(1))
        elif m := re.match(r"class (DOM_\w+)\s*:", line):
            current = m.group(1)
        elif (m := re.match(r"\s+NAME = ['\"]([^'\"]+)['\"]", line)) and current:
            members = tuple(dict.fromkeys(p for mod in pending if (p := _module_file(mod, files))))
            out.append(Family(current, m.group(1), members))  # CODIFIED-families: the project's own domains
            pending, current = [], None
    return out


def _governed(text: str, files: set[str]) -> tuple[str, ...]:
    out = []
    for module, names in _FROM.findall(text):
        if module.startswith(CODIFIED_DIR.as_posix()):
            continue  # links between the shims themselves, not code
        for name in (n.strip() for n in names.split(",") if n.strip()):
            out.append(_module_file(f"{module}.{name}", files) or _module_file(module, files))
    out += [_module_file(m, files) for m in _IMPORT.findall(text) if not m.startswith(CODIFIED_DIR.as_posix())]
    return tuple(dict.fromkeys(p for p in out if p))


def _module_file(module: str, files: set[str]) -> str | None:
    base = module.replace(".", "/")
    return next((p for p in (f"{base}.py", f"{base}/__init__.py") if p in files), None)


__all__ = ["CODIFIED_DIR", "FAMILIES", "SHIMS", "Family", "Shim", "codified_files", "read_families", "read_shims"]
