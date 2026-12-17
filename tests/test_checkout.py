"""D-221: a run in a checkout of its own, taking its result, and the sandbox's mounts and variables. The sandbox is a stand-in that runs the command on this machine (`localsandbox`), so
nothing here needs a container. Every test is named by an entry of `tests/break_checks.toml` and its assertion message carries the entry's id."""
import hashlib
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import localsandbox
from locarness import gitops
from locarness.cli import main as lc
from locarness.config import init_workspace, load_config
from locarness.fake import ScriptedModel
from locarness.run_folder import run_folder
from locarness.sandbox import Mount, SandboxRefused, cache_root, docker_args, parse_mounts, run_in_sandbox
from locarness.service import Harness
from locarness.store import StoreError

ACCEPT = "python3 -m unittest discover -s tests -t ."
REQUEST = "In `calc.py`, add `scale(values, k)`: a new list with every value multiplied by `k`."
SOLVED = "def add(a, b):\n    return a + b\n\n\ndef scale(values, k):\n    return [v * k for v in values]\n"
TEST = "import unittest\nfrom calc import scale\n\n\nclass T(unittest.TestCase):\n    def test_scale(self):\n        self.assertEqual(scale([1, 2], 3), [3, 6])\n"


def git(ws, *args):
    return subprocess.run(["git", "-C", str(ws), *args], capture_output=True, text=True, check=True).stdout


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def winner():
    return [step("write_file", path="calc.py", content=SOLVED), step("run_tests"), step("done", summary="scale added")]


def loser():
    return [step("write_file", path="calc.py", content="def add(a, b):\n    return a + b\n\n\ndef scale(values, k):\n    return values\n"), step("to_plan", reason="I could not make it work")]


def snapshot(ws: Path) -> dict:
    """Every byte of the working tree (but `.git` and `.locarness`), the status, and the head (a branch is a ref of the repository, not of the working tree)."""
    files = {str(p.relative_to(ws)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ws.rglob("*")) if p.is_file() and ".git" not in p.relative_to(ws).parts
             and ".locarness" not in p.relative_to(ws).parts}
    return {"files": files, "status": git(ws, "status", "--porcelain", "--untracked-files=all"), "head": git(ws, "rev-parse", "HEAD").strip()}


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCARNESS_CHECKOUTS", str(tmp_path / "checkouts"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return tmp_path


def make_project(tmp_path, checkout="worktree", autocrlf=None):
    """A git project with a failing test, in a working tree that is not clean: an uncommitted edit, an untracked file and a file with Windows line endings the repository holds with Unix ones."""
    ws = tmp_path / "proj"
    (ws / "tests").mkdir(parents=True)
    git(tmp_path, "init", "-q", "-b", "main", str(ws))
    git(ws, "config", "user.name", "T")
    git(ws, "config", "user.email", "t@example.invalid")
    if autocrlf:
        git(ws, "config", "core.autocrlf", autocrlf)
    (ws / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (ws / "tests" / "__init__.py").write_text("")
    (ws / "tests" / "test_scale.py").write_text(TEST)
    (ws / "README.md").write_text("readme\nline two\n")
    (ws / "data.txt").write_text("one\ntwo\nthree\n")
    (ws / ".gitignore").write_text(".locarness/\n__pycache__/\n")
    git(ws, "add", "-A")
    git(ws, "commit", "-q", "-m", "start")
    (ws / "README.md").write_text("readme\nline two\nthe owner is editing this\n")
    (ws / "data.txt").write_bytes(b"one\r\ntwo\r\nthree\r\n")  # i/lf w/crlf
    (ws / "notes.txt").write_text("untracked\n")
    init_workspace(ws)
    (ws / ".locarness" / "config.toml").write_text(f'[run]\ncheckout = "{checkout}"\nwrite_roots = ["."]\nprotected = ["tests", ".git", ".locarness"]\nrestarts = 0\n')
    return ws


def make_harness(ws, script):
    h = Harness(ws, model_factory=lambda: ScriptedModel(script))
    h.add_domain("calc", "Calc")
    item = h.add_item("Scale a list", REQUEST, "calc", ACCEPT)
    h.approve_item(item, via="test")
    return h, item


def test_a_run_in_a_checkout_is_accepted_there_while_the_owners_tree_stays_byte_for_byte_as_it_was(env, monkeypatch):
    sb = localsandbox.install(monkeypatch)
    ws = make_project(env)
    h, item = make_harness(ws, winner())
    before = snapshot(ws)
    try:
        out = h.run_foreground(item)
    except Exception as e:
        pytest.fail(f"CHECKOUT-tree: a run on a project whose tree is not clean must go in its checkout, not refuse: {e!r}")
    assert out.end_reason == "accepted" and out.commit_sha, f"CHECKOUT-tree: accepted in the checkout: {out.end_reason}"
    assert snapshot(ws) == before, "CHECKOUT-tree: every byte and the status of the owner's working tree, and its head are as they were"
    assert {c["workdir"] for c in sb.calls} == {str(env / "checkouts" / next(iter((env / "checkouts").iterdir())).name / item)}, f"CHECKOUT-tree: every sandbox call ran in the checkout: {sb.calls[:1]}"
    assert git(ws, "branch", "--contains", out.commit_sha, "--format=%(refname:short)").split() == ["locarness/P-001"] and "P-001" in git(ws, "log", "-1", "--format=%s", out.commit_sha), "CHECKOUT-tree: the commit is on the item's branch"


def test_the_checkout_has_unix_line_endings_whatever_the_repositorys_autocrlf_says(env, monkeypatch):
    localsandbox.install(monkeypatch)
    ws = make_project(env, autocrlf="true")
    h, item = make_harness(ws, winner())
    h.run_foreground(item)
    co = Path(h.checkouts()[0]["path"])
    crlf = [p.name for p in co.rglob("*") if p.is_file() and ".git" not in p.relative_to(co).parts and b"\r" in p.read_bytes()]
    assert crlf == [], f"CHECKOUT-lf: no file of the checkout has a carriage return, with core.autocrlf=true in the repository: {crlf}"
    assert git(co, "status", "--porcelain") == "", "CHECKOUT-lf: and its tree is clean after the commit"


def test_run_status_and_get_diff_name_the_branch_and_the_checkout_and_the_default_mode_adds_nothing(env, monkeypatch):
    localsandbox.install(monkeypatch)
    ws = make_project(env)
    h, item = make_harness(ws, winner())
    h.run_foreground(item)
    st = h.run_status(1)
    assert st["result_branch"] == "locarness/P-001" and st["checkout"] and Path(st["checkout"]).is_dir(), f"CHECKOUT-status: run_status names the branch and the checkout: {st}"
    diff = h.get_diff(1)
    assert diff.startswith("branch locarness/P-001, checkout ") and "scale" in diff, f"CHECKOUT-status: get_diff says so first: {diff[:120]}"


def clean_project(env, **kw):
    ws = make_project(env, **kw)
    git(ws, "checkout", "-q", "--", ".")
    os.remove(ws / "notes.txt")
    (ws / "data.txt").write_text("one\ntwo\nthree\n")
    return ws


def test_in_the_default_mode_the_run_folder_is_the_projects_own_working_tree_and_nothing_is_added(env, monkeypatch):
    unit = run_folder("workspace")
    assert not unit.separate and unit.folder(env, "P-1") == env, "CHECKOUT-default: the default folder is the project's own working tree"
    localsandbox.install(monkeypatch)
    plain = clean_project(env / "plain", checkout="workspace")
    h2, item2 = make_harness(plain, winner())
    h2.run_foreground(item2)
    assert "result_branch" not in h2.run_status(1) and not h2.get_diff(1).startswith("branch ") and git(plain, "log", "-1", "--format=%s").startswith("P-001"), "CHECKOUT-default: the commit is on the project's branch, nothing is added to the status"


def test_a_lost_attempt_leaves_its_try_branch_in_the_checkout_and_the_project_untouched(env, monkeypatch):
    localsandbox.install(monkeypatch)
    ws = make_project(env)
    h, item = make_harness(ws, loser())
    before = snapshot(ws)
    try:
        out = h.run_foreground(item)
    except Exception as e:
        pytest.fail(f"CHECKOUT-lost: a lost attempt in a checkout must not touch the owner's tree: {e!r}")
    assert out.end_reason != "accepted" and out.branch == "locarness/P-001-try-1", f"CHECKOUT-lost: the try branch: {out.end_reason} {out.branch}"
    assert snapshot(ws) == before and "locarness/P-001-try-1" in git(ws, "branch", "--list"), "CHECKOUT-lost: the try branch is in the repository, the owner's tree and head are as they were"
    co = Path(h.checkouts()[0]["path"])
    assert git(co, "status", "--porcelain") == "" and (co / "calc.py").read_text() == "def add(a, b):\n    return a + b\n", "CHECKOUT-lost: the checkout is back at its start state"


def test_an_item_whose_goals_file_is_not_in_the_commit_the_checkout_is_cut_from_is_refused_before_a_checkout_is_made(env, monkeypatch):
    sb = localsandbox.install(monkeypatch)
    ws = make_project(env)
    h, item = make_harness(ws, winner())
    h.store.db.execute("UPDATE plan_items SET goals = 'tests/goals_uncommitted.rs' WHERE record_id = ?", (item,))
    h.store.db.commit()
    refused = ""
    try:
        h.run_foreground(item)
    except Exception as e:
        refused = f"{type(e).__name__}: {e}"
    assert "RunRefused" in refused and "goals file tests/goals_uncommitted.rs is not in the checkout" in refused, f"CHECKOUT-goals: {refused!r}"
    assert not sb.calls, "CHECKOUT-goals: nothing ran"


def run_and_snapshot(env, monkeypatch, script=None):
    localsandbox.install(monkeypatch)
    ws = make_project(env)
    h, item = make_harness(ws, script or winner())
    h.run_foreground(item)
    return ws, h, item


def test_a_goal_record_is_checked_and_installed_in_a_checkout_and_the_projects_branch_gets_no_commit(env, monkeypatch):
    from test_goalq_product import ACCEPT as ACC
    from test_goalq_product import GOALS, RECORD, REQUEST as REQ

    localsandbox.install(monkeypatch)
    monkeypatch.setattr("locarness.goalq.workcheck.run_in_sandbox", localsandbox.LocalSandbox())
    ws = make_project(env)
    h = Harness(ws, model_factory=lambda: ScriptedModel([]))
    h.add_domain("calc", "Calc")
    before = snapshot(ws)
    good = h.check_goals(RECORD, REQ, ACC, GOALS)
    assert good["good"] and snapshot(ws) == before and git(ws, "worktree", "list").count("\n") == 1, f"CHECKOUT-record: a check leaves no checkout and touches nothing: {good}"
    out = h.add_item("Scale", REQ, "calc", ACC, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    assert out["added"] and out["branch"] == "locarness/P-001" and Path(out["checkout"]).is_dir(), f"CHECKOUT-record: the item's checkout: {out}"
    assert snapshot(ws) == before and "tests_proof" not in git(ws, "ls-tree", "-r", "--name-only", "HEAD"), "CHECKOUT-record: the project's head, branch and tree are as they were"
    assert "tests_proof/test_scale.py" in git(ws, "ls-tree", "-r", "--name-only", "locarness/P-001").split() and h.store.item("P-001")["goals"] == GOALS, "CHECKOUT-record: the goals file is committed on the item's branch"
    assert [c["item"] for c in h.checkouts()] == ["P-001"], "CHECKOUT-record: one checkout, the item's"


def test_take_refuses_when_the_working_tree_has_changed_a_file_the_result_touches_and_changes_nothing(env, monkeypatch):
    ws, h, item = run_and_snapshot(env, monkeypatch)
    (ws / "calc.py").write_text("# the owner's own change\n" + (ws / "calc.py").read_text())
    before = snapshot(ws)
    refused = ""
    try:
        h.take_item(item)
    except StoreError as e:
        refused = str(e)
    assert "changes in files the result touches: calc.py" in refused, f"TAKE-changed: refused, naming the file: {refused!r}"
    assert snapshot(ws) == before and Path(h.checkouts()[0]["path"]).is_dir(), "TAKE-changed: nothing changed, the checkout and its branch are still there"
    assert "data.txt" not in refused, "TAKE-changed: a file that differs only by line endings is not a changed file"


def test_take_merges_once_the_change_is_committed_the_accepted_commit_stays_in_the_history_and_the_review_reads_zero(env, monkeypatch):
    ws, h, item = run_and_snapshot(env, monkeypatch)
    accepted = h.store.runs_of(item)[0]["commit_sha"]
    refused = ""
    try:
        h.close_review(item)
    except StoreError as e:
        refused = str(e)
    assert "not in the workspace's history yet" in refused, f"TAKE-refuse-review: a result still in its checkout is not reviewed: {refused!r}"
    entry = h.delegated_items()[0]
    assert entry.get("result", {}).get("taken") is False and entry["result"]["state"] == "result not taken" and "result not taken" in entry["review"]["note"], f"TAKE-report: not taken until it is: {entry}"
    (ws / "calc.py").write_text("# the owner's own change\n" + (ws / "calc.py").read_text())
    git(ws, "add", "calc.py")
    git(ws, "commit", "-q", "-m", "the owner's change")
    done = h.take_item(item)
    assert done["merge"] == "merge commit" and subprocess.run(["git", "-C", str(ws), "merge-base", "--is-ancestor", accepted, "HEAD"]).returncode == 0, f"TAKE-history: the accepted commit is in the history: {done}"
    assert not Path(h.checkouts() and h.checkouts()[0]["path"] or "/nonexistent").exists() and h.checkouts() == [] and "locarness/P-001" not in git(ws, "branch", "--list"), "TAKE-checkout: the checkout and the merged branch are gone"
    review = h.close_review(item)
    assert review["measure"]["changed"] == 0 and review["used_as_is"], f"TAKE-review: D-220 reads the accepted commit's lines at the merge: {review['measure']}"
    assert "result" not in h.delegated_items()[0], "TAKE-report: and the report says nothing more once it is taken"


def test_take_fast_forwards_when_the_project_has_not_moved(env, monkeypatch):
    ws, h, item = run_and_snapshot(env, monkeypatch)
    done = h.take_item(item)
    assert done["merge"] == "fast-forward" and done["head"] == h.store.runs_of(item)[0]["commit_sha"], f"TAKE-ff: a fast-forward where it is possible: {done}"
    assert (ws / "calc.py").read_text() == SOLVED and (ws / "README.md").read_text().endswith("the owner is editing this\n"), "TAKE-ff: the result is in the tree and the owner's other edit is untouched"


def test_take_refuses_a_merge_that_would_not_be_clean_and_changes_nothing(env, monkeypatch):
    ws, h, item = run_and_snapshot(env, monkeypatch)
    (ws / "calc.py").write_text("def add(a, b):\n    return a + b\n\n\ndef scale(values, k):\n    return [k * v for v in values]  # another way\n")
    git(ws, "add", "calc.py")
    git(ws, "commit", "-q", "-m", "a different scale")
    before = snapshot(ws)
    refused = ""
    try:
        h.take_item(item)
    except StoreError as e:
        refused = str(e)
    assert "would not be clean" in refused and "calc.py" in refused, f"TAKE-conflict: refused with the file: {refused!r}"
    assert snapshot(ws) == before and "MERGE_HEAD" not in os.listdir(ws / ".git"), "TAKE-conflict: nothing changed, no merge left half done"


def test_a_file_with_windows_line_endings_that_the_result_touches_is_merged_and_written_back_with_windows_line_endings(env, monkeypatch):
    script = [step("write_file", path="calc.py", content=SOLVED), step("write_file", path="data.txt", content="one\ntwo\nthree\nfour\n"), step("run_tests"), step("done", summary="ok")]
    ws, h, item = run_and_snapshot(env, monkeypatch, script)
    readme = (ws / "README.md").read_bytes()
    done = h.take_item(item)
    assert (ws / "data.txt").read_bytes() == b"one\r\ntwo\r\nthree\r\nfour\r\n" and done["line_endings_restored"] == ["data.txt"], f"TAKE-eol: the merged file has the owner's line endings: {(ws / 'data.txt').read_bytes()!r}"
    assert (ws / "README.md").read_bytes() == readme and (ws / "notes.txt").read_text() == "untracked\n", "TAKE-eol: the owner's other files are byte for byte as they were"


def test_a_dropped_items_checkout_is_removed_and_a_branch_with_a_result_is_never_deleted(env, monkeypatch, capsys):
    ws, h, item = run_and_snapshot(env, monkeypatch)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(ws))
    assert lc(["status", item, "dropped"]) == 0
    assert "its checkout was removed (the branch locarness/P-001 stays)" in capsys.readouterr().out and h.checkouts() == [], "TAKE-keep-branch: the checkout is removed on a drop"
    assert "locarness/P-001" in git(ws, "branch", "--list"), "TAKE-keep-branch: the branch that holds the result is kept"


def test_lc_take_and_lc_checkouts_print_what_they_did(env, monkeypatch, capsys):
    ws, h, item = run_and_snapshot(env, monkeypatch)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(ws))
    assert lc(["checkouts"]) == 0 and "locarness/P-001" in capsys.readouterr().out, "TAKE-cli: lc checkouts lists the checkout"
    assert lc(["take", item]) == 0
    out = capsys.readouterr().out
    assert "P-001: taken by fast-forward" in out and "the checkout is removed" in out, f"TAKE-cli: {out!r}"
    assert lc(["checkouts"]) == 0 and "no checkouts" in capsys.readouterr().out, "TAKE-cli: and then there is none"


def test_the_mounts_are_checked_at_config_load_read_only_anywhere_one_writable_only_under_the_cache(env, monkeypatch):
    cache = cache_root()
    ok, e = parse_mounts([{"host": "/a", "path": "/vendor"}, {"host": str(cache / "t"), "path": "/target", "mode": "rw"}], {"CARGO_HOME": "/cargo"})
    assert [m.mode for m in ok] == ["ro", "rw"] and e == {"CARGO_HOME": "/cargo"}, f"SANDBOX-mounts: read-only by default, one writable: {ok}"
    for name, (table, env_) in {
        "two writable": ([{"host": str(cache / "a"), "path": "/a", "mode": "rw"}, {"host": str(cache / "b"), "path": "/b", "mode": "rw"}], {}),
        "a writable outside the cache": ([{"host": "/tmp/x", "path": "/x", "mode": "rw"}], {}),
        "a mode that is neither": ([{"host": "/a", "path": "/a", "mode": "wx"}], {}),
        "the workspace's path": ([{"host": "/a", "path": "/workspace"}], {}),
        "a relative container path": ([{"host": "/a", "path": "vendor"}], {}),
        "a path used twice": ([{"host": "/a", "path": "/v"}, {"host": "/b", "path": "/v"}], {}),
        "a bad variable name": ([], {"1BAD": "x"}),
        "an unknown key": ([{"host": "/a", "path": "/a", "extra": 1}], {}),
    }.items():
        try:
            parse_mounts(table, env_)
        except ValueError:
            continue
        pytest.fail(f"{'SANDBOX-cache' if 'cache' in name else 'SANDBOX-mounts'}: {name} must be refused at load")
    try:
        parse_mounts([{"host": "/a/../etc", "path": "/x", "mode": "rw"}], {})
    except ValueError:
        pass
    else:
        pytest.fail("SANDBOX-cache: a writable mount is under ~/.cache/locarness/ after the path is resolved")


def test_the_docker_arguments_carry_the_mounts_read_only_and_the_variables_by_name_never_by_value(env, monkeypatch):
    tmp_path = env
    vendor = tmp_path / "vendor"
    cache = cache_root() / "pytest-target"
    vendor.mkdir()
    cache.mkdir(parents=True, exist_ok=True)
    try:
        args = docker_args("cargo test", tmp_path, "n", timeout=5, image="img", read_only=False, memory="2g", cpus=2, mounts=(Mount(str(vendor), "/vendor"), Mount(str(cache), "/target", "rw")), env_names=("CARGO_HOME",))
        assert f"{vendor}:/vendor:ro" in args and f"{cache}:/target:rw" in args and args.count("-e") == 3 and "CARGO_HOME" in args, f"SANDBOX-args: {args}"
        assert args.index("-v") < args.index(f"{vendor}:/vendor:ro") < args.index("--entrypoint"), "SANDBOX-args: the mounts sit between the workspace and the image"
        seen = {}
        monkeypatch.setattr("locarness.sandbox.subprocess.run", lambda a, **kw: seen.update(args=a, env=kw.get("env")) or SimpleNamespace(returncode=0, stdout="", stderr=""))
        run_in_sandbox("true", tmp_path, mounts=(Mount(str(vendor), "/vendor"),), env={"CARGO_HOME": "S3CRET-VALUE"})
        assert "S3CRET-VALUE" not in " ".join(seen["args"]) and "CARGO_HOME" in seen["args"] and seen["env"]["CARGO_HOME"] == "S3CRET-VALUE", "SANDBOX-env-value: the value is in the child's environment, never on a command line"
        plain = docker_args("true", tmp_path, "n", timeout=5, image="img", read_only=False, memory="2g", cpus=2)
        assert plain.count("-v") == 1 and plain.count("-e") == 2, "SANDBOX-args: without mounts or variables the arguments are as they were"
    finally:
        cache.rmdir()
        cache_root().rmdir()


def test_a_mount_whose_host_folder_is_missing_refuses_naming_it_before_anything_runs(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr("locarness.sandbox.subprocess.run", lambda *a, **k: called.append(a) or SimpleNamespace(returncode=0, stdout="", stderr=""))
    try:
        run_in_sandbox("true", tmp_path, mounts=(Mount(str(tmp_path / "no-such-folder"), "/vendor"),), env={"X": "secret-value"})
    except SandboxRefused as e:
        assert str(tmp_path / "no-such-folder") in str(e) and "secret-value" not in str(e), f"SANDBOX-missing: names the folder, no value: {e}"
    else:
        pytest.fail("SANDBOX-missing: a missing host folder must refuse")
    assert not called, "SANDBOX-missing: nothing ran"


def test_every_sandbox_call_of_the_project_carries_the_mounts_and_the_variables(env, monkeypatch):
    sb = localsandbox.install(monkeypatch)
    ws = clean_project(env, checkout="workspace")
    vendor = env / "vendor"
    vendor.mkdir()
    (ws / ".locarness" / "config.toml").write_text(f'[run]\nrestarts = 0\n\n[sandbox]\nmounts = [{{ host = "{vendor}", path = "/vendor", mode = "ro" }}]\nenv = {{ CARGO_HOME = "/cargo" }}\n')
    h, item = make_harness(ws, winner())
    h.run_foreground(item)
    assert sb.calls and all(c["mounts"] == (Mount(str(vendor), "/vendor", "ro"),) and c["env"] == {"CARGO_HOME": "/cargo"} for c in sb.calls), f"SANDBOX-carried: every call of the run carries them: {sb.calls[:2]}"
    gone = vendor.rename(env / "vendor-away")
    refused = ""
    try:
        h.add_item("Again", REQUEST, "calc", ACCEPT)
        h.approve_item("P-002", via="t")
        h.run_foreground("P-002")
    except Exception as e:
        refused = str(e)
    assert str(vendor) in refused and "does not exist" in refused, f"SANDBOX-missing: a run refuses before anything when a mount's folder is gone: {refused!r}"
    assert gone.exists()


def test_the_config_reads_the_checkout_and_the_sandbox_tables_and_an_unknown_checkout_fails_at_load(env):
    ws = make_project(env)
    cfg = load_config(ws)
    assert cfg.checkout == "worktree" and cfg.sandbox_mounts == () and cfg.run_config().sandbox["mounts"] == (), f"CHECKOUT-config: {cfg.checkout}"
    assert load_config(env / "nowhere").checkout == "workspace", "CHECKOUT-config: the default is the project's own working tree"
    (ws / ".locarness" / "config.toml").write_text('[run]\ncheckout = "elsewhere"\n')
    try:
        load_config(ws)
    except ValueError as e:
        assert "unknown [run] checkout" in str(e)
    else:
        pytest.fail("CHECKOUT-config: an unknown checkout name must fail at load")


def two_file_script():
    return [step("write_file", path="calc.py", content=SOLVED), step("write_file", path="data.txt", content="one\ntwo\nthree\nfour\n"), step("run_tests"), step("done", summary="ok")]


def test_a_file_with_mixed_line_endings_that_the_result_touches_is_not_guessed_at_the_take_is_refused_naming_it_and_changes_nothing(env, monkeypatch):
    ws, h, item = run_and_snapshot(env, monkeypatch, two_file_script())
    (ws / "data.txt").write_bytes(b"one\r\ntwo\nthree\r\n")  # differs from the head by line endings alone, and neither all Windows nor all Unix
    before = snapshot(ws)
    refused = ""
    try:
        h.take_item(item)
    except StoreError as e:
        refused = str(e)
    assert "data.txt differs from the head by line endings only and has mixed ones" in refused and "core.autocrlf" in refused and "commit it" in refused, f"TAKE-mixed: refused, naming the file and the way past: {refused!r}"
    assert snapshot(ws) == before and (ws / "data.txt").read_bytes() == b"one\r\ntwo\nthree\r\n" and Path(h.checkouts()[0]["path"]).is_dir(), "TAKE-mixed: nothing was changed, byte for byte, and the checkout is still there"


def test_with_core_autocrlf_set_git_handles_the_line_endings_itself_and_the_path_of_the_take_is_not_taken(env, monkeypatch):
    localsandbox.install(monkeypatch)
    ws = make_project(env, autocrlf="true")
    (ws / "data.txt").unlink()
    git(ws, "checkout", "--", "data.txt")  # git itself writes the Windows working file the setting expects, as in a tree that was checked out on Windows
    assert (ws / "data.txt").read_bytes() == b"one\r\ntwo\r\nthree\r\n" and "data.txt" not in git(ws, "status", "--porcelain"), "the fixture: with the setting on, a Windows working file is no change to git"
    h, item = make_harness(ws, two_file_script())
    h.run_foreground(item)
    done = h.take_item(item)
    assert (ws / "data.txt").read_bytes() == b"one\r\ntwo\r\nthree\r\nfour\r\n", f"TAKE-autocrlf: the merged file is Windows after the take, written by git: {(ws / 'data.txt').read_bytes()!r}"
    assert done["line_endings_restored"] == [], f"TAKE-autocrlf: nothing was written back by the take itself: {done['line_endings_restored']}"
