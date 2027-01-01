"""`lc escalate`: copy-paste or API round-trip for `F-###` cloud/advisor escalation bundles."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .escalation import write_escalation_bundle
from .escalation_apply import apply_escalation_reply, query_advisor_api
from .repair import get_failure, load_failures
from .wave_escalation import write_wave_escalation


def add_parsers(sub) -> None:
    esc = sub.add_parser("escalate", help="inspect or apply cloud/advisor replies for blocked F-### failures")
    esub = esc.add_subparsers(dest="ecmd", required=True)
    esub.add_parser("list", help="list recorded F-### failures")

    sh = esub.add_parser("show", help="print self-contained escalation_F-###.md for copy-paste")
    sh.add_argument("id", help="failure id, e.g. F-001")
    sh.add_argument("--refresh", action="store_true", help="re-render bundle from current failure record")

    ap = esub.add_parser("apply", help="apply a pasted/saved advisor reply (JSON, diff, or plain text)")
    ap.add_argument("id", help="failure id, e.g. F-001")
    ap.add_argument("--file", type=Path, default=None, help="file containing the advisor reply")
    ap.add_argument("--text", default="", help="inline advisor reply text")
    ap.add_argument("--no-local", action="store_true", help="only apply patches / print brief; do not run local model")
    ap.add_argument("--budget", type=int, default=14, help="step budget for the advised local surgical pass")
    ap.add_argument("--model", default="", help="override local model id from config.toml")
    ap.add_argument("--base-url", default="", help="override local model base URL from config.toml")
    ap.add_argument("--context", type=int, default=0, help="override context_tokens from config.toml")
    ap.add_argument("--overwrite-snapshots", action="store_true", help="overwrite existing target files with best draft")

    au = esub.add_parser("auto", help="1-shot OpenAI-compatible advisor call + automatic patch/local retry")
    au.add_argument("id", help="failure id, e.g. F-001")
    au.add_argument("--advisor-url", required=True, help="OpenAI-compatible base URL (e.g. https://api.openai.com/v1)")
    au.add_argument("--advisor-model", required=True, help="advisor model name")
    au.add_argument("--advisor-key", default="", help="API key (defaults to $OPENAI_API_KEY)")
    au.add_argument("--no-local", action="store_true", help="only apply patches / print brief; do not run local model")
    au.add_argument("--budget", type=int, default=14, help="step budget for the advised local surgical pass")

    wv = esub.add_parser("wave", help="generate a Fact-vs-Inference Cross-Slice Wave Failure Report")
    wv.add_argument("--accept", default="", help="final-gate command to capture stdout/stderr")
    wv.add_argument("--diag-cmd", default="", help="optional read-only runtime diagnostic probe command")
    wv.add_argument("--write-roots", default=".", help="comma-separated writable roots")
    wv.add_argument("--protected", default=".git,.locarness,tests_proof", help="comma-separated protected paths")
    wv.add_argument("--out", type=Path, default=None, help="output markdown path (default: .locarness/escalations/wave_escalation.md)")
    wv.add_argument("--print", action="store_true", dest="print_md", help="print full markdown report to stdout")


def _read_reply_input(a: argparse.Namespace) -> str:
    if getattr(a, "file", None):
        return a.file.read_text(encoding="utf-8")
    if getattr(a, "text", ""):
        return str(a.text)
    if not sys.stdin.isatty():
        return sys.stdin.read()
    sys.exit("provide --file PATH, --text '...', or pipe the reply on stdin")


def _make_local_runner(ws: Path, budget: int, *, model_id: str = "", base_url: str = "", context_tokens: int = 0):
    from . import config as config_mod
    from .llm import OpenAICompatModel
    from dataclasses import replace
    from .run import run_item
    from .store import Store

    def _run_local(brief: str, rec: dict):
        cfg = config_mod.load_config(ws)
        store = Store(cfg.db_path)
        try:
            if not any(d["tag"] == "slice" for d in store.domains()):
                store.add_domain("slice", "Sliced tasks", kind="code")
            iid = store.add_item(
                f"Advised repair {rec['id']}: {rec.get('slice_title', '')}",
                brief,
                primary="slice",
                accept=rec["verification_cmd"],
                budget=budget,
                author="user",
            )
            store.set_status(iid, "approved", note=f"advised repair {rec['id']}")
            model = OpenAICompatModel(model_id or cfg.model_id, base_url or cfg.base_url, thinking=False)
            roots = list(rec.get("touched_files") or [])
            base_rc = cfg.run_config()
            rc = replace(
                base_rc,
                write_roots=roots,
                show_roots=roots,
                list_roots=["Makefile", "tests"],
                context_tokens=context_tokens or base_rc.context_tokens,
                max_output_tokens=max(base_rc.max_output_tokens, 8192),
                accept_must_fail=False,
                numbered_parts=True,
                forbid_large_rewrite_lines=80,
                git=False,
            )
            return run_item(store, model, iid, ws, rc, project=ws)
        finally:
            store.close()

    return _run_local


def _print_apply_result(res: dict) -> int:
    fid = res["failure_id"]
    if res["ok"]:
        print(f"{fid}: RESOLVED ({res['stage']})")
        if res.get("promotion"):
            print(f"  promoted: {res['promotion'].get('decision_id')} / {res['promotion'].get('regression_test')}")
        return 0
    print(f"{fid}: not yet resolved ({res['stage']})")
    if res.get("patch_report"):
        pr = res["patch_report"]
        print(f"  patches: applied={len(pr['applied'])} failed={len(pr['failed'])} refused={len(pr['refused'])}")
    if res["stage"] == "brief_ready":
        print("\n--- Advised Local Repair Brief ---\n")
        print(res["brief"])
    return 1


def cmd_escalate(a: argparse.Namespace, ws: Path) -> int:
    if a.ecmd == "list":
        recs = load_failures(ws)
        if not recs:
            print("(no recorded F-### failures)")
            return 0
        for r in recs:
            print(f"{r['id']:6s}  {r.get('status', 'open'):11s}  {r.get('slice_title', '')[:50]}  {r.get('escalation_bundle', '')}")
        return 0
    if a.ecmd == "show":
        rec = get_failure(ws, a.id)
        if rec is None:
            sys.exit(f"unknown failure id: {a.id}")
        bpath = ws / rec["escalation_bundle"] if rec.get("escalation_bundle") else None
        if a.refresh or not bpath or not bpath.is_file():
            bpath = Path(write_escalation_bundle(ws, a.id)["bundle_path"])
        print(bpath.read_text(encoding="utf-8"))
        return 0
    if a.ecmd == "apply":
        reply = _read_reply_input(a)
        runner = None if a.no_local else _make_local_runner(ws, a.budget, model_id=a.model, base_url=a.base_url, context_tokens=a.context)
        res = apply_escalation_reply(ws, a.id, reply, run_local_fn=runner, overwrite_snapshots=a.overwrite_snapshots)
        return _print_apply_result(res)
    if a.ecmd == "auto":
        esc = write_escalation_bundle(ws, a.id)
        bundle_md = Path(esc["bundle_path"]).read_text(encoding="utf-8")
        key = a.advisor_key or os.environ.get("OPENAI_API_KEY", "")
        reply = query_advisor_api(bundle_md, base_url=a.advisor_url, model=a.advisor_model, api_key=key)
        runner = None if a.no_local else _make_local_runner(ws, a.budget)
        res = apply_escalation_reply(ws, a.id, reply, run_local_fn=runner)
        return _print_apply_result(res)
    if a.ecmd == "wave":
        roots = [r.strip() for r in a.write_roots.split(",") if r.strip()]
        prot = [r.strip() for r in a.protected.split(",") if r.strip()]
        res = write_wave_escalation(ws, accept_cmd=a.accept, diag_cmd=a.diag_cmd, write_roots=roots, protected=prot, out_path=a.out)
        print(res["markdown"] if a.print_md else f"wrote {res['bundle_path']} ({res['bytes']} bytes)")
        return 0
    return 2
