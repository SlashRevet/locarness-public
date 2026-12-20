"""`lc`: the command-line frontend of the store (FE-1: a thin client, no logic of its own).

    lc init                                       create .locarness/project.db here
    lc start --initial                            ONBOARD-1 (D-107): read the project once, write what it found to the store
    lc start                                      every later start (refuses without an initial run; the rest is not built yet)
    lc domain add auth "Authentication" --code    add a domain
    lc say plan "markdown text" [--user]          append text to the chat, split into anchored blocks
    lc resolve auth.40-47                         blocks of an anchor or range, word for word
    lc record add D "Use argon2" --domain auth --from auth.3-4
    lc supersede D-001 "Use scrypt" --body "why"  a changed decision is a new record
    lc show D-001                                 one record with domains, links, history
    lc item add "Token refresh" --goal "..." --primary auth --accept "pytest tests/auth"
    lc find parse_word                            D-127: where a name is defined (file:lines, domain, decisions)
    lc hook pre-tool-use < payload.json           D-127: a Claude Code hook of goal 1's door (context only, fail-open)
    lc hooks install [--write]                    D-127: the door's hooks in this project's .claude/settings.json
    lc status P-001 approved                      change a record's status (history is kept)
    lc search argon2 [--domain auth]              keyword search over blocks and records
    lc chat [--after SEQ]                         the chat in order
    lc approve P-001                              approve an item for code mode
    lc model up [fast-16k|wide-32k|gpt-oss-20b]   load the configured model (explicit GPU use, D-034, D-215)
    lc model status                               is the model loaded?
    lc run P-001 [--resume RUN]                   run an item in the foreground, one line per step
    lc runs [P-001]                               runs with their end reason, commit or branch
    lc link D-001 file:src/x.py touches           add a typed link
    lc review                                     decisions flagged because their files changed
    lc reviewed D-001 [--note "still valid"]      clear a review flag

The workspace is the current directory (or $LOCARNESS_WORKSPACE); its store is
.locarness/project.db (or $LOCARNESS_DB) and its config .locarness/config.toml.

Layout (D-047 a): `main` parses with `lc_parser` (one builder per command, `cli_parsers.py`) and hands the
command to `_run`, which dispatches to one handler per command (this module).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import config as config_mod
from . import door, preflight
from .backend import record_load
from .engine_record import record_engine
from .blocks import split_markdown
from .cli_candidates import cmd_candidates
from .cli_door import COMMANDS as DOOR_COMMANDS
from .cli_delegated import cmd_checkouts, cmd_delegated, cmd_review_done, cmd_take
from .cli_escalate import cmd_escalate
from .cli_headless import cmd_headless
from .cli_goals import add_with_record, cmd_goals
from .cli_parsers import lc_parser
from .service import Harness
from .budget import PER_GOAL, item_budget
from .checkout_paths import branch_of
from .checkouts import remove_checkout
from .store import Store, StoreError


def _workspace() -> Path:
    return Path(os.environ.get("LOCARNESS_WORKSPACE", ".")).resolve()


def _db_path() -> Path:
    return Path(os.environ.get("LOCARNESS_DB", _workspace() / ".locarness" / "project.db"))


def _open(create: bool = False) -> Store:
    path = _db_path()
    if not create and not path.exists():
        sys.exit(f"no store at {path}; run `lc init` first")
    path.parent.mkdir(parents=True, exist_ok=True)
    return Store(path)


def _harness() -> Harness:
    cfg = config_mod.load_config(_workspace())
    cfg.db_file = _db_path()
    return Harness(cfg.workspace, cfg=cfg)


def _seqs(store: Store, refs: list[str]) -> list[int]:
    return [b.seq for ref in refs for b in store.resolve(ref)]


def main(argv: list[str] | None = None) -> int:
    a = lc_parser().parse_args(argv)
    try:
        return _run(a)
    except StoreError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


# -- commands that open no store first: start, init, model -------------------------------------------------
def _init() -> int:
    if "LOCARNESS_DB" not in os.environ:
        print(f"config: {config_mod.init_workspace(_workspace())}")
    store = _open(create=True)
    print(f"store ready: {store.path}")
    return 0


def _start(initial: bool) -> int:
    """`lc start --initial` runs ONBOARD-1 (D-107) and prints its report; `lc start` refuses without one."""
    from .onboard.run import MARKER, initial_run
    root = _workspace()
    if not initial:
        if not (root / MARKER).is_file():
            sys.exit("ONBOARD-1: lc start refuses without an initial run; run `lc start --initial` first (D-107)")
        print(f"initial run found ({root / MARKER}); the normal start (model up, store, UI) is not built yet (D-107 builds the initial run)")
        return 0
    if "LOCARNESS_DB" not in os.environ:
        config_mod.init_workspace(root)
    cfg = config_mod.load_config(root)
    report = initial_run(root, _open(create=True), cfg)
    print("\n".join(report.lines()))
    print(f"\n{report.marker} written in {report.seconds:.1f} s; name the domains, then confirm or reject the candidates")
    print("\n" + "\n".join(door.closing_lines(root)))  # D-127 step 6: the door is shown, never written here (R-581)
    return 0


def _cmd_model(a: argparse.Namespace) -> int:
    """`lc model up [profile]` loads the configured model (explicit GPU use, D-034); `lc model status` asks."""
    cfg = config_mod.load_config(_workspace())
    backend = cfg.model_backend()  # D-122: LM Studio by default, llama-server when [model] backend names it
    if a.action == "up":
        print("$ " + " ".join(backend.command(a.profile)))
        r = backend.up(a.profile)
        if r.ok and r.record is not None and _db_path().exists():
            print(f"recorded as {record_load(_open(), r)}")  # the server's flags in the project's record (D-122)
        if not r.ok:
            print(f"load failed:\n{r.detail}")
            return 1
        failures = preflight.check_config(cfg) if cfg.backend == "lmstudio" else []  # D-213: a load that succeeded is read back
        _print_engine(cfg, record=True)  # D-213's amendment (R-882): the engine is recorded, not enforced: the verdict below is unchanged
        print("loaded" if not failures else preflight.message(failures))
        return 0 if not failures else 1
    print(f"{cfg.model_id} ({cfg.model_key}, {cfg.profile}, {backend.name}): {'loaded' if backend.loaded() else 'not loaded'}")
    _print_engine(cfg, record=False)
    if cfg.backend == "lmstudio":
        failures = preflight.check_config(cfg)  # D-213: and whether it is the configured load
        print("PRE-1: the load is the configured one" if not failures else preflight.message(failures))  # a report: the exit code stays 0, as it was
    return 0


def _print_engine(cfg, record: bool) -> None:
    """The engine line of the load (package, version, draft); at `up` it is also kept in the store, with the line that says when it differs from the last record."""
    engine = preflight.read_engine(cfg)
    print(engine.line())
    if record and _db_path().exists():
        rid, diff = record_engine(_open(), engine, note="lc model up")
        print(f"{diff} ({rid})" if diff else f"engine recorded as {rid}")


# -- commands on the harness: approve, runs (the report), run (a start or a --resume) -----------------------
def _print_outcome(out) -> None:
    """One line per ended run; a restart (D-117) prints its own after the first."""
    where = f", commit {out.commit_sha[:10]}" if out.commit_sha else (f", branch {out.branch}" if out.branch else "")
    by = " (accepted by code at the budget's end, D-218)" if out.report.get("guards", {}).get("budget_done") else ""
    print(f"run {out.run_id}: {out.end_reason} after {out.steps} steps{where}{by}", flush=True)


def _cmd_approve(a: argparse.Namespace, h: Harness) -> None:
    print(h.approve_item(a.id, via="CLI") + " -> approved")


def _cmd_runs(a: argparse.Namespace, h: Harness) -> None:
    rows = h.store.runs_of(a.id) if a.id else h.store.db.execute("SELECT * FROM runs ORDER BY id").fetchall()
    for r in rows:
        where = f"commit {r['commit_sha'][:10]}" if r["commit_sha"] else (f"branch {r['branch']}" if r["branch"] else "")
        print(f"run {r['id']:3} {r['item_id']:7} {r['end_reason'] or 'unfinished':11} {where}")


def _cmd_run(a: argparse.Namespace, h: Harness) -> None:
    item = a.id or (h.store.run(a.resume)["item_id"] if a.resume else None)
    if not item:
        sys.exit("give an item id, or --resume RUN")
    show = lambda s: print(f"  [{s.n:2}] {s.action or 'INVALID':11} {s.result.splitlines()[0][:90] if s.result else ''}", flush=True)  # noqa: E731
    h.engine_notice = lambda line: print(line, flush=True)  # D-213's amendment: said once at the run's start, when the engine differs
    h.run_foreground(item, resume=a.resume, on_step=show, on_attempt=_print_outcome)  # D-117: one line per attempt


# -- commands on the store -----------------------------------------------------------------------------------
def _cmd_domain(a: argparse.Namespace, store: Store) -> None:
    if a.dcmd == "add":
        store.add_domain(a.tag, a.title, kind="code" if a.code else "meta", description=a.desc)
        print(f"domain {a.tag} added")
    else:
        for row in store.domains():
            print(f"{row['tag']:12} {row['kind']:5} {row['title']}  (next n = {row['next_n']})")


def _cmd_say(a: argparse.Namespace, store: Store) -> None:
    ex = store.start_exchange()
    for kind, text in split_markdown(a.text):
        b = store.add_block(a.tag, text, kind=kind, author="user" if a.user else "model", important=a.important, exchange_id=ex)
        print(f"[{b.label}] {text.splitlines()[0][:70]}" if b.anchor else f"(heading) {text}")
    store.end_exchange(ex, "answered")


def _cmd_resolve(a: argparse.Namespace, store: Store) -> None:
    for b in store.resolve(a.anchor):
        print(f"[{b.label}] ({b.author}, #{b.seq})\n{b.text}\n")


def _cmd_record(a: argparse.Namespace, store: Store) -> None:
    rid = store.add_record(a.kind, a.title, a.body, domains=a.domain, author=a.author, status=a.status, worked_out_in=_seqs(store, a.from_))
    print(rid)


def _cmd_supersede(a: argparse.Namespace, store: Store) -> None:
    print(store.supersede(a.id, a.title, a.body, author="user", worked_out_in=_seqs(store, a.from_)))


def _cmd_show(a: argparse.Namespace, store: Store) -> None:
    rec = store.record(a.id)
    print(f"{rec.id} [{rec.status}] {rec.title}\n  domains: {', '.join(rec.domains)}")
    if rec.body:
        print(f"  {rec.body}")
    for f, t, typ in rec.links:
        print(f"  link: {f} --{typ}--> {t}")
    for e in store.history(rec.id):
        print(f"  {e['at']}  {e['status']}  {e['note']}")


def _cmd_item(a: argparse.Namespace, store: Store) -> None:
    if a.record:  # D-219: a goal record goes through the harness (its config, its sandbox); without one, as it always was
        return add_with_record(a, _harness())
    hooks = [h for h in a.hooks.split(",") if h]  # CLI-hooks: the hooks reach the item (D-108: a user project's goals need the prove hook)
    budget = item_budget(a.budget, _workspace(), a.goals, a.accept, hooks)  # CLI-budget: D-124, before the item exists
    rid = store.add_item(a.title, a.goal, primary=a.primary, accept=a.accept, touches=a.touches, budget=budget, author="user", worked_out_in=_seqs(store, a.from_), frame=a.frame,
                         hooks=hooks, goals=a.goals)
    print(rid)
    if budget != a.budget:
        print(f"  budget {budget}: {a.budget} + {PER_GOAL} per goal of {a.goals} (BUDGET-1, D-124)")


def _cmd_status(a: argparse.Namespace, store: Store) -> None:
    store.set_status(a.id, a.status, note=a.note)
    print(f"{a.id} -> {a.status}")
    if a.status == "dropped" and remove_checkout(_workspace(), a.id):  # D-221: a dropped item's checkout is removed; its branch is not
        print(f"  its checkout was removed (the branch {branch_of(a.id)} stays)")


def _cmd_search(a: argparse.Namespace, store: Store) -> None:
    rep = store.search_report(a.text, domain=a.domain)
    for ref, text in rep["hits"]:
        print(f"{ref:12} {text.splitlines()[0][:90]}")
    print(f"({rep['searched']})")


def _cmd_link(a: argparse.Namespace, store: Store) -> None:
    store.link(a.from_id, a.to_id, a.type)
    print(f"{a.from_id} --{a.type}--> {a.to_id}")


def _cmd_review(a: argparse.Namespace, store: Store) -> None:
    for rec, note in store.flagged():
        print(f"{rec.id:7} {rec.title}  ({note})")


def _cmd_reviewed(a: argparse.Namespace, store: Store) -> None:
    store.clear_review(a.id, a.note)
    print(f"{a.id}: review cleared")


def _cmd_chat(a: argparse.Namespace, store: Store) -> None:
    for b in store.chat(after_seq=a.after):
        label = f"[{b.label}]" if b.anchor else "      "
        print(f"{label:12} {b.author:5} {b.text}")


def _cmd_stats(a: argparse.Namespace, store: Store) -> None:
    import json
    from .slice_guards import collect_stats, format_stats
    s = collect_stats(store)
    print(json.dumps(s, indent=2) if getattr(a, "as_json", False) else format_stats(s))


# -- dispatch: one handler per command; what each needs opened first --------------------------------------
_WITHOUT_STORE = {"start": lambda a: _start(a.initial), "init": lambda a: _init(), "model": _cmd_model, "escalate": lambda a: cmd_escalate(a, _workspace()), "headless": lambda a: cmd_headless(a), **DOOR_COMMANDS}
_ON_HARNESS = {"approve": _cmd_approve, "runs": _cmd_runs, "run": _cmd_run, "goals": cmd_goals, "review-done": cmd_review_done, "delegated": cmd_delegated, "take": cmd_take, "checkouts": cmd_checkouts}
_ON_STORE = {
    "domain": _cmd_domain, "say": _cmd_say, "resolve": _cmd_resolve, "record": _cmd_record, "supersede": _cmd_supersede, "show": _cmd_show,
    "item": _cmd_item, "status": _cmd_status, "search": _cmd_search, "link": _cmd_link, "review": _cmd_review, "reviewed": _cmd_reviewed,
    "chat": _cmd_chat, "stats": _cmd_stats,
}


_STORE_EXIT = {"candidates": cmd_candidates}  # handlers on the store that return their own exit code


def _run(a: argparse.Namespace) -> int:
    """Hand the parsed command to its handler, opening the store or the harness first where it needs one."""
    if a.cmd in _STORE_EXIT:
        return _STORE_EXIT[a.cmd](a, _open())
    if a.cmd in _WITHOUT_STORE:
        return _WITHOUT_STORE[a.cmd](a)
    if a.cmd in _ON_HARNESS:
        _open()  # refuses cleanly when there is no store
        _ON_HARNESS[a.cmd](a, _harness())
        return 0
    _ON_STORE[a.cmd](a, _open())
    return 0


if __name__ == "__main__":
    sys.exit(main())
