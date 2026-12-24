"""Which decisions govern a file or a symbol (D-085 step 4), read from the committed decision shims.

The shims' TYPE_CHECKING imports are the decision -> code edges (`locarness/decision_graph.py`); reading them
back gives the reverse lookup a session needs at the moment it is about to read or edit a file: "what was
already decided about this". Read from the shims, not from `graphify-out/` (gitignored, absent in a worktree,
stale without a rebuild), so the answer is the committed one. GameCodebase's `graphify affected` is the model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .decision_graph import SHIM_DIR
from .register import decision_states

_IMPORT = re.compile(r"^\s+from ([\w.]+) import (\w+)$", re.M)


@dataclass(frozen=True)
class Governing:
    decision: str  # "D-083"
    state: str
    title: str


class Lookup:
    """file path -> decisions and symbol -> decisions, built once from the shims."""

    def __init__(self, root: Path):
        self.root = root
        self.by_path: dict[str, set[str]] = {}
        self.by_symbol: dict[str, set[str]] = {}
        self.by_domain: dict[str, set[str]] = {}  # "DOM-02" -> decisions reaching that domain (D-093 S8)
        self.states = decision_states(root)
        self.heads: dict[str, str] = {}  # D-127: a shim's own head line, the title where the project has no DECISIONS.md
        shims = (root / SHIM_DIR / "decisions").glob("d_*.py") if (root / SHIM_DIR / "decisions").is_dir() else []
        for shim in sorted(shims):
            did = f"D-{shim.stem[2:]}"
            text = shim.read_text(errors="replace", encoding="utf-8")
            if doc := re.search(r'"""(.*?)(?:"""|\n)', text, re.S):
                self.heads[did] = re.sub(rf"^{re.escape(did)}\s*", "", doc.group(1).strip().splitlines()[0] if doc.group(1).strip() else "")
            for module, name in _IMPORT.findall(text):
                if module.startswith(f"{SHIM_DIR}.domains"):
                    self.by_domain.setdefault(name.replace("_", "-"), set()).add(did)
                if module.startswith(SHIM_DIR):
                    continue  # plan, anchor, domain and decision nodes are not code
                as_module = (module + "." + name).replace(".", "/") + ".py"
                if (root / as_module).is_file():  # `from locarness import testreport`: the module itself
                    self.by_path.setdefault(as_module, set()).add(did)
                else:  # `from locarness.fileview import FileView`: a name in a module
                    self.by_path.setdefault(module.replace(".", "/") + ".py", set()).add(did)
                    self.by_symbol.setdefault(name, set()).add(did)

    def for_path(self, rel: str) -> list[Governing]:
        return self._entries(self.by_path.get(rel.replace("\\", "/"), set()))

    def for_symbol(self, name: str) -> list[Governing]:
        return self._entries(self.by_symbol.get(name, set()))

    def for_domain(self, dom_id: str) -> list[Governing]:
        return self._entries(self.by_domain.get(dom_id, set()))

    def _entries(self, ids: set[str]) -> list[Governing]:
        out = []
        for d in sorted(ids):
            state, _, title = self.states.get(d, ("unmarked", "", ""))
            out.append(Governing(d, state, title or self.heads.get(d, "")))  # GOV-heads: a foreign project's shim names its title
        return out


def describe(subject: str, found: list[Governing], cap: int = 8) -> str:
    """One bounded line per subject: `[DECISIONS for locarness/fileview.py] D-072 adopted · VIEW-1 …; …`."""
    if not found:
        return ""
    parts = [f"{g.decision} {g.state}" + (f" · {g.title}" if g.title else "") for g in found[:cap]]
    more = f"; +{len(found) - cap} more" if len(found) > cap else ""
    return f"[DECISIONS for {subject}] " + "; ".join(parts) + more


__all__ = ["Governing", "Lookup", "describe"]
