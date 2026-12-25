"""Cross-slice Wave Failure Report generator (`lc escalate wave`, Backlog Item #15).

Emits a compact, paste-ready `wave_escalation.md` that strictly separates **Observed Facts**
(final-gate output, optional `--diag-cmd` runtime probe, compact AST maps, `project.db` run
history & `triage.py` failure classes, write/protected boundaries) from **Inferred Causes**.
"""
from __future__ import annotations

import subprocess
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Iterable

from .escalation import ESCALATIONS_DIR
from .fileview import defs_line
from .store import Store
from .triage import classify_failure

_CODE_EXTS = {".c", ".h", ".cc", ".cpp", ".hpp", ".py", ".ts", ".tsx", ".js", ".rs", ".go"}
_SKIP_DIRS = {".git", ".locarness", "build", "__pycache__", "node_modules", ".venv", "rom"}


def _run_probe(ws: Path, cmd: str, *, timeout: int = 30) -> tuple[int, str]:
    if not cmd.strip():
        return -1, ""
    try:
        proc = subprocess.run(
            cmd, shell=True, cwd=str(ws), capture_output=True, text=True, timeout=timeout,
        )
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return proc.returncode, combined[-3500:]
    except subprocess.TimeoutExpired:
        return 124, f"(command timed out after {timeout}s)"
    except OSError as exc:
        return 127, f"(command error: {exc})"


def _compact_ast_map(ws: Path, *, max_chars: int = 8000) -> str:
    lines: list[str] = []
    used = 0
    for p in sorted(ws.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in _CODE_EXTS:
            continue
        rel_parts = p.relative_to(ws).parts
        if any(part in _SKIP_DIRS for part in rel_parts):
            continue
        rel = p.relative_to(ws).as_posix()
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        n_lines = len(text.splitlines())
        defs = defs_line(rel, text) or "(no top-level symbols)"
        entry = f"- `{rel}` ({n_lines}L): {defs}"
        if used + len(entry) > max_chars:
            lines.append("- `... (AST map truncated at budget)`")
            break
        lines.append(entry)
        used += len(entry) + 1
    return "\n".join(lines) or "- `(no source files found)`"


def _recent_runs_summary(
    ws: Path, *, write_roots: list[str], accept_cmd: str, protected: list[str], limit: int = 6,
) -> tuple[str, str, list[str]]:
    db = ws / ".locarness" / "project.db"
    if not db.is_file():
        return "- `(no .locarness/project.db found)`", "- `(no step trace)`", []
    store = Store(db)
    try:
        rows = store.db.execute(
            "SELECT r.id, r.item_id, r.end_reason, rec.title FROM runs r "
            "LEFT JOIN records rec ON rec.id = r.item_id ORDER BY r.id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        if not rows:
            return "- `(no runs recorded)`", "- `(no step trace)`", []
        run_lines: list[str] = []
        inferences: list[str] = []
        last_blocked_trace = "- `(no blocked run)`"
        for row in rows:
            rid, iid, reason, title = row["id"], row["item_id"], row["end_reason"] or "running", row["title"] or ""
            steps = [dict(s) for s in store.run_steps(rid)]
            tri = classify_failure(
                ws, reason, steps, write_roots=write_roots, accept_cmd=accept_cmd, protected=protected,
            )
            run_lines.append(f"- Run `{rid}` (`{iid}`, {title[:45]}): end=`{reason}`, steps={len(steps)}, triage=`{tri.kind}` (`{tri.action}`)")
            if reason != "accepted" and last_blocked_trace == "- `(no blocked run)`":
                inferences.append(f"Triage classified Run `{rid}` as `{tri.kind}`: {tri.reason}")
                tail = steps[-8:]
                last_blocked_trace = "\n".join(
                    f"- `{s.get('id', '?')}` `{s.get('action', '?')}`: {str(s.get('result') or '').splitlines()[0][:120]}"
                    for s in tail
                ) or "- `(empty trace)`"
        return "\n".join(run_lines), last_blocked_trace, inferences
    finally:
        store.close()


def render_wave_escalation_md(
    ws: Path,
    *,
    accept_cmd: str = "",
    diag_cmd: str = "",
    write_roots: Iterable[str] = (),
    protected: Iterable[str] = (".git", ".locarness", "tests_proof"),
    model_info: dict | None = None,
    max_ast_chars: int = 8000,
) -> str:
    """Render a Fact-vs-Inference Wave Failure Report (`wave_escalation.md`)."""
    roots = list(write_roots) or ["."]
    prot = list(dict.fromkeys(protected))
    gate_rc, gate_out = _run_probe(ws, accept_cmd)
    diag_rc, diag_out = _run_probe(ws, diag_cmd)
    runs_md, trace_md, inferences = _recent_runs_summary(
        ws, write_roots=roots, accept_cmd=accept_cmd, protected=prot,
    )
    ast_md = _compact_ast_map(ws, max_chars=max_ast_chars)
    try:
        loc_ver = version("locarness")
    except PackageNotFoundError:
        loc_ver = "0.2.6"
    meta = dict(model_info or {})
    meta.setdefault("locarness_version", loc_ver)
    meta_md = "\n".join(f"- **{k}:** `{v}`" for k, v in meta.items() if v not in (None, ""))
    gate_block = f"Command: `{accept_cmd}` (exit `{gate_rc}`)\n```\n{gate_out or '(no output)'}\n```" if accept_cmd else "_No `--accept` command supplied._"
    diag_block = f"Command: `{diag_cmd}` (exit `{diag_rc}`)\n```\n{diag_out or '(no output)'}\n```" if diag_cmd else "_No `--diag-cmd` runtime probe supplied._"
    inf_md = "\n".join(f"- {i}" for i in inferences) or "- `(none — reason strictly from Observed Facts above)`"
    return (
        "# Cross-Slice Wave Failure Report (`lc escalate wave`)\n\n"
        "> **Safeguard:** Sections 1–6 contain **Observed Facts** captured directly from the workspace, "
        "`project.db`, and command outputs. Section 7 contains **Inferred Causes** — treat them as hypotheses, not facts.\n\n"
        f"## 1. Exact Harness & Model Configuration (Observed Facts)\n{meta_md}\n\n"
        f"## 2. Final-Gate Output (Observed Facts)\n{gate_block}\n\n"
        f"## 3. Runtime Diagnostic Probe (Observed Facts)\n{diag_block}\n\n"
        f"## 4. Write Permissions & Protected Boundaries (Observed Facts)\n"
        f"- **Writable roots:** {', '.join(f'`{r}`' for r in roots)}\n"
        f"- **Protected (immutable) paths:** {', '.join(f'`{p}`' for p in prot)}\n\n"
        f"## 5. Recent Runs & Last Blocked Step Trace (Observed Facts)\n{runs_md}\n\n"
        f"### Last Blocked Execution Trace\n{trace_md}\n\n"
        f"## 6. Compact AST / Symbol Map (Observed Facts)\n{ast_md}\n\n"
        f"## 7. Inferred Causes & Requested Next-Wave Diagnosis (Hypotheses)\n{inf_md}\n\n"
        "### Requested Output\n"
        "Identify the **single highest-impact root-cause bug** supported by the Observed Facts above and return "
        "a concise surgical fix prompt (target file, exact observed symptom, exact behavioral fix, and verification command) "
        "that a local model can execute in `lc headless` without weakening any protected test.\n"
    )


def write_wave_escalation(
    ws: Path,
    *,
    accept_cmd: str = "",
    diag_cmd: str = "",
    write_roots: Iterable[str] = (),
    protected: Iterable[str] = (".git", ".locarness", "tests_proof"),
    model_info: dict | None = None,
    out_path: Path | None = None,
) -> dict:
    """Write `.locarness/escalations/wave_escalation.md` and return its path metadata."""
    md = render_wave_escalation_md(
        ws, accept_cmd=accept_cmd, diag_cmd=diag_cmd,
        write_roots=write_roots, protected=protected, model_info=model_info,
    )
    target = out_path or (ws / ESCALATIONS_DIR / "wave_escalation.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(md, encoding="utf-8")
    return {"ok": True, "bundle_path": str(target), "bytes": len(md), "markdown": md}
