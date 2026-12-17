"""D-205: a second model writes the sentences of each slice's brief on the code-written cut; code refuses what does not fit.

    uv run python -m spikes.plan_brief --item E15 --model <name> --base-url <url> --label pl-plan-e15
    uv run python -m spikes.plan_brief --item E15 --model x --base-url http://127.0.0.1:1 --label pl-plan-dry --dry-run

Cuts the item by code (D-203), then calls the model once per slice (a refusal gets one repair turn), records every call in
runs/p0/<label>/store.db and writes bench/spreadsheet/splits/<name>.toml (`--name`, default <item>-plan), which `bench.split --item <name>`
runs. A split file that already exists is refused before any call: the committed plan files are measured inputs.
Exits non-zero when a slice has no brief (no file is written then). `--dry-run` prints each slice's messages and calls nothing.
The server must already run with the model loaded; no GPU is started here.

`--thinking` and `--max-tokens` are the brief calls' client setting and reply cap (D-205's values are off and 1,024; R-752).
`--name-files` (D-208) first asks, in one thinking-on call, which files each slice must change; code turns the names into the
slices' write roots, the facts follow those roots, and the briefs are written on that split. Off by default.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from bench.kit import Project
from bench.proofs import proof_file
from bench.runner import run_preflight
from locarness.brief_writer import MAX_TOKENS, BriefResult, brief_messages, plan_file, plan_target, python_files, write_briefs
from locarness.llm import DEFAULT_BASE_URL, OpenAICompatModel
from locarness.slice_files import SliceFiles, files_messages, name_files, roots_note
from locarness.slicer import split_with_roots
from locarness.slicer_check import generate, visible_names
from locarness.slicer_split import read_records, render
from locarness.store import Store
from spikes.p0.run import RUNS


def result_line(r: BriefResult) -> str:
    verdict = "fits" + (" after a repair turn" if r.calls == 2 else "") if r.brief else "REFUSED: " + "; ".join(r.reasons)
    return f"{r.id}: {verdict} | calls {r.calls}, tokens {r.prompt_tokens}+{r.completion_tokens}, {r.seconds:.1f}s"


def files_line(f: SliceFiles) -> str:
    named = "no block" if f.named is None else list(f.named)
    return (f"{f.id}: code's roots {list(f.code_roots)} -> final {list(f.final)} | named {named}"
            + (f" | refused {[f'{n} ({why})' for n, why in f.refused]}" if f.refused else "") + (" | second call made" if f.second_call else ""))


def plan_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--item", required=True, help="the parent item, e.g. E15")
    ap.add_argument("--model", required=True, help="the model's name on the server")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--label", required=True, help="the run's folder under runs/p0; starts with pl-")
    ap.add_argument("--roots", nargs="+", default=["sheet"], help="the project's code folders, relative to the workspace")
    ap.add_argument("--dry-run", action="store_true", help="print each slice's messages; call no model, need no server")
    ap.add_argument("--thinking", action="store_true", help="the brief calls' client with thinking on (default off)")
    ap.add_argument("--max-tokens", type=int, default=MAX_TOKENS, help="the brief calls' reply cap (default %(default)s)")
    ap.add_argument("--name", help="the split's name, bench/spreadsheet/splits/<name>.toml (default <item>-plan); a file that exists is never overwritten")
    ap.add_argument("--name-files", action="store_true", help="D-208: one thinking-on call names each slice's files first (default off)")
    return ap


def print_dry_run(a: argparse.Namespace, parent, split, code: dict[str, str]) -> None:
    """Every call's messages, nothing sent. The briefs' messages are on the roots code cut; with --name-files the answer changes them."""
    if a.name_files:
        system, user = files_messages(parent.title, parent.request, split, code)
        print(f"===== files call: system =====\n{system['content']}\n===== files call: user ({len(user['content'])} characters) =====\n{user['content']}")
        print("===== the brief messages below are on code's roots; with --name-files the files call's answer changes them =====")
    for s in split.slices:
        system, user = brief_messages(parent.title, parent.request, split, s.id, code)
        print(f"===== {s.id}: system =====\n{system['content']}\n===== {s.id}: user ({len(user['content'])} characters) =====\n{user['content']}")


def main() -> None:
    ap = plan_parser()
    a = ap.parse_args()
    if not a.label.startswith("pl-"):
        ap.error("product-loop labels start with pl- (they share runs/p0 with the spike)")
    project = Project()
    parent = project.by_id[a.item]
    try:
        target = None if a.dry_run else plan_target(project.root / "splits", a.name or f"{a.item}-plan")
    except (FileExistsError, ValueError) as e:
        ap.error(str(e))  # before the cut, the server check and every call
    proof = proof_file(project, parent)
    if proof is None:
        ap.error(f"{a.item} has no proof file, so it has no goals to cut by")
    hand_path = project.root / "splits" / f"{a.item}.toml"
    hand = read_records(hand_path.read_text())[1] if hand_path.exists() else []  # no hand cut (E12): each `visible` is the parent's own test (R-706)
    with tempfile.TemporaryDirectory(prefix="plan-brief-") as tmp:
        ws = Path(tmp) / "ws"
        project.make_workspace(parent, ws)
        split, text = generate(ws, proof, parent.id, parent.title, parent.visible, hand, a.roots)
        code, workspace = python_files(ws, a.roots), set(python_files(ws, ["."]))
        if a.dry_run:
            return print_dry_run(a, parent, split, code)
        problem, note = run_preflight(a.base_url, a.model)  # D-213: before the first model call
        if note:
            print(note)
        if problem:
            ap.error(problem)
        out = RUNS / a.label
        out.mkdir(parents=True, exist_ok=True)
        store, note = Store(out / "store.db"), ""
        if a.name_files:
            files = name_files(OpenAICompatModel(a.model, a.base_url, thinking=True), store, parent.title, parent.request, split, code, a.roots)
            print("\n".join(files_line(f) for f in files))
            visible = visible_names(split, hand, parent.visible)
            split = split_with_roots(ws, proof, split, {f.id: f.final for f in files}, parent.title, a.roots)
            text, note = render(split, visible), roots_note(a.model, files)
    results = write_briefs(OpenAICompatModel(a.model, a.base_url, thinking=a.thinking), store, parent.title, parent.request, split, code, workspace, a.max_tokens)
    print("\n".join(result_line(r) for r in results))
    plan = plan_file(parent.id, a.model, read_records(text)[1], results, note)
    if plan is None:
        sys.exit(f"{a.item}: a slice has no brief, no file written; the calls are in {out / 'store.db'}")
    target.write_text(plan)
    print(f"written {target.relative_to(project.root.parent.parent)}")


if __name__ == "__main__":
    main()
