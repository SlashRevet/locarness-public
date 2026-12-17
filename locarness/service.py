"""The harness as a service: what every frontend calls (FE-1). The MCP server and `lc` are thin
wrappers around `Harness`; neither has logic of its own.

Runs execute in a background thread, one at a time (one GPU), each with its own database
connection. `start_run` returns as soon as the run exists (D-032); clients poll `run_status`.
"""
from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path
from typing import Callable

from . import gitops, query
from .attempts import escalation, model_for, run_attempts
from .budget import item_budget, require_prove
from .config import Config, load_config
from .llm import ChatModel
from .hooks import REGISTRY as HOOKS
from .run import RunRefused, resume_run, run_item
from .sandbox import clip
from .store import Store, StoreError
from . import checkout_flow, preflight
from .checkout_paths import branch_of, checkout_dir
from .delegated_report import close_review as _close_review
from .delegated_report import delegated_items as _delegated_items
from .engine_record import record_engine
from .goalq.install import Installed, InstallRefused, install_record, rollback
from .goalq.record import Assessment
from .goalq.workcheck import check_record

DIFF_CLIP = 20000


def _answer(a: Assessment) -> dict:
    """What a record check says to a client: the sentences when good; else the stage and the problems, as a repair message carries them."""
    return {"good": True, "goals": a.sentences()} if a.good else {"good": False, "stage": a.stage, "problems": list(a.problems)}


class Harness:
    def __init__(self, workspace: Path, *, model_factory: Callable[[], ChatModel] | None = None, cfg: Config | None = None):
        """`model_factory` replaces the configured model (tests use the fake model; no load check then)."""
        self.cfg = cfg or load_config(workspace)
        self.ws = self.cfg.workspace
        self.cfg.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        Store(self.cfg.db_path).close()  # create or migrate the schema once, up front
        self._model_factory = model_factory
        self._thread: threading.Thread | None = None
        self._active: int | None = None
        self._lock = threading.Lock()
        self._errors: dict[int, str] = {}  # runs whose thread crashed mid-run
        self.engine_notice: Callable[[str], None] = lambda line: None  # a client (the CLI) shows the one line a run's start says when the engine differs (D-213, R-882)

    @property
    def store(self) -> Store:
        """One SQLite connection per thread: the MCP SDK calls tools from worker threads (WAL mode)."""
        st = getattr(self._local, "store", None)
        if st is None:
            st = self._local.store = Store(self.cfg.db_path)
        return st

    # -- setup -----------------------------------------------------------------------------------
    def add_domain(self, tag: str, title: str, kind: str = "code", description: str = "") -> str:
        self.store.add_domain(tag, title, kind=kind, description=description)
        return tag

    def add_decision(self, title: str, body: str, domains: list[str], touches: list[str] | None = None, author: str = "user") -> str:
        """A binding decision; `touches` are files it is about (stale-decision check, ANC-10)."""
        rid = self.store.add_record("D", title, body, domains=domains, author=author)
        for path in touches or []:
            self.store.link(rid, f"file:{path}", "touches")
        return rid

    # -- items -----------------------------------------------------------------------------------
    def add_item(
        self, title: str, goal: str, primary: str, accept: str, touches: list[str] | None = None, budget: int | None = None, frame: str = "",
        hooks: list[str] | None = None, goals: str = "", goal_record: str = "",
    ) -> str | dict:
        """`hooks`: opt-in moment hooks by name (D-049), e.g. ["test_first"]; unknown names are refused. `goals`: the item's own
        goals file (D-124, D-125); with the prove hook the budget gets two steps per goal (`budget.item_budget`).
        `goal_record` (D-219): the text of a goal record, with `goals` the path its goals file gets. It is checked on the workspace's head
        (`check_goals`); a record that is not good adds nothing and the answer is the check's (`{"added": False, "stage", "problems"}`); a good one is
        rendered to `goals`, committed alone, and the item added through the same call as `goals=` alone, the record kept with it. Without a record the
        return is the item's id, as it always was; with one, a dict that carries it."""
        unknown = [n for n in hooks or [] if n not in HOOKS]
        if unknown:
            raise StoreError(f"unknown hook(s) {unknown}; known: {sorted(HOOKS)}")
        if goal_record:
            return self._add_item_with_record(title, goal, primary, accept, touches, budget, frame, hooks, goals, goal_record)
        return self._add_item(title, goal, primary, accept, touches, budget, frame, hooks, goals)

    def _add_item(self, title, goal, primary, accept, touches, budget, frame, hooks, goals, ws: Path | None = None) -> str:
        steps = item_budget(budget or self.cfg.budget, ws or self.ws, goals, accept, hooks or [])  # SERVICE-budget: D-124; the goals file is read where it is (a staging checkout, D-221)
        return self.store.add_item(
            title, goal, primary=primary, accept=accept, touches=touches, budget=steps, author="user", frame=frame,
            hooks=hooks, goals=goals,
        )

    def check_goals(self, record: str, goal: str, accept_cmd: str, goals: str) -> dict:
        """D-219: a goal record checked on the workspace's head, nothing left behind. `goal` is the item's request, `goals` the path its goals file would get. The answer is
        `{"good": True, "goals": {id: sentence}}` or `{"good": False, "stage", "problems"}`. Refused while a run is active (one run, one workspace)."""
        self._refuse_while_running()
        if checkout_flow.separate(self):  # D-221: in a checkout of its own the check runs in a worktree made for it
            return checkout_flow.check_detached(self, record, goal, accept_cmd, goals)
        return _answer(self._assess(record, goal, accept_cmd, goals, ["prove"]))

    def _assess(self, record: str, goal: str, accept: str, goals: str, hooks: list[str]) -> Assessment:
        return check_record(self.ws, self.cfg.run_config(), record, goal, accept, goals, hooks)

    def _refuse_while_running(self) -> None:
        if (run := self.active_run()) is not None:
            raise RunRefused(f"run {run} is still active: the workspace and its checkouts are in use")

    def _add_item_with_record(self, title, goal, primary, accept, touches, budget, frame, hooks, goals, record) -> dict:
        """The record path of `add_item`: the same check, the install, then `_add_item` itself; any failure after the install undoes it."""
        if checkout_flow.separate(self):  # D-221
            return checkout_flow.add_with_record(self, title, goal, primary, accept, touches, budget, frame, hooks, goals, record)
        self._refuse_while_running()
        require_prove(goals, hooks or [])  # before the check: a refusal that costs nothing
        a = self._assess(record, goal, accept, goals, hooks or [])
        if not a.good:
            return {"added": False, **_answer(a)}
        try:
            installed = install_record(self.ws, a, goals, accept, f"{title}: the goals file from the goal record (D-219)")
        except InstallRefused as e:  # the workspace changed while the record was checked: nothing was written
            return {"added": False, "good": False, "stage": e.stage, "problems": list(e.problems)}
        rid = None
        try:
            rid = self._add_item(title, goal, primary, accept, touches, budget, frame, hooks, goals)
            self._keep_record(rid, primary, record, a, installed)
        except Exception as e:
            left = rollback(self.ws, installed)  # only the install's own commit and files; every other change stays
            if rid:  # nothing in the store is deleted: an item whose goals file is gone is dropped
                self.store.set_status(rid, "dropped", note="its goal record could not be kept: the goals file was undone (D-219)" if not left else f"its goal record could not be kept; {left}")
            if left:
                raise RuntimeError(f"{e}; the goals file could not be fully undone: {left}") from e
            raise
        return {"added": True, "id": rid, **_answer(a), "commit": installed.commit}

    def _keep_record(self, item_id: str, primary: str, record: str, a: Assessment, installed: Installed) -> None:
        """The record's text, word for word, as an EV record of the item's primary domain linked `evidence_for` the item (the goals are the evidence the item's acceptance
        rests on; the evidence kind is the one a run's checks already use). Its author is the one who handed it in."""
        ev = self.store.add_record("EV", f"goal record for {item_id}: {len(a.qf.questions)} goals in {installed.goals}", record, domains=[primary], author="user")
        self.store.link(ev, item_id, "evidence_for")

    def close_review(self, item_id: str, note: str = "") -> dict:
        """D-220 part 1: close the item's review at the workspace's head. The measure (the lines of its accepted change gone or altered since, and the lines later commits added to
        the same files) is code's count from git, kept as a record linked to the item; closing again adds another and the report reads the last. Refused for an item with no
        accepted run."""
        return _close_review(self.store, self.ws, item_id, note)

    def delegated_items(self) -> list[dict]:
        """D-220 part 1: every plan item with a run, from the store and git alone: goals, runs, the accepted change, the review (closed, or provisional at the current head),
        the engine a run recorded. `tokens` is null: part 2 is not built."""
        return _delegated_items(self.store, self.ws)

    def take_item(self, item_id: str) -> dict:
        """D-221: bring an accepted result from its checkout into the project's branch: fast-forward where possible, else a merge commit (the accepted commit stays in the history). Refused,
        changing nothing, when the merge would not be clean or touches a file the working tree has changed; never forces, never resolves. The checkout is removed after."""
        return checkout_flow.take_item(self, item_id)

    def checkouts(self) -> list[dict]:
        """D-221: the checkouts that exist for this project, each with its item, branch and how far ahead of the project's head it is."""
        from dataclasses import asdict
        from .checkouts import list_checkouts
        return [asdict(c) for c in list_checkouts(self.ws)]

    def approve_item(self, item_id: str, via: str) -> str:
        self.store.item(item_id)  # must be a plan item
        self.store.set_status(item_id, "approved", note=f"approved via {via}")
        return item_id

    def list_items(self, status: str | None = None) -> list[dict]:
        out = []
        for rec in self.store.records(kind="P", status=status):
            it = self.store.item(rec.id)
            runs = self.store.runs_of(rec.id)
            out.append({
                "id": rec.id, "title": rec.title, "status": rec.status, "domain": it["primary_tag"],
                "accept": it["accept_cmd"], "runs": [r["id"] for r in runs],
            })
        return out

    def add_correction(self, item_id: str, text: str) -> str:
        """G2 feedback: a steer in the item's domain; every later run in that domain receives it."""
        domain = self.store.item(item_id)["primary_tag"]
        sid = self.store.add_record("S", f"Correction after {item_id}: {text.splitlines()[0][:80]}", text, domains=[domain], author="user")
        self.store.link(sid, item_id, "corrects")
        return sid

    # -- runs ------------------------------------------------------------------------------------
    def active_run(self) -> int | None:
        with self._lock:
            return self._active if self._thread and self._thread.is_alive() else None

    def _model(self) -> ChatModel:
        if self._model_factory:
            return self._model_factory()
        if not self.cfg.model_backend().loaded():
            raise RunRefused(f"no model loaded under id {self.cfg.model_id!r}: run `lc model up` first (GPU use is explicit)")
        return self.cfg.model()

    def start_run(self, item_id: str, resume: int | None = None) -> int:
        """Start (or resume) a run in the background; returns its id once the run exists (D-032)."""
        with self._lock:
            if self._thread and self._thread.is_alive():
                raise RunRefused(f"run {self._active} is still active; one run at a time")
            model = self._model()
            started: dict = {}
            ready = threading.Event()

            def work() -> None:
                store = Store(self.cfg.db_path)  # a connection of its own for this thread
                try:
                    if resume is None:
                        self._attempts(store, model, item_id, on_start=lambda run_id: self._started(started, ready, run_id))
                    else:
                        hook = lambda run_id: (started.setdefault("run_id", run_id), ready.set())  # noqa: E731
                        resume_run(store, model, resume, self._folder_of_run(store, resume), self.cfg.run_config(), on_start=hook, project=self.ws)
                except Exception as e:  # refused before it started, or crashed mid-run
                    if "run_id" in started:
                        self._errors[started["run_id"]] = f"{type(e).__name__}: {e}"
                    started.setdefault("error", e)
                    ready.set()
                finally:
                    store.close()

            self._thread = threading.Thread(target=work, name=f"run-{item_id}", daemon=True)
            self._thread.start()
            ready.wait()
            if "run_id" not in started:
                raise started["error"]
            self._active = started["run_id"]
            return self._active

    def _started(self, started: dict, ready: threading.Event, run_id: int) -> None:
        """A background attempt began: the first one releases `start_run`; a restart becomes the active run (D-117)."""
        if "run_id" not in started:
            started["run_id"] = run_id
            ready.set()
            return
        with self._lock:  # start_run holds the lock until it has set the first run active
            self._active = run_id

    def _attempts(self, store: Store, model: ChatModel, item_id: str, *, on_start=None, on_step=None, on_attempt=None) -> list:
        """D-105/D-117 on the product path (R-348, R-359): the item's attempts under the project's escalation, each on the
        start state (a lost attempt's edits go to its try branch, D-031); no restart outside git, where nothing restores it."""
        esc = escalation(self.cfg.escalation)
        on_start = self._engine_at_start(store, item_id, on_start)
        folder = checkout_flow.folder_for(self, item_id)  # D-221: the project's working tree, or the item's checkout; mounts that are missing refuse here, before anything runs

        def attempt(k: int):
            p = esc.profile_for(k)  # D-118: a later attempt's profile brings its own output cap
            rc = self.cfg.run_config() if p is None else replace(self.cfg.run_config(), max_output_tokens=self.cfg.cap(p.thinking))
            out = run_item(store, model_for(model, esc, k), item_id, folder, rc, on_start=on_start, on_step=on_step, project=self.ws)
            if on_attempt:
                on_attempt(out)
            return out
        return run_attempts(attempt, lambda o: o.end_reason, self.cfg.restarts if gitops.is_repo(folder) else 0, esc)

    def _engine_at_start(self, store: Store, item_id: str, on_start):
        """D-213's amendment (R-882, R-902): once per run, at its start, the engine of the load is read (no model call) and kept as an EV record linked to the item, with the line
        that says when it differs from the last record. Only a run on the configured model: a run with a model of the caller's (a test's fake) reads nothing. A restart (D-117) is
        the same load and is not recorded again."""
        if self._model_factory is not None or self.cfg.backend not in ("lmstudio", "llama-server"):
            return on_start
        done: list[int] = []

        def started(run_id: int) -> None:
            if not done:
                done.append(run_id)
                rid, diff = record_engine(store, preflight.read_engine(self.cfg), item_id=item_id, note=f"run {run_id}")
                if diff:
                    self.engine_notice(f"{diff} ({rid})")
            if on_start:
                on_start(run_id)
        return started

    def _folder_of_run(self, store: Store, run_id: int) -> Path:
        """The folder a resumed run continues in (D-221): its item's checkout, or the project's working tree."""
        return checkout_flow.folder_for(self, store.run(run_id)["item_id"])

    def run_foreground(self, item_id: str, resume: int | None = None, on_step=None, on_attempt=None):
        """Run in the calling thread (the CLI), with the same model check as start_run; returns the last attempt's outcome."""
        if self.active_run():
            raise RunRefused(f"run {self._active} is still active; one run at a time")
        model = self._model()
        if resume is None:
            return self._attempts(self.store, model, item_id, on_step=on_step, on_attempt=on_attempt)[-1]
        out = resume_run(self.store, model, resume, self._folder_of_run(self.store, resume), self.cfg.run_config(), on_step=on_step, project=self.ws)
        if on_attempt:
            on_attempt(out)
        return out

    def wait(self, timeout: float | None = None) -> None:
        """Block until the active run ends (CLI and tests)."""
        if self._thread:
            self._thread.join(timeout)

    def run_status(self, run_id: int) -> dict:
        row = self.store.run(run_id)
        steps = [
            {"step": i + 1, "id": s["id"], "action": s["action"] or "INVALID", "result": clip(s["result"], 300)}
            for i, s in enumerate(self.store.run_steps(run_id))
        ]
        if row["ended"]:
            state = "ended"
        elif self.active_run() == run_id:
            state = "running"
        elif run_id in self._errors:
            state = f"crashed: {self._errors[run_id]}; resume with start_run(item, resume_run={run_id})"
        else:
            state = f"interrupted: the harness stopped mid-run; resume with start_run(item, resume_run={run_id})"
        summary = ""
        if row["ended"]:
            blocks = [b for b in self.store.chat(limit=100000) if b.author == "tool" and b.text.startswith(f"Run {run_id} ")]
            summary = blocks[-1].text if blocks else ""
        later = [r["id"] for r in self.store.runs_of(row["item_id"]) if r["id"] > run_id]
        return {
            "run": run_id, "item": row["item_id"], "state": state, "end_reason": row["end_reason"],
            "next_run": later[0] if later else None,  # D-117: the restart, or a later run of the item
            "commit": row["commit_sha"], "branch": row["branch"], "steps": steps, "summary": summary,
            **self._where(row["item_id"]),
        }

    def _where(self, item_id: str) -> dict:
        """D-221: where an item's result is, in a project whose runs happen in a checkout of their own: the branch and the checkout (nothing is added in the default mode)."""
        if not checkout_flow.separate(self):
            return {}
        path = checkout_dir(self.ws, item_id)
        return {"result_branch": branch_of(item_id), "checkout": str(path) if path.is_dir() else None}

    def get_diff(self, run_id: int) -> str:
        """The run's changes: its commit, its attempt branch, or the working tree while it runs."""
        row = self.store.run(run_id)
        if not gitops.is_repo(self.ws):
            return "the workspace is not a git repository"
        where = self._where(row["item_id"])
        head = (f"branch {where['result_branch']}, checkout {where['checkout'] or '(removed)'}\n" if where else "")  # D-221: said first, in a project with checkouts
        folder = Path(where["checkout"]) if where.get("checkout") else self.ws  # the working tree a running run changes is the checkout's
        if row["commit_sha"]:
            out = gitops._git(self.ws, "show", "--stat", "--patch", row["commit_sha"])
        elif row["branch"]:
            out = gitops._git(self.ws, "diff", f"HEAD...{row['branch']}")
        else:
            out = gitops._git(folder, "diff") + "\nuntracked: " + ", ".join(gitops.changed_files(folder))
        return head + (clip(out, DIFF_CLIP) or "(no changes)")

    # -- reading (the query layer, §8) ------------------------------------------------------------
    def search(self, text: str, domain: str | None = None) -> dict:
        """Hits plus what was searched (LOOKUP-1): an empty result says how much it looked through."""
        rep = self.store.search_report(text, domain=domain)
        return {"hits": [{"ref": r, "text": t} for r, t in rep["hits"]], "searched": rep["searched"], "index_complete": rep["index_complete"]}

    def recall(self, anchor: str) -> list[dict]:
        return [{"anchor": b.label, "author": b.author, "text": b.text} for b in query.recall(self.store, anchor)]

    def decisions(self, domain: str | None = None) -> list[dict]:
        return [
            {"id": r.id, "title": r.title, "body": r.body, "worked_out_in": anchors, "review": self.store.needs_review(r.id)}
            for r, anchors in query.decisions(self.store, domain=domain)
        ]

    def domain(self, tag: str) -> dict:
        p = query.domain_page(self.store, tag)
        return {
            "tag": p.tag, "title": p.title, "description": p.description,
            "decisions": [f"{r.id}: {r.title}" for r in p.decisions], "steers": [f"{r.id}: {r.title}" for r in p.steers],
            "open_items": [f"{r.id} [{r.status}]: {r.title}" for r in p.open_items],
            "open_questions": [f"{r.id}: {r.title}" for r in p.open_questions],
            "review": [f"{r.id}: {note}" for r, note in p.review], "blocks": p.block_count,
        }

    def record(self, rid: str) -> dict:
        r = self.store.record(rid)
        return {
            "id": r.id, "kind": r.kind, "title": r.title, "body": r.body, "status": r.status, "domains": list(r.domains),
            "links": [f"{f} --{t}--> {to}" for f, to, t in r.links],
            "history": [f"{e['at']} {e['status']} {e['note']}".strip() for e in self.store.history(rid)],
        }


__all__ = ["Harness", "RunRefused", "StoreError"]
