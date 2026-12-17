"""Git and resume in code mode (P2 step 4): commit on accept, branch on failure, outside edits, stale decisions, resume."""
import shutil
import subprocess

import pytest

from bench.kit import TEST_CMD, Project
from locarness import gitops, query
from locarness.fake import ScriptedModel
from locarness.run import Run, RunConfig, RunRefused, resume_run, run_item
from locarness.store import Store

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)  # ACCEPT-0 has its own tests


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def git(ws, *args):
    return subprocess.run(["git", "-C", str(ws), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def env(tmp_path):
    """An approved item and a git repo holding the E01 workspace, with the store inside `.locarness/`."""
    ws = tmp_path / "repo"
    Project().make_workspace(Project().by_id["E01"], ws)
    git(ws, "init", "-q", "-b", "main")
    git(ws, "config", "user.name", "Test")
    git(ws, "config", "user.email", "test@example.invalid")
    git(ws, "add", "-A")
    git(ws, "commit", "-q", "-m", "start")
    (ws / ".locarness").mkdir()
    store = Store(ws / ".locarness" / "project.db")  # must never count as a change or be committed
    store.add_domain("expr", "Expressions", kind="code")
    store.add_domain("io", "Import and export", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=10)
    store.set_status(item, "approved")
    return store, item, ws


def solve_e01(tmp_path):
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    return [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]


@docker
def test_accepted_run_is_one_commit_with_trailers(env, tmp_path):
    store, item, ws = env
    out = run_item(store, ScriptedModel([*solve_e01(tmp_path), step("done", summary="tokenizer")]), item, ws, CFG)
    assert out.end_reason == "accepted" and out.commit_sha == gitops.head(ws)
    msg = git(ws, "log", "-1", "--format=%B")
    assert msg.startswith(f"{item}: Tokenizer") and f"Locarness-Run: {out.run_id}" in msg and f"Locarness-Item: {item}" in msg
    assert gitops.is_clean(ws) and ".locarness/project.db" not in gitops.files_in(ws, out.commit_sha)
    assert store.run(out.run_id)["commit_sha"] == out.commit_sha
    assert (item, f"commit:{out.commit_sha}", "implements") in store.record(item).links
    assert git(ws, "log", "-1", "--format=%an") .strip() == "Test"  # the repo's own user (D-036)


def test_failed_run_goes_to_a_branch_and_the_tree_is_reset(env):
    store, item, ws = env
    start = gitops.head(ws)
    script = [step("write_file", path="sheet/tokens.py", content="broken = True\n"), step("to_plan", reason="stuck")]
    out = run_item(store, ScriptedModel(script), item, ws, CFG)
    assert out.end_reason == "to_plan" and out.branch == f"locarness/{item}-try-1"
    assert gitops.head(ws) == start and gitops.is_clean(ws) and not (ws / "sheet" / "tokens.py").exists()
    assert "broken = True" in git(ws, "show", f"{out.branch}:sheet/tokens.py")
    assert store.run(out.run_id)["branch"] == out.branch
    # the second attempt gets its own branch
    out2 = run_item(store, ScriptedModel(script), item, ws, CFG)
    assert out2.branch == f"locarness/{item}-try-2"


def test_a_failed_run_without_changes_makes_no_branch(env):
    store, item, ws = env
    out = run_item(store, ScriptedModel([step("to_plan", reason="nothing to do")]), item, ws, CFG)
    assert out.branch is None and "locarness/" not in git(ws, "branch")


def test_a_dirty_tree_refuses_to_start(env):
    store, item, ws = env
    (ws / "sheet" / "mine.py").write_text("my own work\n")
    with pytest.raises(RunRefused, match="uncommitted"):
        run_item(store, ScriptedModel([]), item, ws, CFG)
    assert store.runs_of(item) == []


def test_outside_edits_become_evidence_and_a_notice(env):
    store, item, ws = env

    def user_edits_meanwhile(messages):
        (ws / "sheet" / "user_change.py").write_text("x = 1\n")  # simulates the user's editor
        return step("write_file", path="sheet/a.py", content="a = 1\n")

    model = ScriptedModel([user_edits_meanwhile, step("to_plan", reason="x")])
    run_item(store, model, item, ws, CFG)
    assert "sheet/user_change.py" in model.seen[1][1]["content"].split("# Notices from the harness")[1]
    evs = [r for r in store.records(kind="EV") if "external edit" in r.title]
    assert len(evs) == 1 and "sheet/user_change.py" in evs[0].body


@docker
def test_decisions_touching_committed_files_are_flagged(env, tmp_path):
    store, item, ws = env
    d = store.add_record("D", "Token kinds are frozen", domains=["io"])  # not in the item's domain: not fed
    store.link(d, "file:sheet/tokens.py", "touches")
    out = run_item(store, ScriptedModel([*solve_e01(tmp_path), step("done", summary="x")]), item, ws, CFG)
    note = store.needs_review(d)
    assert note and out.commit_sha[:10] in note
    assert [r.id for r, _ in query.domain_page(store, "io").review] == [d]
    assert [r.id for r, _ in query.map_view(store)["review"]] == [d]
    store.clear_review(d, "still valid")
    assert store.needs_review(d) is None and store.flagged() == []


def test_resume_continues_an_unfinished_run(env):
    store, item, ws = env
    first = Run(store, ScriptedModel([step("write_file", path="sheet/a.py", content="a = 1\n"), step("read_file", path="sheet/a.py")]), item, ws, CFG, None)
    first.step(1)
    first.step(2)  # ... and the harness dies here: the run never ends
    [row] = store.unfinished_runs()

    model = ScriptedModel([step("to_plan", reason="resumed and stopped")])
    out = resume_run(store, model, row["id"], ws, CFG)

    assert out.run_id == row["id"] and out.steps == 3 and out.end_reason == "to_plan"
    prompt = model.seen[0][1]["content"]
    assert "[1] note:" in prompt and "[2] note:" in prompt and "resumes after step 2" in prompt
    assert store.unfinished_runs() == []
    with pytest.raises(RunRefused):
        resume_run(store, model, row["id"], ws, CFG)


def test_internal_dir_never_counts_as_a_change(env):
    store, item, ws = env
    store.add_block("expr", "writes to the db inside the repo")
    assert gitops.is_clean(ws)
