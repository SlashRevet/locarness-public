"""ONBOARD-1 unit 2 (D-107): the project's code graph, MAP-1 for the product.

graphify builds it (AST only, local, every language its extractors know: Python, Rust, Go, TypeScript, Java, C, C++,
C#, Kotlin, Swift, Ruby and more) when it is missing or behind the code; `graphstate.ensure_graph` already does that for
this repository's sessions and is reused unchanged. The graph feeds units 3 and 4; the 27B model never sees it (D-085).
"""
from __future__ import annotations

from pathlib import Path

from ..domainmap import load_graph
from ..graphstate import GRAPH, ensure_graph


FIRST_BUILD_TIMEOUT = 600  # seconds: a first build reads the whole project (GameCodebase, 3,550 files: 26 s; the hook's 25 s cut it)


def project_graph(root: Path) -> dict | None:
    """The graph, built first when graphify is installed and it is missing or behind; None when there is none to load."""
    ensure_graph(root, timeout=FIRST_BUILD_TIMEOUT)  # ONBOARD-1 unit 2: a first build gets its own timeout
    return load_graph(root) if (root / GRAPH).is_file() else None  # ONBOARD-1 unit 2: an existing graph is loaded


__all__ = ["FIRST_BUILD_TIMEOUT", "project_graph"]
