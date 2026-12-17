"""Where the web UI's projects come from (D-130): a workspace with its config, or a bare store opened by path.

A workspace project is the service core's `Harness` (FE-1, FE-3): its config names the model and the profile. A
path project is one SQLite store with no config, which is what a bench run leaves behind
(`runs/p0/<label>/<item>-work/store.db`, D-130 (5)): the only real model runs on a machine that never ran `lc`
there. Both give the server one `Store` per thread (WAL mode, as `Harness.store` does).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path

from ..config import load_config
from ..service import Harness
from ..store import Store


@dataclass
class WorkspaceSource:
    """A project with a workspace and a config; the UI never creates a store (D-071)."""
    name: str
    harness: Harness

    @property
    def store(self) -> Store:
        return self.harness.store

    def row(self) -> dict:
        cfg = self.harness.cfg
        return {"name": self.name, "workspace": str(self.harness.ws), "model": cfg.model_key, "profile": cfg.profile}


@dataclass
class PathSource:
    """A bare store by path: no workspace, no config, so no model label."""
    name: str
    path: Path
    _local: threading.local = field(default_factory=threading.local, repr=False)

    @property
    def store(self) -> Store:
        st = getattr(self._local, "store", None)
        if st is None:
            st = self._local.store = Store(self.path)
        return st

    def row(self) -> dict:
        return {"name": self.name, "workspace": "", "model": "", "profile": ""}


def open_workspace(name: str, ws: Path) -> WorkspaceSource:
    """A workspace without a store is refused, so opening the UI never creates one."""
    cfg = load_config(ws)
    if not cfg.db_path.is_file():
        raise FileNotFoundError(f"project {name!r}: no store at {cfg.db_path}; run `lc init` there first")
    return WorkspaceSource(name, Harness(cfg.workspace, cfg=cfg))


def open_path(name: str, path: Path) -> PathSource:
    """A store file that is not there is refused, never created."""
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"project {name!r}: no store file at {path}")
    return PathSource(name, path)


def open_sources(projects: dict[str, Path], stores: dict[str, Path] | None = None) -> dict[str, WorkspaceSource | PathSource]:
    """Every project by name; a store label that repeats a workspace name is refused (one name, one project)."""
    out: dict[str, WorkspaceSource | PathSource] = {n: open_workspace(n, ws) for n, ws in projects.items()}
    for n, p in (stores or {}).items():
        if n in out:
            raise ValueError(f"store label {n!r} repeats a workspace name")
        out[n] = open_path(n, p)
    return out
