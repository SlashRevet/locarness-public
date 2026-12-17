"""The web UI's server (D-004, D-017, D-063): FastAPI over one or more project stores, read-only.

One process serves several projects (FE-3), each with its own store, reached through the service core
(`Harness`, FE-1) or opened by path (`--store`, D-130 (5): a bench run's store has no workspace config). The
first cut was the run timeline and the context inspector (UI-2, UI-12, D-071); D-130 adds the shell: the
sidebar with the runs (UI-13, first cut), the run as a thread (the run block of the chat view), the chat bar with
the Plan | Execute switch (UI-9: the mode visible; its plan panel is not here yet); D-131 the questions panel
(UI-6). Every route is a GET and none writes to a store, except the one answer route (D-131). The page is static HTML with vanilla JavaScript modules under `static/`, no build
chain and no CDN (FE-4), so it works offline.

    uv run locarness-ui --workspace . [--workspace ../other] [--store pl-view-r1-E08=runs/p0/pl-view-r1/E08-work/store.db] [--port 8765]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ..store import Store, StoreError
from . import questions, views
from .sources import PathSource, WorkspaceSource, open_sources

STATIC = Path(__file__).parent / "static"
HOST = "127.0.0.1"  # local only: the UI has no login and shows every prompt
DEFAULT_PORT = 8765


def projects_from_paths(paths: list[Path]) -> dict[str, Path]:
    """Workspaces named by their directory name (FE-3); two workspaces with one name are refused."""
    out: dict[str, Path] = {}
    for p in paths:
        ws = Path(p).resolve()
        if ws.name in out:
            raise ValueError(f"two workspaces are named {ws.name!r}: {out[ws.name]} and {ws}")
        out[ws.name] = ws
    return out


def stores_from_args(specs: list[str]) -> dict[str, Path]:
    """`LABEL=PATH` pairs (D-130 (5)); a spec without `=` or a repeated label is refused."""
    out: dict[str, Path] = {}
    for spec in specs:
        label, sep, path = spec.partition("=")
        if not sep or not label or not path:
            raise ValueError(f"--store wants LABEL=PATH, got {spec!r}")
        if label in out:
            raise ValueError(f"two stores are labelled {label!r}")
        out[label] = Path(path)
    return out


def _api(app: FastAPI, sources: dict[str, WorkspaceSource | PathSource]) -> None:
    def store(name: str) -> Store:
        if name not in sources:
            raise HTTPException(404, detail=f"unknown project {name!r}")
        return sources[name].store  # one connection per worker thread

    @app.get("/api/projects")
    def projects() -> list[dict]:
        return [src.row() for src in sources.values()]

    @app.get("/api/p/{name}/runs")
    def runs(name: str, limit: int = 200) -> list[dict]:
        return views.timeline(store(name), limit)

    @app.get("/api/p/{name}/runs/{run_id}")
    def run(name: str, run_id: int) -> dict:
        return views.run_detail(store(name), run_id)

    @app.get("/api/p/{name}/runs/{run_id}/steps/{n}")
    def step(name: str, run_id: int, n: int) -> dict:
        return views.step_detail(store(name), run_id, n)

    @app.get("/api/p/{name}/questions")
    def open_questions(name: str) -> list[dict]:
        return questions.open_questions(store(name))

    @app.post("/api/p/{name}/questions/{rid}/answer")
    def answer(name: str, rid: str, payload: dict) -> dict:  # the UI's one write (D-131)
        return questions.answer(store(name), rid, payload)


def create_app(projects: dict[str, Path], stores: dict[str, Path] | None = None) -> FastAPI:
    """The app for these projects (name -> workspace path) and bare stores (label -> store file)."""
    sources = open_sources(projects, stores)
    app = FastAPI(title="Locarness", docs_url=None, redoc_url=None)

    @app.exception_handler(StoreError)
    def not_found(_: Request, e: StoreError) -> JSONResponse:  # an unknown run or step
        return JSONResponse({"detail": str(e)}, status_code=404)

    _api(app, sources)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


def main(argv: list[str] | None = None) -> None:
    """`locarness-ui`: parse the workspaces and the port, then serve until interrupted."""
    ap = argparse.ArgumentParser(prog="locarness-ui", description="Locarness: runs as threads, the context inspector")
    ap.add_argument("--workspace", action="append", type=Path, default=[], help="a project workspace (repeatable)")
    ap.add_argument("--store", action="append", default=[], metavar="LABEL=PATH",
                    help="a bare run store, e.g. a bench run's <item>-work/store.db (repeatable)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    a = ap.parse_args(argv)
    if not a.workspace and not a.store:
        ap.error("give at least one --workspace or --store")
    try:
        app = create_app(projects_from_paths(a.workspace), stores_from_args(a.store))
    except (ValueError, FileNotFoundError) as e:
        ap.error(str(e))
    print(f"Locarness UI on http://{HOST}:{a.port}")
    uvicorn.run(app, host=HOST, port=a.port)
