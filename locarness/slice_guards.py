"""v0.2 Slice guards: deterministic token-budget gate, adaptive test timeouts, and git worktree isolation."""
from __future__ import annotations

import math
import shutil
import subprocess
import uuid
from pathlib import Path

from . import gitops
from .workspace import files_under

_PROMPT_OVERHEAD_TOKENS = 1200
_BUDGET_FRACTION = 0.65
_MIN_ADAPTIVE_TIMEOUT = 15
_MAX_ADAPTIVE_TIMEOUT = 120


def compute_adaptive_timeout(baseline_seconds: float) -> int:
    """Scale test timeout from observed pre-check runtime: 15s floor (kills infinite loops 8x faster), 120s cap."""
    if baseline_seconds <= 0:
        return _MIN_ADAPTIVE_TIMEOUT
    scaled = int(math.ceil(baseline_seconds * 10.0))
    return max(_MIN_ADAPTIVE_TIMEOUT, min(_MAX_ADAPTIVE_TIMEOUT, scaled))


def estimate_slice_tokens(ws: Path, slice_def: dict) -> int:
    """Deterministically estimate prompt tokens for a slice (write_roots files + kept_contracts + goal + overhead)."""
    chars = len(str(slice_def.get("goal") or ""))
    chars += sum(len(str(k)) for k in (slice_def.get("kept_contracts") or []))
    seen: set[Path] = set()
    for root in slice_def.get("write_roots") or []:
        p = ws / root
        if p.is_file() and p not in seen:
            seen.add(p)
            chars += p.stat().st_size
        elif p.is_dir():
            for rel in files_under(ws, [str(root)]):
                fp = ws / rel
                if fp.is_file() and fp not in seen:
                    seen.add(fp)
                    chars += fp.stat().st_size
    return _PROMPT_OVERHEAD_TOKENS + (chars // 4)


def check_slice_token_budgets(ws: Path, slices: list[dict], context_tokens: int) -> list[str]:
    """Return deterministic budget errors for any slice exceeding 65% of the active coder's context window."""
    limit = max(2048, int(context_tokens * _BUDGET_FRACTION))
    problems: list[str] = []
    for idx, s in enumerate(slices, 1):
        est = estimate_slice_tokens(ws, s)
        if est > limit:
            problems.append(
                f"slice {idx} ({s.get('title', 'untitled')}): estimated ~{est} tokens exceeds safe budget "
                f"{limit} ({int(_BUDGET_FRACTION * 100)}% of {context_tokens}-token coder); split write_roots into smaller slices"
            )
    return problems


def _notify_done(results: list[dict], all_accepted: bool, chosen: str, reloaded_planner: bool) -> None:
    """Best-effort desktop notification once execution finishes."""
    if not (exe := shutil.which("notify-send")):
        return
    accepted = sum(1 for r in results if r.get("end_reason") == "accepted")
    tail = " — planner reloaded" if reloaded_planner else ""
    msg = f"{accepted}/{len(results)} slices {'accepted' if all_accepted else 'stopped'} ({chosen}){tail}"
    subprocess.run([exe, "Locarness", msg], check=False, timeout=5, capture_output=True)


class SliceWorktree:
    """Disposable git worktree for running MCP slices without touching the user's live working tree."""

    def __init__(self, ws: Path, *, enabled: bool = True) -> None:
        self.ws = ws
        self.enabled = enabled and gitops.is_repo(ws) and bool(gitops.head(ws))
        self.path: Path = ws
        self._created = False

    def __enter__(self) -> Path:
        if not self.enabled:
            return self.ws
        wt_dir = self.ws / ".locarness" / "worktrees" / f"wt-{uuid.uuid4().hex[:8]}"
        wt_dir.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            ["git", "-C", str(self.ws), "worktree", "add", "--detach", str(wt_dir), "HEAD"],
            capture_output=True, text=True, timeout=30,
        )
        if proc.returncode != 0:
            return self.ws
        self.path = wt_dir
        self._created = True
        return self.path

    def merge_commits(self, base_sha: str, end_sha: str) -> tuple[bool, str]:
        """Cherry-pick accepted commits from the disposable worktree onto the user's branch."""
        if not self._created or not base_sha or not end_sha or base_sha == end_sha:
            return True, ""
        proc = subprocess.run(
            ["git", "-C", str(self.ws), "cherry-pick", f"{base_sha}..{end_sha}"],
            capture_output=True, text=True, timeout=30,
        )
        if proc.returncode != 0:
            subprocess.run(["git", "-C", str(self.ws), "cherry-pick", "--abort"], capture_output=True, timeout=15)
            return False, (proc.stderr or proc.stdout).strip()[:300]
        return True, ""

    def __exit__(self, *_exc) -> None:
        if not self._created:
            return
        subprocess.run(
            ["git", "-C", str(self.ws), "worktree", "remove", "--force", str(self.path)],
            capture_output=True, text=True, timeout=30,
        )
        if self.path.exists():
            shutil.rmtree(self.path, ignore_errors=True)


def collect_stats(store, *, input_per_m: float = 3.0, output_per_m: float = 15.0) -> dict[str, object]:
    """Aggregate local runs, steps, tokens, elapsed time, and estimated cloud spend saved from `.locarness/project.db`."""
    run_rows = store.db.execute("SELECT end_reason FROM runs").fetchall()
    total_runs = len(run_rows)
    accepted = sum(1 for r in run_rows if r[0] == "accepted")
    row = store.db.execute(
        "SELECT COUNT(*), COALESCE(SUM(prompt_tokens), 0), COALESCE(SUM(completion_tokens), 0), COALESCE(SUM(seconds), 0.0) FROM steps"
    ).fetchone()
    steps, prompt_tok, comp_tok, secs = int(row[0]), int(row[1]), int(row[2]), float(row[3])
    decisions = store.db.execute("SELECT COUNT(*) FROM records WHERE kind = 'D' AND status = 'active'").fetchone()[0]
    est_cloud_usd = (prompt_tok / 1_000_000.0) * input_per_m + (comp_tok / 1_000_000.0) * output_per_m
    return {
        "runs": total_runs,
        "accepted": accepted,
        "non_accepted": total_runs - accepted,
        "steps": steps,
        "prompt_tokens": prompt_tok,
        "completion_tokens": comp_tok,
        "total_seconds": round(secs, 1),
        "active_decisions": int(decisions),
        "est_cloud_usd_saved": round(est_cloud_usd, 4),
    }


def format_stats(stats: dict[str, object]) -> str:
    """Format `collect_stats` output for `lc stats`."""
    return (
        f"Locarness stats: {stats['accepted']}/{stats['runs']} runs accepted "
        f"| {stats['steps']} steps | {stats['active_decisions']} active decisions\n"
        f"Local tokens: {stats['prompt_tokens']:,} prompt / {stats['completion_tokens']:,} completion "
        f"| {stats['total_seconds']}s | est. cloud spend saved: ${stats['est_cloud_usd_saved']:.2f}"
    )
