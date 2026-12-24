"""Code domains (MAP-2, MAP-3; D-093 S8, R-008): which domain a file is in, and which domains a decision reaches.

The domain is the join GameCodebase measured it needed: 38 % of its decisions named no code, and here 50 of 92 did, so no
file-based lookup could ever surface them. File -> domain -> every decision of that domain reaches them. Data in
`docs/DOMAINS.toml` (the owner names the domains once); a `# domain: <tag>` line in a file's first ten lines wins over the
globs (MAP-2). Read by the shims (`locarness/shims.py`), the guard (`tools/decision_guard.py`) and the rule weights (S9).
"""
from __future__ import annotations

import fnmatch
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .domainmap import in_scope

DOMAINS_FILE = "docs/DOMAINS.toml"
_MARKER = re.compile(r"^#\s*domain:\s*([\w-]+)", re.M)


@dataclass(frozen=True)
class Domain:
    id: str  # "DOM-01", permanent
    tag: str  # "loop", what the owner calls it
    name: str
    globs: tuple[str, ...]


class DomainMap:
    """docs/DOMAINS.toml read once: domains, the decision table, and file -> domain resolution."""

    def __init__(self, root: Path):
        self.root = root
        data = tomllib.loads((root / DOMAINS_FILE).read_text(encoding="utf-8")) if (root / DOMAINS_FILE).is_file() else {}
        self.state = data.get("state", "")
        self.domains = [Domain(d["id"], d["tag"], d["name"], tuple(d.get("globs", []))) for d in data.get("domain", [])]
        self.by_tag = {d.tag: d for d in self.domains}
        self.table: dict[str, list[str]] = {k: list(v) for k, v in data.get("decisions", {}).items()}

    def of_path(self, rel: str) -> list[str]:
        """The tags of a file: its marker if it has one, else every domain whose glob matches."""
        rel = rel.replace("\\", "/")
        path = self.root / rel
        if path.is_file() and path.suffix == ".py":
            head = "\n".join(path.read_text(errors="replace", encoding="utf-8").splitlines()[:10])
            if (m := _MARKER.search(head)) and m.group(1) in self.by_tag:
                return [m.group(1)]
        return [d.tag for d in self.domains if any(fnmatch.fnmatch(rel, g) for g in d.globs)]

    def for_decision(self, did: str, files: list[str]) -> list[str]:
        """A decision's tags: the domains of the files it reaches, plus its table entry, in domain order."""
        tags = {t for f in files for t in self.of_path(f)} | set(self.table.get(did, []))
        return [d.tag for d in self.domains if d.tag in tags]

    def unmapped(self) -> list[str]:
        """MAP-3: modules in scope that map to no domain."""
        out = []
        for top in ("locarness", "bench", "tools", "spikes"):
            for py in sorted((self.root / top).rglob("*.py")) if (self.root / top).is_dir() else []:
                rel = py.relative_to(self.root).as_posix()
                if "__pycache__" not in py.parts and in_scope(rel) and not self.of_path(rel):
                    out.append(rel)
        return out

    def line(self) -> str:
        """One register line: the domains by tag, and whether the owner has named them yet."""
        named = "named by the owner" if self.state == "named" else "names drafted, the owner names them (R-008)"
        return f"Domains (MAP-2, {DOMAINS_FILE}; {named}): " + ", ".join(f"{d.tag} {d.id}" for d in self.domains) + "."


__all__ = ["DOMAINS_FILE", "Domain", "DomainMap"]
