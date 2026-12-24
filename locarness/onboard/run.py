"""ONBOARD-1 (D-107): the initial run, the seven units in order, read-only by a guard.

`initial_run` writes `.locarness/` (the store, DOMAINS.toml, vocabulary.json, onboard.json) and `graphify-out/` (the
graph, as graphify itself does) and nothing else: a snapshot of every other file's size and mtime before and after
makes a write elsewhere an error that names the file. No model call happens here; the run is code's reading of the
project, for the owner to name and confirm.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from ..config import Config
from ..store import Store
from .domains import Proposal, code_scope, propose_domains, with_families, write_domains
from .graph import project_graph
from .inventory import inventory, inventory_lines
from .profile import profile_lines, project_profile
from .report import ensure_domain, write_blocks, write_facts, write_findings
from .reconcile import open_by_source
from .review import review_lines, write_review
from .shape import project_shape, shape_lines
from .src_codified import codified_files, read_families
from .vocab import vocabulary, write_vocabulary

MARKER = Path(".locarness") / "onboard.json"
OWN = (".locarness", "graphify-out")  # what the run may write
UNWATCHED = (".git",)  # not the run's, not watched (graphify's hooks may touch it)


class OnboardError(RuntimeError):
    pass


@dataclass(frozen=True)
class Report:
    sections: list[list[str]]  # the report, section by section
    review: list[str]
    counts: dict[str, int]
    marker: Path
    seconds: float

    def lines(self) -> list[str]:
        return [line for section in self.sections for line in section] + ["", "to review:"] + [f"- {r}" for r in self.review]


def tree_snapshot(root: Path) -> dict[str, tuple[int, int]]:
    """path -> (size, mtime_ns) for every file the run must not change."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        if rel.parts and rel.parts[0] in OWN + UNWATCHED:
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if not (rel == Path(".") and d in OWN + UNWATCHED)]
        for f in filenames:
            try:
                st = (Path(dirpath) / f).stat()
            except OSError:
                continue
            out[str(rel / f) if str(rel) != "." else f] = (st.st_size, st.st_mtime_ns)
    return out


def initial_run(root: Path, store: Store, cfg: Config) -> Report:
    t0, before = time.monotonic(), tree_snapshot(root)
    shape = project_shape(root)
    profile = project_profile(root, shape)
    graph = project_graph(root)
    codified = codified_files(shape.files)  # D-128: the project's codification is not its code
    families = read_families(root, set(shape.files))
    exclude = frozenset(codified | {f for fam in families for f in fam.files})
    scope = code_scope(shape)
    proposal = (propose_domains(graph, shape, exclude=exclude) if graph
                else Proposal([], [], [f for f in shape.files if scope(f) and f not in exclude]))
    proposal = with_families(families, proposal)  # RUN-families: the project's own families are the named domains
    write_domains(root, proposal)
    terms = vocabulary(root, graph, set(shape.files) - codified, proposal)
    write_vocabulary(root, terms)
    inv = inventory(root, shape, cfg.decisions_file, cfg.decisions_head, cfg.decisions_codified)
    sections = [shape_lines(shape), profile_lines(profile),
                [(f"domains: {proposal.named} named from the project's families, {len(proposal.groups) - proposal.named} proposed for the rest; "
                  if proposal.named else f"domain proposal: {len(proposal.groups)} groups (") +
                 (f"{', '.join(proposal.tags) or 'none: no graph'}); {len(proposal.uncovered)} code files uncovered" if not proposal.named
                  else f"{len(proposal.uncovered)} code files uncovered")],
                [f"vocabulary: {len(terms)} public symbols as sym: addresses"], inventory_lines(inv)]
    ensure_domain(store)
    blocks = write_blocks(store, sections)
    write_facts(store, shape, profile, proposal, terms, blocks)
    counts = write_findings(store, inv, blocks[4] if len(blocks) > 4 else None)
    review = review_lines(proposal, inv, shape, profile, open_by_source(store))
    write_review(store, review)
    marker = _marker(root, shape.commits, counts, len(terms), len(proposal.groups), time.monotonic() - t0)
    after = tree_snapshot(root)
    changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
    if changed:  # ONBOARD-1: the guard; the run reports a stray write loudly, it cannot undo it
        raise OnboardError(f"ONBOARD-1: the initial run writes only .locarness/ and graphify-out/; changed: {changed[:5]}")
    return Report(sections, review, counts, marker, time.monotonic() - t0)


def _marker(root: Path, commits: int, counts: dict[str, int], terms: int, groups: int, seconds: float) -> Path:
    path = root / MARKER
    path.write_text(json.dumps({"ran_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "commits": commits, "findings": counts,
                                "terms": terms, "domain_groups": groups, "seconds": round(seconds, 1), "decision": "D-107"}, indent=1) + "\n", encoding="utf-8")
    return path


__all__ = ["MARKER", "OWN", "OnboardError", "Report", "initial_run", "tree_snapshot"]
