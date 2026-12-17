"""D-221: where a run's checkout of its own lives and how a path is known to be one. Pure; `gitops` and `run_folder` import it.

A checkout is a git worktree of the project under `~/.cache/locarness/checkouts/<project>-<hash>/<item>` (`LOCARNESS_CHECKOUTS` moves the root, for tests), on the branch
`locarness/<item>`. Any git command run in a folder under the root is run with Unix line endings forced (`gitops._git`).
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path


def checkout_root() -> Path:
    return Path(os.environ.get("LOCARNESS_CHECKOUTS") or "~/.cache/locarness/checkouts").expanduser()


def project_key(project: Path) -> str:
    """A folder name for the project: its own name and a short hash of its path, so two projects of one name do not meet."""
    p = Path(project).resolve()
    return f"{p.name}-{hashlib.sha1(str(p).encode('utf-8', 'replace')).hexdigest()[:8]}"


def checkout_dir(project: Path, item_id: str) -> Path:
    return checkout_root() / project_key(project) / item_id


def branch_of(item_id: str) -> str:
    return f"locarness/{item_id}"


def is_checkout(ws: Path) -> bool:
    """Whether `ws` is a folder under the checkout root: a run's folder of its own, never the owner's working tree."""
    try:
        return Path(ws).resolve().is_relative_to(checkout_root().resolve())
    except OSError:
        return False


__all__ = ["branch_of", "checkout_dir", "checkout_root", "is_checkout", "project_key"]
