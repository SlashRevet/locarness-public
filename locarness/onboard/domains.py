"""ONBOARD-1 unit 3 (D-107): the domain proposal for a target workspace (MAP-2) and its file mapping (MAP-3).

`domainmap.propose` groups the graph's modules by community and edge cohesion, as it does for this repository; here
the scope is the project's own code files (unit 1's shape, test directories left to follow what they test). The result
is written as `.locarness/DOMAINS.toml` with `state = "proposed"` and a tag drawn from each group's folder: a starting
point the owner names and corrects (PLAN §11: "you name and correct the domains once"); code never names a domain.
Files the graph has no node for are listed as uncovered, so MAP-3's "every file maps to one domain" is a visible gap,
not a silent one.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..domainmap import propose
from .shape import CODE_EXT, Shape
from .src_tests import test_files

DOMAINS_FILE = Path(".locarness") / "DOMAINS.toml"
TARGET = 10  # PLAN §11: about 10–25 domains; fewer when the project has fewer connected groups


@dataclass(frozen=True)
class Proposal:
    groups: list[list[str]]  # modules per proposed domain, largest first
    tags: list[str]  # one proposed tag per group, from its folder
    uncovered: list[str]  # code files the graph has no node for (MAP-3's gap)
    named: int = 0  # D-128: the first `named` groups are the project's own codified families (named); the rest proposed
    names: tuple[str, ...] = ()  # the named groups' names

    def tag_of(self, path: str) -> str | None:
        return next((t for t, g in zip(self.tags, self.groups) if path in g), None)


def code_scope(shape: Shape):
    """The modules to group: the project's code files that are not test files (one rule for "a test file": `src_tests`)."""
    files = set(shape.files) - set(test_files(shape))
    return lambda path: path in files and Path(path).suffix in CODE_EXT


def propose_domains(graph: dict, shape: Shape, target: int = TARGET, exclude: frozenset[str] = frozenset()) -> Proposal:
    base = code_scope(shape)
    scope = (lambda p: base(p) and p not in exclude) if exclude else base  # D-128: codification and family code left out
    modules = [f for f in shape.files if scope(f)]
    groups = propose(graph, target=min(target, max(1, len(modules))), scope=scope)
    covered = {f for g in groups for f in g}
    return Proposal(groups, _tags(groups), [f for f in modules if f not in covered])


def _tags(groups: list[list[str]]) -> list[str]:
    """A tag per group from the folder most of its files share; made unique and store-legal (lower case, 16 chars)."""
    tags, seen = [], Counter()
    for g in groups:
        folders = Counter(Path(f).parent.name or Path(f).stem for f in g)
        base = re.sub(r"[^a-z0-9_]", "_", folders.most_common(1)[0][0].lower()).strip("_") or "code"
        base = re.sub(r"^[^a-z]+", "", base)[:14] or "code"
        seen[base] += 1
        tags.append(base if seen[base] == 1 else f"{base}{seen[base]}")
    return tags


def with_families(families: list, proposal: Proposal) -> Proposal:
    """D-128 (R-595): the project's codified families as the named domains, the graph's proposal after them for the code no
    family covers; tags from the family names, unique and store-legal."""
    if not families:
        return proposal
    seen: Counter = Counter()
    tags = []
    for fam in families:
        base = re.sub(r"^[^a-z]+", "", re.sub(r"[^a-z0-9_]", "_", fam.name.lower()).strip("_"))[:14] or "code"
        seen[base] += 1
        tags.append(base if seen[base] == 1 else f"{base}{seen[base]}")
    rest = [t if not seen[t] else f"{t}_p" for t in proposal.tags]
    return Proposal([list(f.files) for f in families] + proposal.groups, tags + rest, proposal.uncovered, len(families),
                    tuple(f.name for f in families))


def domains_toml(proposal: Proposal) -> str:
    """The proposal in docs/DOMAINS.toml's shape, `state = "proposed"`: the owner's names go where `name` is empty. With the
    project's codified families (D-128) the state is `named`, the families come first with their names, and each proposed
    group after them carries `proposed = true`."""
    if proposal.named:
        out = ["# Code domains: the project's own codified families (_decision_graph/families.py), named (D-128, R-595); groups",
               "# marked `proposed = true` are ONBOARD-1's proposal for code no family covers: name them or leave them.",
               "", 'state = "named"  # D-128: the families are the owner\'s naming', ""]
    else:
        out = ["# Code domains proposed by ONBOARD-1 (D-107) from the code graph: a starting point, not a decision (MAP-2).",
               "# Name each domain (`name`), rename its `tag` if you like, move files between `globs`; then set state = \"named\".",
               "", 'state = "proposed"  # ONBOARD-1 unit 3: a proposal, never named by code', ""]
    for i, (tag, g) in enumerate(zip(proposal.tags, proposal.groups), 1):
        files = ", ".join(f'"{f}"' for f in g)
        named = i <= proposal.named
        name = proposal.names[i - 1] if named else ""
        out += ["[[domain]]", f'id = "DOM-{i:02d}"', f'tag = "{tag}"', f'name = "{name}"', f"globs = [{files}]"]
        out += ([] if named or not proposal.named else ["proposed = true"]) + [""]  # FAMILIES-named: families named, the rest proposed
    if proposal.uncovered:
        out += ["# not in the graph, so in no domain yet (MAP-3): " + ", ".join(proposal.uncovered), ""]
    return "\n".join(out)


def write_domains(root: Path, proposal: Proposal) -> Path:
    path = root / DOMAINS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(domains_toml(proposal), encoding="utf-8")
    return path


__all__ = ["with_families", "DOMAINS_FILE", "TARGET", "Proposal", "code_scope", "domains_toml", "propose_domains", "write_domains"]
