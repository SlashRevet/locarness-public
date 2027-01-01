"""The end of a code-mode run (split out of run.py, D-047 a): git outcome, the SUM-1 report, and the
summary block in the chat (FEED-6)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from . import gitops
from .onboard.vocab import refresh_vocabulary
from .run_types import RunOutcome
from .sandbox import clip

BUDGET_SUMMARY = "D-218: the step budget was used up and the final state passed what a `done` runs; taken as done by the harness"
EVIDENCE_CHARS = 4000

if TYPE_CHECKING:
    from .run import Run


def budget_end(run: "Run") -> str:
    """D-218 (R-869): the end of a run that used its last step. Once, code runs what a `done` runs (`Run.check_done`: the acceptance, then every
    hook's `after_accept`, the proofs and the earlier rules with the `prove` hook) on the state that is there. A state that passes ends the run
    as `accepted`, marked (`run.budget_done`, the report's `guards.budget_done`, the summary's "Done by" line); one that does not ends as
    `budget`, as before, and the restart (D-105, D-117) follows. Nothing is shown to the model; the check's result is an EV record and a
    metric on the last step. `RunConfig.final_check` is read here and nowhere else."""
    if not run.cfg.final_check:
        return "budget"
    if run.steps and run.steps[-1].action == "done":
        return "budget"  # BUG-11: do not re-run check_done immediately after a vetoed final-step `done`
    rows = run.store.run_steps(run.run_id)
    step_id = rows[-1]["id"] if rows else None
    ok, text = run.check_done(step_id)
    ev = run.store.add_record("EV", f"final check at the budget's end, {run.item_id}: {'passed' if ok else 'failed'}", clip(text, EVIDENCE_CHARS),
                              domains=[run.primary], author="code", step_id=step_id)
    run.store.link(ev, run.item_id, "evidence_for")
    if step_id:
        run.store.add_metric(step_id, "final_check", 1.0 if ok else 0.0)
    if ok:
        run.budget_done, run.done_summary = True, BUDGET_SUMMARY
    return "accepted" if ok else "budget"


def done_by(run: "Run", reason: str) -> str:
    """Who said done, when the model did not: code at the budget's end (D-218) or on a green repeat (GREEN-1, D-086); "" for the model's own `done`."""
    if reason != "accepted":
        return ""
    return "code at the budget's end (D-218)" if run.budget_done else ("code on a green test repeat (GREEN-1, D-086)" if run.green_done else "")


def finish_run(run: "Run", reason: str) -> RunOutcome:
    if reason != "accepted" and not run.git and (rat := getattr(run, "ratchet", None)) is not None:
        rat.restore_if_regressed()
    changed = _changed_files(run)
    sha, branch, flagged, vocab = _git_outcome(run, reason)
    report = _report(run, reason, changed, sha, branch, flagged) | ({"vocabulary_changed": vocab} if vocab is not None else {})
    block = run.store.add_block(run.primary, _summary_text(run, reason, changed, sha, branch, flagged, report),
                                kind="list", author="tool", exchange_id=run.exchange_id)
    run.store.end_run(run.run_id, reason, commit_sha=sha, branch=branch)
    return RunOutcome(run.run_id, run.item_id, reason, len(run.steps), changed, run.last_test, block.anchor, sha, branch, report)


def _changed_files(run: "Run") -> list[str]:
    if run.git:
        return gitops.changed_files(run.ws)
    now = run.file_hashes()
    changed = sorted(k for k, v in now.items() if run.start_files.get(k) != v)
    return changed + sorted(k for k in run.start_files if k not in now)


def _git_outcome(run: "Run", reason: str) -> tuple[str | None, str | None, list[str], int | None]:
    """Accepted: one commit, the vocabulary refreshed for its files (D-126, None without a vocabulary), and decisions
    touching its files flagged (ANC-10). Otherwise: an attempt branch."""
    sha = branch = vocab = None
    flagged: list[str] = []
    if run.git and reason == "accepted":
        message = (
            f"{run.item_id}: {run.item.title}\n\n"
            f"Locarness run {run.run_id}: accepted after {len(run.steps)} steps.\n"
            + (f"{run.done_summary}\n" if run.done_summary else "")
            + f"\nLocarness-Run: {run.run_id}\nLocarness-Item: {run.item_id}\n"
        )
        sha, files = gitops.commit_all(run.ws, message)
        if files:
            if run.project == run.ws:  # D-221: in a checkout of its own the files reach the project at `take`, which refreshes the vocabulary then
                vocab = refresh_vocabulary(run.ws, files)  # RUN-vocab: MAP-4's refresh, in the commit's step (R-522)
            run.store.link(run.item_id, f"commit:{sha}", "implements")
            for rid in run.store.decisions_touching(files):  # ANC-10
                if rid not in run.fed:  # a decision the run was given is not stale by its own commit
                    run.store.flag_review(rid, f"files it touches changed in {sha[:10]} ({run.item_id})")
                    flagged.append(rid)
        else:
            sha = None
    elif run.git:
        n = len(run.store.runs_of(run.item_id))
        branch = gitops.save_attempt(
            run.ws, f"locarness/{run.item_id}-try-{n}",
            f"{run.item_id} attempt {n}: {reason}\n\nLocarness-Run: {run.run_id}\nLocarness-Item: {run.item_id}\n",
        )
    return sha, branch, flagged, vocab


def _report(run: "Run", reason: str, changed: list[str], sha, branch, flagged: list[str]) -> dict:
    """SUM-1 (D-039): fixed fields, built by code; the model's sentence is quoted, not trusted as fact."""
    return {
        "run": run.run_id, "item": run.item_id, "title": run.item.title, "end_reason": reason, "steps": len(run.steps),
        "changed": changed, "last_test": run.last_test or "not run", "evidence": run.last_ev or None,
        "commit": sha, "branch": branch, "model_said": run.done_summary or None,
        "guards": {"circles": run.circles, "cutoffs": run.cutoffs_total, "outside_edits": len(run.known_external),
                   "stalls": int(run.stalled), "missing_reads": _missing_reads(run), "green_done": int(run.green_done), "budget_done": int(run.budget_done),
                   "auto_tests": run.auto_tests},
        "review_flags": flagged,
        # PRIN-12 rule 3: a check that did not run must say so, or its silence reads as "all clear"
        "checks_off": ([] if run.git else ["git: no commit, no outside-edit detection, no stale-decision check"])
        + ([] if run.cfg.accept_must_fail else ["ACCEPT-0 (acceptance was not proven to fail first)"]),
        "gates": len(run.cfg.gates),
        "sampling": run.cfg.sampling.fields() if run.cfg.sampling else {"temperature": 0.3},  # D-200: what the step call sent
        **({"hooks": hooks} if (hooks := run.hooks.reports()) else {}),
        **({"ratchet": rs} if (rat := getattr(run, "ratchet", None)) is not None and (rs := rat.summary()) else {}),
    }


def _summary_text(run: "Run", reason: str, changed: list[str], sha, branch, flagged: list[str], report: dict) -> str:
    git_line = f"commit {sha[:10]}" if sha else (f"branch {branch} (working tree reset)" if branch else "no commit")
    return "\n".join(
        [f"Run {run.run_id} on {run.item_id} ({run.item.title}): **{reason}** after {len(run.steps)} steps."]
        + [f"- Changed: {', '.join(changed) or 'nothing'}"]
        + [f"- Tests: {report['last_test']}" + (f" ({run.last_ev})" if run.last_ev else "")]
        + [f"- Git: {git_line}"]
        + ([f"- Done by: {who}"] if (who := done_by(run, reason)) else [])
        + ([f"- Model said: {run.done_summary}"] if run.done_summary else [])
        + [f"- Guards: {run.circles} circle notices, {run.cutoffs_total} cutoffs, {len(run.known_external)} outside edits"
           + (f", {k} missing reads" if (k := report["guards"]["missing_reads"]) else "") + (", stall" if run.stalled else "")]
        + ([f"- Flagged for review: {', '.join(flagged)}"] if flagged else [])
        + ([f"- Checks off: {'; '.join(report['checks_off'])}"] if report["checks_off"] else [])
    )


def _missing_reads(run: "Run") -> int:
    """read_file steps that found no text file (counted from the steps, so a resumed run counts them too)."""
    return sum(1 for s in run.steps if s.action == "read_file" and s.result.startswith("no such text file: "))
