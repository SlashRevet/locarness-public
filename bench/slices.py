"""An item cut into slices, run through the PRODUCT loop (D-202, R-686…R-688; PLAN-8 (1) and (3)).

The slices (`bench/<project>/splits/<item>.toml`) run in order in ONE workspace, which starts from the parent's start
state. Each slice is a brief in Claude Code's session shape (FOUNDATION §5.1): its request, the files it may write
(`write_roots`, single files allowed), its share of the parent's goals (`goals`, names in the parent's proof file), and a
`background` that reaches the prompt through the run's spec with the handover of the slices before it. The parent's
hidden tests score the shared workspace at the end, so the result compares with the parent run whole. Layout under
runs/p0/<label>/: `ws/`, per slice `<slice>.jsonl` and `<slice>-work/store.db`, and `summary.json`.

D-206: code decides whether a slice hands its files on. When a slice's attempt ends, whatever its ending, the slice's
acceptance runs once on the workspace (`locarness/handoff.py`, the check `done` runs; an `accepted` ending is that check
already) and the entry says `handed_on`. A slice that is not handed on is attempted again through the one restart mechanism
(`locarness/attempts.py`, `opts.restarts`, `opts.escalation`) on the workspace as it was before the slice, with a fresh
history and the slice's fresh budget; an earlier attempt keeps its steps as `<slice>-a<n>.jsonl` and `<slice>-a<n>-work/`
(D-105). A slice still not handed on after its last attempt gives the workspace back as it was before it, no later slice
runs, and the parent ends with that slice's ending and names it (`stopped_at`).

D-212: a slice that is not handed on and was refused a write, by its write roots, to a file an earlier handed-on slice owns is attempted
once more with that file added to its roots (`bench/widen.py`), whatever its ending, with the first attempt's profile; the restart is
counted against `opts.restarts` and the entry says what was widened (`widened`: the file and the slice that owned it).
"""
from __future__ import annotations

import hashlib
import shutil
import time
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from bench.kit import TEST_CMD, Item, Project
from bench.proofs import goals as goals_of_file, goals_text, install_regression_proofs, install_share, proof_file
from bench.runner import BenchOptions, export_steps, move_aside, role_opening, run_config
from bench.widen import WIDEN, refused_writes, widened_record, widening, widening_owners
from locarness.attempts import escalation, model_for, run_attempts
from locarness.handoff import acceptance_green
from locarness.llm import ChatModel
from locarness.run import RunConfig, RunRefused, run_item
from locarness.slicer_split import goals_test_name
from locarness.store import Store, stored_step


@dataclass(frozen=True)
class Slice:
    id: str
    title: str
    visible: str  # its acceptance test: splits/tests/<name>, else tests_visible/<name>, else (D-209) its goals test, written by `install_slice`
    request: str
    write_roots: tuple[str, ...]
    background: str = ""
    goals: tuple[str, ...] = ()  # its share of the parent's proof goals (method names)
    tests: tuple[str, ...] = ()  # D-209: the test files `install_slice` puts in tests/ and the prompt shows; () = (visible,)

    @property
    def test_files(self) -> tuple[str, ...]:
        return self.tests or (self.visible,)


def load_slices(project: Project, parent_id: str) -> tuple[Item, list[Slice]]:
    """The parent item and its slices, in order; a goal not in the parent's proof file fails loud."""
    data = tomllib.loads((project.root / "splits" / f"{parent_id}.toml").read_text())
    parent = project.by_id[data["parent"]]
    known = set(goals_of_file(path)) if (path := proof_file(project, parent)) else set()
    out = []
    for s in data["sub"]:
        sl = Slice(s["id"], s["title"], s["visible"], s["request"], tuple(s["write_roots"]), s.get("background", "").strip(),
                   tuple(s.get("goals", ())))
        if unknown := set(sl.goals) - known:
            raise ValueError(f"{sl.id}: goals not in {parent.id}'s proof file: {sorted(unknown)}")
        out.append(sl)
    return parent, _with_tests(project, parent, out)


def _with_tests(project: Project, parent: Item, slices: list[Slice]) -> list[Slice]:
    """D-209: the last slice whose acceptance is its goals test (no hand-written file of that name) also gets the item's own test,
    so the whole item's acceptance is checked once, where it can pass."""
    if slices and (last := slices[-1]).visible == goals_test_name(last.id) and not _hand_written(project, last.visible):
        return [*slices[:-1], replace(last, tests=(last.visible, parent.visible))]
    return slices


def _hand_written(project: Project, name: str) -> bool:
    return (project.root / "splits" / "tests" / name).exists()


def brief_spec(spec: str, background: str, handover: list[str]) -> str:
    """The project's conventions, then this slice's background and what the slices before it did."""
    parts = [spec]
    if background:
        parts.append(f"# This slice\n{background}")
    if handover:
        parts.append("# The slices before this one\n" + "\n".join(handover))
    return "\n\n".join(parts)


def slice_config(project: Project, parent: Item, s: Slice, handover: list[str], opts: BenchOptions) -> RunConfig:
    """The bench's run config for the parent, narrowed to the slice: its write roots, the tests it is accepted on shown (D-209: its
    goals test and, for the last slice, the item's own), its brief."""
    base = run_config(project, parent, role_opening(opts.role), opts)
    return replace(base, write_roots=list(s.write_roots), show_roots=["sheet", *(f"tests/{t}" for t in s.test_files)],
                   spec=brief_spec(base.spec, s.background, handover))


def start_workspace(project: Project, parent: Item, ws: Path, opts: BenchOptions) -> None:
    """The parent's start state without its own visible test (a slice brings it); the earlier items' regression proofs
    with the `prove` hook, as the bench installs them for the parent."""
    project.make_workspace(parent, ws)
    (ws / "tests" / parent.visible).unlink()
    if "prove" in opts.hooks and opts.regression_proofs:
        install_regression_proofs(project, parent, ws)


def install_slice(project: Project, parent: Item, s: Slice, ws: Path, opts: BenchOptions) -> int:
    """The slice's acceptance tests into tests/ (`install_test` for each) and, with `prove`, its share of the parent's goals into the
    proof folder; returns its number of goals. A `prove` slice without goals fails loud (it would silently be a plain run)."""
    for name in s.test_files:
        install_test(project, parent, s, name, ws)
    if "prove" not in opts.hooks:
        return 0
    if not s.goals:
        raise ValueError(f"{s.id}: a prove run needs the slice's goals")
    path = proof_file(project, parent)
    install_share(path, ws, s.goals)
    return len(s.goals)


def install_test(project: Project, parent: Item, s: Slice, name: str, ws: Path) -> None:
    """One acceptance test file into tests/. A hand-written file under splits/tests/ wins; else the slice's own goals test is written
    from its share of the parent's proof file (D-209); else the file is the item's own, from tests_visible/."""
    hand = project.root / "splits" / "tests" / name
    if hand.exists():
        shutil.copy(hand, ws / "tests" / name)
    elif name == goals_test_name(s.id):
        path = proof_file(project, parent)
        if path is None or not s.goals:
            raise ValueError(f"{s.id}: a goals test needs the slice's goals and the parent's proof file")
        (ws / "tests" / name).write_text(goals_text(path, s.goals))
    else:
        shutil.copy(project.root / "tests_visible" / name, ws / "tests" / name)


def sheet_hashes(ws: Path) -> dict[str, str]:
    return {str(p.relative_to(ws)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ws / "sheet").rglob("*.py"))}


def keep_state(ws: Path) -> dict[str, bytes]:
    """D-206: the workspace as it is, every file's bytes by relative path; what a restart and a stop put back."""
    return {str(p.relative_to(ws)): p.read_bytes() for p in sorted(ws.rglob("*")) if p.is_file()}


def restore_state(ws: Path, kept: dict[str, bytes]) -> None:
    """The workspace exactly as `keep_state` saw it: files written since are gone, changed ones are as they were."""
    for child in ws.iterdir():
        shutil.rmtree(child) if child.is_dir() and not child.is_symlink() else child.unlink()
    for rel, data in kept.items():
        (ws / rel).parent.mkdir(parents=True, exist_ok=True)
        (ws / rel).write_bytes(data)


def attempt_slice(project: Project, parent: Item, s: Slice, model: ChatModel, opts: BenchOptions, out: Path, ws: Path,
                  handover: list[str], k: int) -> tuple[dict, list[str]]:
    """Attempt `k` of one slice through the product loop in the shared workspace: its summary entry (no score: the parent's is) and
    the files the attempt was refused a write to by its write roots (D-212). Before attempt k > 1 the previous attempt's steps and
    work folder move aside (D-105)."""
    if k > 1:
        move_aside(out, s.id, k)
    budget = opts.budget + opts.budget_per_goal * install_slice(project, parent, s, ws, opts)
    work = out / f"{s.id}-work"
    work.mkdir(parents=True, exist_ok=True)
    store = Store(work / "store.db")
    store.add_domain(parent.domain, parent.domain, kind="code")
    pid = store.add_item(s.title, s.request, primary=parent.domain, accept=TEST_CMD, budget=budget, author="user", hooks=opts.hooks)
    store.set_status(pid, "approved")
    before, t0, refused = sheet_hashes(ws), time.monotonic(), ""
    try:
        config = slice_config(project, parent, s, handover, opts)
        outcome = run_item(store, model, pid, ws, config)
    except RunRefused as e:
        outcome, refused = None, str(e)
    rows = store.run_steps(outcome.run_id) if outcome else []
    export_steps(rows, out / f"{s.id}.jsonl")
    after = sheet_hashes(ws)
    last = (stored_step(rows[-1]) or {}).get("call", {}).get("args", {}) if rows else {}
    return ({"item": s.id, "end_reason": outcome.end_reason if outcome else "refused", "steps": len(rows),
             "invalid_steps": sum(1 for r in rows if not r["valid"]), "seconds": round(time.monotonic() - t0, 1),
             "budget": budget, "changed": sorted(k for k in after if before.get(k) != after[k]),
             "summary": str(last.get("summary") or last.get("reason") or ""),
             "guards": outcome.report.get("guards", {}) if outcome else {}, **({"refused": refused} if refused else {})},
            refused_writes(rows, config.write_roots) if outcome else [])


def handed_on(project: Project, parent: Item, s: Slice, entry: dict, ws: Path, handover: list[str], opts: BenchOptions) -> bool:
    """D-206: whether the attempt's files go on. An `accepted` ending is the check `done` ran on these files, which have not
    changed since; any other ending runs the check once now."""
    return entry["end_reason"] == "accepted" or acceptance_green(ws, TEST_CMD, slice_config(project, parent, s, handover, opts), opts.hooks)


def run_slice(project: Project, parent: Item, s: Slice, model: ChatModel, opts: BenchOptions, out: Path, ws: Path,
              handover: list[str], owners: dict[str, str] | None = None) -> dict:
    """D-206: the slice's attempts, the last one's entry with `attempts`, `first_end` (when it restarted) and `handed_on`. A
    restart puts the workspace back as it was before the slice; so does a slice that is still not handed on after its last.
    D-212: `owners` (file -> an earlier handed-on slice) lets a refused write to such a file be the cause of one more attempt, with the
    file added to the slice's roots and the first attempt's profile; the entry then says `widened`. A slice is widened at most once;
    the attempts, widened or not, are at most `opts.restarts` further ones."""
    kept, esc = keep_state(ws), escalation(opts.escalation)
    esc = replace(esc, restart_on=(*esc.restart_on, WIDEN))
    state: dict = {"roots": s.write_roots, "widened": {}, "next": {}}

    def attempt(k: int) -> tuple[dict, bool]:
        if k > 1:
            restore_state(ws, kept)
        widened_now = bool(state["next"])
        if widened_now:
            state["widened"], state["roots"], state["next"] = state["next"], (*state["roots"], *state["next"]), {}
        sl = replace(s, write_roots=state["roots"])
        entry, refused = attempt_slice(project, parent, sl, model if k == 1 or widened_now else model_for(model, esc, k), opts, out, ws, handover, k)
        green = handed_on(project, parent, sl, entry, ws, handover, opts)
        if not green and not state["widened"]:
            state["next"] = widening(refused, owners or {}, state["roots"], slice_config(project, parent, sl, handover, opts).protected)
        return entry, green

    tries = run_attempts(attempt, lambda t: None if t[1] else (WIDEN if state["next"] else t[0]["end_reason"]), opts.restarts, esc)
    entry, green = tries[-1]
    if not green:
        restore_state(ws, kept)
    return {**entry, "seconds": round(sum(t[0]["seconds"] for t in tries), 1), "attempts": len(tries),
            **({"first_end": tries[0][0]["end_reason"]} if len(tries) > 1 else {}), "handed_on": green,
            **({"widened": widened_record(state["widened"])} if state["widened"] else {})}


def handover_line(s: Slice, e: dict) -> str:
    return f"- {s.id} {s.title}: {e['end_reason']}. {e['summary']} Changed: {', '.join(e['changed']) or 'nothing'}."


def parent_entry(project: Project, parent: Item, slices: list[Slice], entries: dict[str, dict], stopped: Slice | None, model: ChatModel,
                 ws: Path, out: Path) -> dict:
    """The parent's entry, scored on the shared workspace as it is: its ending is `accepted` when every slice was, else the
    first slice's ending that was not; when the split stopped (D-206), the stopped slice's ending, and `stopped_at` names it."""
    ends = [e["end_reason"] for e in entries.values()]
    score = project.score(parent, ws, out / "score")
    return {"item": parent.id, "model": model.label, "loop": "product-split",
            "end_reason": entries[stopped.id]["end_reason"] if stopped else next((x for x in ends if x != "accepted"), "accepted"),
            "steps": sum(e["steps"] for e in entries.values()), "seconds": round(sum(e["seconds"] for e in entries.values()), 1),
            "hidden_passed": score["hidden_passed"], "hidden_total": score["hidden_total"],
            **({"hidden_note": score["hidden_note"]} if "hidden_note" in score else {}),  # D-214
            "regressions": score["regressions"], "slices": [s.id for s in slices], **({"stopped_at": stopped.id} if stopped else {}),
            **({"widened": widened} if (widened := {i: e["widened"] for i, e in entries.items() if e.get("widened")}) else {})}


def run_split(project: Project, parent_id: str, model: ChatModel, opts: BenchOptions, out: Path) -> dict[str, dict]:
    """Every slice in order until one is not handed on (D-206), then the parent's hidden tests on the shared workspace; the
    entries by id, the parent's last."""
    parent, slices = load_slices(project, parent_id)
    ws = out / "ws"
    if ws.exists():
        shutil.rmtree(ws)
    start_workspace(project, parent, ws, opts)
    entries, handover, stopped = {}, [], None
    for s in slices:
        entries[s.id] = e = run_slice(project, parent, s, model, opts, out, ws, handover, widening_owners(slices, entries))
        if not e["handed_on"]:
            stopped = s
            break
        handover.append(handover_line(s, e))
    entries[parent.id] = parent_entry(project, parent, slices, entries, stopped, model, ws, out)
    return entries


__all__ = ["Slice", "brief_spec", "keep_state", "load_slices", "restore_state", "run_split", "slice_config"]
