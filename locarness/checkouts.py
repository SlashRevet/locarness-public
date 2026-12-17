"""D-221: the checkouts that exist (`lc checkouts`), removing one, and the staging checkout a goal record is checked and installed in before its item has an id.

A checkout is a git worktree of the project under `checkout_paths.checkout_root()`. Removing one removes the worktree and never a branch: a branch that holds a result nobody took is kept.
A staging checkout is cut from the project's head on a branch `locarness/staging-<token>` (or detached, for a check alone); once the item exists the branch and the folder are renamed to
the item's (`adopt_staging`), and when anything fails it is dropped: it is ours, made a moment ago, with nothing of the owner's in it.
"""
from __future__ import annotations

import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

from . import gitops
from .checkout_paths import branch_of, checkout_dir, checkout_root, project_key
from .run_folder import add_worktree


@dataclass(frozen=True)
class Checkout:
    item: str
    path: str
    branch: str
    head: str  # the checkout's head (the accepted commit once the run was accepted)
    ahead: int  # commits on the branch that the project's head does not have


def _out(project: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else ""


def list_checkouts(project: Path) -> list[Checkout]:
    """The project's checkouts: the folders under its key that are worktrees, with the branch and how far ahead of the project's head each is."""
    base = checkout_root() / project_key(project)
    out = []
    for d in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
        if d.name.startswith("_staging-"):
            continue
        branch = _out(d, "rev-parse", "--abbrev-ref", "HEAD") or "?"
        ahead = _out(project, "rev-list", "--count", f"HEAD..{branch}") if branch != "?" else ""
        out.append(Checkout(d.name, str(d), branch, _out(d, "rev-parse", "HEAD"), int(ahead) if ahead.isdigit() else 0))
    return out


def remove_checkout(project: Path, item_id: str) -> bool:
    """Remove the item's checkout (the worktree and its folder); its branch stays. False when there was none."""
    path = checkout_dir(project, item_id)
    if not path.is_dir():
        return False
    gitops._git(project, "worktree", "remove", "--force", str(path))
    gitops._git(project, "worktree", "prune", check=False)
    return True


def make_staging(project: Path, detach: bool = False) -> tuple[Path, str | None]:
    """(path, branch) of a new staging checkout cut from the project's head; detached (no branch) for a check alone."""
    token = uuid.uuid4().hex[:10]
    path = checkout_root() / project_key(project) / f"_staging-{token}"
    branch = None if detach else f"locarness/staging-{token}"
    return add_worktree(project, path, branch, detach=detach), branch


def drop_staging(project: Path, path: Path, branch: str | None) -> None:
    """Remove a staging checkout and its branch (made by `make_staging`, so nothing of the owner's is in either)."""
    if path.is_dir():
        gitops._git(project, "worktree", "remove", "--force", str(path), check=False)
    gitops._git(project, "worktree", "prune", check=False)
    if branch:
        gitops._git(project, "branch", "-D", branch, check=False)


def adopt_staging(project: Path, path: Path, branch: str, item_id: str) -> Path:
    """The staging checkout becomes the item's: its branch `locarness/<item>`, its folder `<root>/<project>/<item>`."""
    new = checkout_dir(project, item_id)
    gitops._git(project, "branch", "-m", branch, branch_of(item_id))
    gitops._git(project, "worktree", "move", str(path), str(new))
    return new


__all__ = ["Checkout", "adopt_staging", "drop_staging", "list_checkouts", "make_staging", "remove_checkout"]
