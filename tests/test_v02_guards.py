"""Tests for v0.2 slice guards: deterministic token-budget gate, adaptive timeouts, git worktree isolation, and lc stats."""
from __future__ import annotations

import subprocess
from pathlib import Path

from locarness.slice_guards import (
    SliceWorktree,
    check_slice_token_budgets,
    collect_stats,
    compute_adaptive_timeout,
    format_stats,
)
from locarness.store import Store


def test_adaptive_timeout_scales_with_floor_and_cap():
    assert compute_adaptive_timeout(0.2) == 15, "SLICE-adaptive-timeout: fast 0.2s suite must clamp to 15s floor"
    assert compute_adaptive_timeout(5.0) == 50
    assert compute_adaptive_timeout(30.0) == 120


def test_deterministic_token_budget_gate_rejects_oversized_slice(tmp_path):
    big = tmp_path / "huge.py"
    big.write_text("x = 1\n" * 12000)  # ~72 KB -> ~18,000 tokens
    small = tmp_path / "tiny.py"
    small.write_text("def ok(): return 1\n")

    problems_big = check_slice_token_budgets(
        tmp_path,
        [{"title": "Big slice", "goal": "refactor", "write_roots": ["huge.py"], "kept_contracts": []}],
        context_tokens=16384,
    )
    assert problems_big and "exceeds safe budget" in problems_big[0], "SLICE-token-budget: oversized slice must be rejected deterministically"

    problems_ok = check_slice_token_budgets(
        tmp_path,
        [{"title": "Small slice", "goal": "add helper", "write_roots": ["tiny.py"], "kept_contracts": []}],
        context_tokens=16384,
    )
    assert problems_ok == []


def test_slice_worktree_isolates_and_merges_accepted_commit(tmp_path):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "t@t.local"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "t"], check=True)
    (tmp_path / "app.py").write_text("x = 1\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", "init"], check=True)
    base_sha = subprocess.check_output(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], text=True).strip()

    wt = SliceWorktree(tmp_path, enabled=True)
    with wt as run_ws:
        assert run_ws != tmp_path and run_ws.is_dir(), "SLICE-worktree-isolation: must create isolated git worktree"
        (run_ws / "app.py").write_text("x = 2\n")
        subprocess.run(["git", "-C", str(run_ws), "add", "app.py"], check=True)
        subprocess.run(["git", "-C", str(run_ws), "commit", "-q", "-m", "slice edit"], check=True)
        end_sha = subprocess.check_output(["git", "-C", str(run_ws), "rev-parse", "HEAD"], text=True).strip()
        # User's live tree is untouched until merge_commits
        assert (tmp_path / "app.py").read_text() == "x = 1\n"
        ok, err = wt.merge_commits(base_sha, end_sha)
        assert ok and err == ""
    assert not wt.path.exists()
    assert (tmp_path / "app.py").read_text() == "x = 2\n"


def test_collect_and_format_lc_stats(tmp_path):
    st = Store(tmp_path / "project.db")
    try:
        st.add_domain("core", "Core", kind="code")
        item_id = st.add_item("Test slice", "do thing", primary="core", accept="pytest", budget=10, author="user")
        st.set_status(item_id, "approved", note="ready")
        rid = st.start_run(item_id)
        st.add_step(mode="code", prompt="p", output="o", run_id=rid, action="replace", valid=True, prompt_tokens=10000, completion_tokens=2000, seconds=4.5)
        st.end_run(rid, "accepted")
        stats = collect_stats(st)
        assert stats["runs"] == 1 and stats["accepted"] == 1 and stats["steps"] == 1
        assert stats["prompt_tokens"] == 10000 and stats["completion_tokens"] == 2000, "CLI-stats: must sum prompt and completion tokens"
        assert stats["est_cloud_usd_saved"] > 0
        txt = format_stats(stats)
        assert "1/1 runs accepted" in txt and "10,000 prompt" in txt
    finally:
        st.close()
