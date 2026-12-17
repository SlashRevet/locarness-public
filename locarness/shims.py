"""The whole decision-graph shim for a repository (D-085, D-093 S8): decisions, their domain edges, and the domain nodes.

One function every reader uses (`tools/decision_graph.py build` and `check`, the suite's currency test), so the committed
shim and the check can never be rendered two ways. A decision reaches the domains of the files it names (its resolved code
edges) plus its entry in `docs/DOMAINS.toml`; `_decision_graph/domains/dom_NN.py` holds one class per domain whose TYPE_CHECKING
imports are its modules, so graphify links file -> domain -> decision for the 50 decisions that name no file.
"""
from __future__ import annotations

import re
from pathlib import Path

from .decision_graph import HEADER, SHIM_DIR, Index, MarkdownLog, parse_decisions, render, resolve
from .domainmap import in_scope
from .domains import DomainMap
from .rules import PUSH_MIN, Rule, is_global, load_rules, weights

_IMPORT = re.compile(r"^\s+from ([\w.]+) import (\w+)$|^\s+import ([\w.]+)$")


def import_files(lines: list[str], root: Path) -> list[str]:
    """The repository files a shim's import lines point at (a module, or the module holding a name)."""
    out = []
    for line in lines:
        m = _IMPORT.match(line)
        if not m or (m.group(1) or m.group(3) or "").startswith(SHIM_DIR):
            continue
        module, name = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), "")
        candidates = [f"{module}.{name}".replace(".", "/") + ".py", module.replace(".", "/") + ".py"] if name else [module.replace(".", "/") + ".py"]
        out += [c for c in candidates[:1 + bool(name)] if (root / c).is_file()][:1]
    return out


def _class(tag_id: str) -> str:
    return tag_id.replace("-", "_")


def domain_shims(dmap: DomainMap, root: Path) -> dict[str, str]:
    """`_decision_graph/domains/dom_NN.py`, one file per domain whose TYPE_CHECKING imports are its modules (the domain -> code
    edges). One file each, like the decisions: with all domains in one file, graphify gave the file node every module's
    edge and `graphify path "fileview.py" "RULE_CLASS"` ran through the wrong domain (2026-10-08)."""
    modules = sorted(p.relative_to(root).as_posix() for top in ("locarness", "bench", "tools", "spikes") if (root / top).is_dir()
                     for p in (root / top).rglob("*.py") if "__pycache__" not in p.parts)
    files = {f"{SHIM_DIR}/domains/__init__.py": HEADER + '"""Code domains (MAP-2, docs/DOMAINS.toml). Generated; not runtime code."""\n'}
    for d in dmap.domains:
        mine = [m for m in modules if in_scope(m) and d.tag in dmap.of_path(m)]
        imports = [f"    from {m[:-3].rsplit('/', 1)[0].replace('/', '.')} import {m[:-3].rsplit('/', 1)[1]}" for m in mine]
        files[f"{SHIM_DIR}/domains/{d.id.lower().replace('-', '_')}.py"] = "\n".join(
            [HEADER, f'"""{d.id} {d.tag}: {d.name}"""', "from __future__ import annotations", "from typing import TYPE_CHECKING", "",
             "if TYPE_CHECKING:  # domain -> code edges", *(imports or ["    pass"]), "",
             f"class {_class(d.id)}:", f'    """{d.tag}: {d.name}"""', f"    TAG = {d.tag!r}", ""])
    return files


def _domain_import(dom_id: str) -> str:
    return f"    from {SHIM_DIR}.domains.{dom_id.lower().replace('-', '_')} import {_class(dom_id)}"


def rules_shim(rules: list[Rule], weighted: dict[str, dict[str, float]], by_tag: dict[str, str], known: set[str]) -> str:
    """`_decision_graph/rules.py` (S9, R-009): one class per rule; its anchor decisions and the domains it weighs at least
    PUSH_MIN on are the edges; WEIGHTS is what the guard reads back."""
    lines = [HEADER, '"""Rule nodes (docs/RULES.md), weights derived from the decisions citing their anchors. Generated."""',
             "from __future__ import annotations", "from typing import TYPE_CHECKING", ""]
    for r in rules:
        w = weighted[r.id]
        edges = [f"    from {SHIM_DIR}.decisions import d_{a[2:]}" for a in r.anchors if a in known]
        edges += [_domain_import(by_tag[t]) for t, x in w.items() if x >= PUSH_MIN and t in by_tag]
        lines += ["if TYPE_CHECKING:  # rule -> anchor decisions and weighted domains", *(edges or ["    pass"]), "",
                  f"class RULE_{r.id.replace('-', '_')}:", f'    """{r.title}"""', f"    ID = {r.id!r}",
                  f"    ENFORCEABILITY = {r.enforceability!r}", f"    GLOBAL = {is_global(w)!r}", f"    WEIGHTS = {w!r}", ""]
    return "\n".join(lines)


def render_repo(root: Path) -> tuple[dict[str, str], dict]:
    """Every shim file of the repository and the build report."""
    decs = parse_decisions(MarkdownLog(root / "docs" / "DECISIONS.md"))
    index, dmap, known = Index(root), DomainMap(root), {d.id for d in decs}
    by_tag = {d.tag: d.id for d in dmap.domains}
    domains_of = {dec.id: dmap.for_decision(dec.id, import_files(resolve(dec, index, known).imports, root)) for dec in decs}
    extra = {d: [_domain_import(by_tag[t]) for t in tags] for d, tags in domains_of.items()}
    files, report = render(decs, index, extra)
    files.update(domain_shims(dmap, root))
    bodies = {e.id: e.body for e in MarkdownLog(root / "docs" / "DECISIONS.md").entries()}
    rules = load_rules(root)
    weighted = {r.id: weights(r, bodies, domains_of) for r in rules}
    files[f"{SHIM_DIR}/rules.py"] = rules_shim(rules, weighted, by_tag, known)
    report["no_domain"] = [d for d, lines in extra.items() if not lines]
    return files, report


__all__ = ["domain_shims", "import_files", "render_repo", "rules_shim"]
