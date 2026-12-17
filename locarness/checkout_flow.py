"""D-221: what `Harness` does when `[run] checkout = "worktree"`: the run's folder, a goal record checked and installed in a checkout, a result taken. Functions of the harness `h`; the
default (`"workspace"`) never calls them. A staging checkout is made for a goal record before its item has an id and becomes the item's checkout once it has one."""
from __future__ import annotations

from pathlib import Path

from . import gitops
from .budget import require_prove
from .checkout_paths import branch_of, checkout_dir
from .checkouts import adopt_staging, drop_staging, make_staging
from .goalq.install import InstallRefused, install_record
from .goalq.workcheck import check_record
from .run_folder import run_folder
from .run_types import RunRefused
from .sandbox import SandboxRefused, check_mounts
from .store import StoreError
from .take import TakeRefused, take


def separate(h) -> bool:
    """Whether this project's runs happen in a checkout of their own."""
    return run_folder(h.cfg.checkout).separate


def folder_for(h, item_id: str) -> Path:
    """The folder an item's run works in: the project's working tree (default) or its checkout. The sandbox's mounts must exist before anything runs; in a checkout the item's goals file
    must be in the commit the checkout was cut from."""
    try:
        check_mounts(tuple(h.cfg.sandbox_mounts))
    except SandboxRefused as e:
        raise RunRefused(str(e)) from e
    folder = run_folder(h.cfg.checkout).folder(h.ws, item_id)
    goals = h.store.item(item_id)["goals"]
    if folder != h.ws and goals and not (folder / goals).is_file():
        raise RunRefused(f"the item's goals file {goals} is not in the checkout {folder} (cut from the project's head {gitops.head(h.ws)[:10]}): commit it in the project first")
    return folder


def check_detached(h, record: str, goal: str, accept: str, goals: str) -> dict:
    """`check_goals` in a checkout: a detached worktree of the project's head for the check alone, removed after; the project's working tree is not read."""
    from .service import _answer
    path, _ = make_staging(h.ws, detach=True)
    try:
        return _answer(check_record(path, h.cfg.run_config(), record, goal, accept, goals, ["prove"]))
    finally:
        drop_staging(h.ws, path, None)


def add_with_record(h, title, goal, primary, accept, touches, budget, frame, hooks, goals, record) -> dict:
    """`add_item(goal_record=...)` in a checkout: the check and the install happen in a staging checkout on its own branch (the project's branch gets no commit); the item is added through the
    same `_add_item` as `goals=` (its budget read from the staging checkout); then the staging checkout becomes the item's. Any failure drops the staging checkout."""
    from .service import _answer
    h._refuse_while_running()
    require_prove(goals, hooks or [])
    path, branch = make_staging(h.ws)
    rid = None
    try:
        a = check_record(path, h.cfg.run_config(), record, goal, accept, goals, hooks or [])
        if not a.good:
            drop_staging(h.ws, path, branch)
            return {"added": False, **_answer(a)}
        installed = install_record(path, a, goals, accept, f"{title}: the goals file from the goal record (D-219)")
        rid = h._add_item(title, goal, primary, accept, touches, budget, frame, hooks, goals, ws=path)
        new = adopt_staging(h.ws, path, branch, rid)
        h._keep_record(rid, primary, record, a, installed)
    except InstallRefused as e:
        drop_staging(h.ws, path, branch)
        return {"added": False, "good": False, "stage": e.stage, "problems": list(e.problems)}
    except Exception:
        drop_staging(h.ws, path, branch)
        if rid:  # the staging checkout may already be the item's: it was made a moment ago and holds only the goals commit
            drop_staging(h.ws, checkout_dir(h.ws, rid), branch_of(rid))
            h.store.set_status(rid, "dropped", note="its goal record could not be kept: the checkout was removed (D-221)")
        raise
    return {"added": True, "id": rid, **_answer(a), "commit": installed.commit, "branch": branch_of(rid), "checkout": str(new)}


def take_item(h, item_id: str) -> dict:
    """`Harness.take_item`: refused while a run is active, for an item with no accepted run, and with the reasons `take` gives; a merge records an EV of the item."""
    from .delegated_report import accepted_commit
    h._refuse_while_running()
    commit = accepted_commit(h.store, item_id)
    if commit is None:
        raise StoreError(f"{item_id} has no accepted run: there is no result to take")
    try:
        done = take(h.ws, item_id, commit, h.store.record(item_id).title)
    except TakeRefused as e:
        raise StoreError(str(e)) from e
    ev = h.store.add_record("EV", f"result of {item_id} taken: {done['merge']} at {done['head'][:10]}", "\n".join(done["files"]), domains=[h.store.item(item_id)["primary_tag"]], author="code")
    h.store.link(ev, item_id, "evidence_for")
    return {**done, "record": ev}


__all__ = ["add_with_record", "check_detached", "folder_for", "separate", "take_item"]
