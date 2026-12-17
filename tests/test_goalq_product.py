"""D-219, a goal record on the product path: `Harness.check_goals`, `Harness.add_item(goal_record=...)`, `lc goals check`, `lc item add --record` and the MCP tools, on a small Python project with the
sandbox stubbed (the sandbox itself is proven by hand and in one test marked docker). Every test is named by an entry of `tests/break_checks.toml` and its assertion message carries the entry's id."""
import asyncio
import shutil
import subprocess
import threading
from types import SimpleNamespace

import pytest

from locarness import gitops
from locarness.cli import main as lc
from locarness.config import init_workspace
from locarness.goalq import workcheck
from locarness.goalq.goalspath import goals_path_problems
from locarness.lang import PYTHON
from locarness.mcp_server import build_server
from locarness.run import RunRefused
from locarness.service import Harness

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
REQUEST = "In `calc.py`, add `scale(values: list[int], k: int) -> list[int]`: a new list with every value multiplied by `k`, in order. `add` keeps its behaviour."
ACCEPT = "python3 -m unittest discover -s tests_proof -t . && python3 -m unittest discover -s tests -t ."
GOALS = "tests_proof/test_scale.py"
RECORD = '''item = "scale"
uses = ["from calc import scale"]

[[goal]]
id = "g1"
name = "multiplies_every_value"
kind = "answer"
subject = "calc.scale"
given = "a list of three numbers and the factor 2"
call = "scale([1, 2, 3], 2)"
[[goal.expect]]
actual = "result"
equals = "[2, 4, 6]"
say = "each value is doubled, in order"
msg = "scale must multiply every value by k"

[[goal]]
id = "g2"
name = "empty_list_stays_empty"
kind = "answer"
subject = "calc.scale"
given = "an empty list"
call = "scale([], 5)"
[[goal.expect]]
actual = "result"
equals = "[]"
say = "an empty list gives an empty list"
msg = "scale of an empty list is empty"
'''
MISSING_IMPORT = "Traceback (most recent call last):\nImportError: cannot import name 'scale' from 'calc' (/workspace/calc.py)\n"
PASSING = ("test_g1_multiplies_every_value (tests_proof.test_scale.Goals.test_g1_multiplies_every_value) ... ok\n"
           "test_g2_empty_list_stays_empty (tests_proof.test_scale.Goals.test_g2_empty_list_stays_empty) ... ok\n")
SYNTAX = "  File \"/workspace/tests_proof/test_scale.py\", line 7\n    result = scale([1, 2, 3], 2\nSyntaxError: '(' was never closed\n"


def git(ws, *args):
    return subprocess.run(["git", "-C", str(ws), *args], capture_output=True, text=True, check=True).stdout


def state(ws):
    return git(ws, "rev-parse", "HEAD").strip(), git(ws, "status", "--porcelain", "--untracked-files=all")


def make_project(tmp_path):
    ws = tmp_path / "proj"
    (ws / "tests").mkdir(parents=True)
    (ws / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (ws / "tests" / "__init__.py").write_text("")
    (ws / "tests" / "test_calc.py").write_text("import unittest\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n")
    (ws / ".gitignore").write_text(".locarness/\n__pycache__/\n")
    git(tmp_path, "init", "-q", "-b", "main", str(ws))
    git(ws, "config", "user.name", "T")
    git(ws, "config", "user.email", "t@example.invalid")
    git(ws, "add", "-A")
    git(ws, "commit", "-q", "-m", "start")
    init_workspace(ws)
    h = Harness(ws)
    h.add_domain("calc", "Calculator")
    return h


class Sandbox:
    """`run_in_sandbox` stubbed: answers with `output`; keeps the files of tests_proof at the moment of the call; may raise."""

    def __init__(self, ws, output, code=1, boom=False, during=None):
        self.ws, self.output, self.code, self.boom, self.calls, self.seen, self.during = ws, output, code, boom, [], [], during

    def __call__(self, cmd, workdir, **kw):
        self.calls.append(cmd)
        proof = self.ws / "tests_proof"
        self.seen.append(sorted(p.name for p in proof.iterdir()) if proof.is_dir() else [])
        if self.during:
            self.during()  # what happens in the workspace while the check runs
        if self.boom:
            raise RuntimeError("the sandbox died")
        return SimpleNamespace(exit_code=self.code, output=self.output, seconds=0.1, timed_out=False)


def stub(monkeypatch, h, output, **kw):
    sb = Sandbox(h.ws, output, **kw)
    monkeypatch.setattr(workcheck, "run_in_sandbox", sb)
    return sb


def check_or_fail(h, check_id):
    """`check_goals` on the standard record; an exception is a failure that names the check (a refusal that is missing may crash later instead of answering)."""
    try:
        return h.check_goals(RECORD, REQUEST, ACCEPT, GOALS)
    except Exception as e:
        pytest.fail(f"{check_id}: the check raised {e!r} where it must answer with a refusal")


def test_a_dirty_workspace_and_an_occupied_goals_path_are_refused_before_any_sandbox_run(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    sb = stub(monkeypatch, h, MISSING_IMPORT)
    (h.ws / "scratch.txt").write_text("x")
    before = state(h.ws)
    a = check_or_fail(h, "PRODUCT-dirty")
    assert (a["good"], a.get("stage")) == (False, "workspace") and "uncommitted changes (scratch.txt)" in a["problems"][0], f"PRODUCT-dirty: a dirty workspace is refused: {a}"
    assert not sb.calls and state(h.ws) == before, "PRODUCT-dirty: nothing ran and the workspace is as it was"
    (h.ws / "scratch.txt").unlink()
    (h.ws / "tests_proof").mkdir()
    (h.ws / "tests_proof" / "test_scale.py").write_text("x")
    git(h.ws, "add", "-A")
    git(h.ws, "commit", "-q", "-m", "a file at the goals path")
    before = state(h.ws)
    a = check_or_fail(h, "PRODUCT-occupied")
    assert (a["good"], a.get("stage")) == (False, "goals") and "already at" in a["problems"][0], f"PRODUCT-occupied: a file at the goals path is refused: {a}"
    assert not sb.calls and state(h.ws) == before and (h.ws / GOALS).read_text() == "x", "PRODUCT-occupied: the file is untouched"


def test_a_goals_path_outside_the_workspace_of_the_wrong_shape_or_writable_without_the_prove_hook_is_refused(tmp_path):
    h = make_project(tmp_path)
    cfg = h.cfg.run_config()
    say = lambda goals, hooks=None: goals_path_problems(h.ws, cfg, PYTHON, goals, hooks)  # noqa: E731
    assert "outside the workspace" in say("../x/test_a.py")[0] and "outside the workspace" in say("/etc/test_a.py")[0], "PRODUCT-path: a path outside the workspace is refused"
    assert "must be tests_proof/test_*.py" in say("tests/test_scale.py")[0] and "must be" in say("tests_proof/scale.py")[0], "PRODUCT-path: only the language's shape is run and frozen"
    assert "no goals path" in say("")[0], "PRODUCT-path: an empty path is refused"
    assert say(GOALS, ["prove"]) == [] and "without the prove hook" in say(GOALS, [])[0], "PRODUCT-path: a path under a write root is safe only because the prove hook freezes it"


def test_a_record_that_is_not_good_adds_nothing_and_leaves_head_and_status_as_they_were(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    cases = {
        "a goal that passes on the start state": (PASSING, 0, RECORD, "passes on the start state"),
        "an invented subject": (MISSING_IMPORT, 1, RECORD.replace("calc.scale", "calc.scaled"), "`calc.scaled` is not in the project"),
        "a record that does not compile": (SYNTAX, 1, RECORD, "SyntaxError"),
    }
    for name, (output, code, record, wanted) in cases.items():
        stub(monkeypatch, h, output, code=code)
        before = state(h.ws)
        try:
            out = h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=record)
        except Exception as e:
            pytest.fail(f"PRODUCT-refuse: {name}: raised {e!r}")
        assert out["added"] is False and out["good"] is False and wanted in " ".join(out["problems"]), f"PRODUCT-refuse: {name}: {out}"
        assert state(h.ws) == before and not (h.ws / "tests_proof").exists(), f"PRODUCT-refuse: {name}: head and status as they were"
    assert h.list_items() == [], "PRODUCT-refuse: nothing was added to the store"


def test_a_check_that_fails_in_the_sandbox_takes_the_goals_file_and_the_folders_it_made_out_again(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    sb = stub(monkeypatch, h, "", boom=True)
    before = state(h.ws)
    with pytest.raises(RuntimeError, match="sandbox died"):
        h.check_goals(RECORD, REQUEST, ACCEPT, GOALS)
    assert sb.seen == [["__init__.py", "test_scale.py"]], f"PRODUCT-cleanup: the goals file and the init file stood there during the check: {sb.seen}"
    assert not (h.ws / "tests_proof").exists() and state(h.ws) == before, "PRODUCT-cleanup: after a failed check the file, its init and the folder are gone"


def test_python_gets_its_proof_folder_importable_with_the_first_goals_file(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    stub(monkeypatch, h, MISSING_IMPORT)
    out = h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    assert out["added"] is True, out
    files = git(h.ws, "show", "--name-only", "--format=", "HEAD").split()
    assert sorted(files) == ["tests_proof/__init__.py", "tests_proof/test_scale.py"], f"PRODUCT-support: the goals file and the package marker go in one commit: {files}"


def test_a_good_record_goes_through_the_same_add_path_as_a_goals_file_and_the_budget_follows_the_goals(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    stub(monkeypatch, h, MISSING_IMPORT)
    seen = []
    real = Harness._add_item
    monkeypatch.setattr(Harness, "_add_item", lambda self, *a: (seen.append(a), real(self, *a))[1])
    out = h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    row = h.store.item(out["id"])
    assert out["added"] and seen and seen[0][-1] == GOALS, f"PRODUCT-same-path: the record's item is added by the call a goals file is added by: {seen}"
    assert row["budget_steps"] == h.cfg.budget + 2 * 2 and row["goals"] == GOALS and row["hooks"] == '["prove"]', f"PRODUCT-same-path: the budget is the base plus two a goal, D-124: {dict(row)}"
    assert list(out["goals"]) == ["g1", "g2"] and "each value is doubled" in out["goals"]["g1"] and out["commit"] == gitops.head(h.ws), f"PRODUCT-same-path: the answer carries the sentences and the commit: {out}"


def test_the_records_text_is_kept_with_the_item_word_for_word(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    stub(monkeypatch, h, MISSING_IMPORT)
    out = h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    ev = [r for r in h.store.records(kind="EV") if "goal record" in r.title]
    assert len(ev) == 1 and ev[0].body == RECORD and ev[0].author == "user", f"PRODUCT-record: the record's text is an EV record, word for word: {ev}"
    assert any(f == ev[0].id and t == out["id"] and typ == "evidence_for" for f, t, typ in h.store.record(out["id"]).links), "PRODUCT-record: linked evidence_for the item"


def test_an_add_that_fails_after_the_install_is_undone_and_the_item_dropped(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    stub(monkeypatch, h, MISSING_IMPORT)
    before = state(h.ws)
    monkeypatch.setattr(Harness, "_keep_record", lambda *a: (_ for _ in ()).throw(RuntimeError("store full")))
    with pytest.raises(RuntimeError, match="store full"):
        h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    assert state(h.ws) == before and not (h.ws / "tests_proof").exists(), "PRODUCT-rollback: the commit and the file are gone, head and status as they were"
    assert [i["status"] for i in h.list_items()] == ["dropped"], "PRODUCT-rollback: the item the store already holds is dropped, nothing is deleted"


def test_a_record_is_checked_and_added_only_while_no_run_is_active_and_without_the_prove_hook_it_is_refused(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    sb = stub(monkeypatch, h, MISSING_IMPORT)
    gate = threading.Event()
    h._thread = threading.Thread(target=gate.wait)
    h._thread.start()
    h._active = 7
    try:
        for call in (lambda: h.check_goals(RECORD, REQUEST, ACCEPT, GOALS), lambda: h.add_item("S", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)):
            raised = ""
            try:
                call()
            except RunRefused as e:
                raised = str(e)
            assert "run 7 is still active" in raised, f"PRODUCT-lock: refused while a run is active: {raised!r}"
        assert not sb.calls, "PRODUCT-lock: nothing ran"
    finally:
        gate.set()
        h._thread.join()
    with pytest.raises(Exception, match="needs the prove hook"):
        h.add_item("S", REQUEST, "calc", ACCEPT, hooks=[], goals=GOALS, goal_record=RECORD)
    assert not sb.calls, "PRODUCT-lock: without the prove hook the refusal comes before the check"


def test_an_item_without_a_record_is_added_as_it_always_was(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    sb = stub(monkeypatch, h, MISSING_IMPORT)
    before = state(h.ws)
    try:
        rid = h.add_item("Plain", REQUEST, "calc", ACCEPT, hooks=["prove"], goals="")
    except Exception as e:
        pytest.fail(f"PRODUCT-plain: an item without a record is added without a check: {e!r}")
    assert isinstance(rid, str) and rid.startswith("P-") and not sb.calls and state(h.ws) == before, f"PRODUCT-plain: the id as a string, no sandbox, no commit: {rid!r}"


def test_lc_goals_check_prints_the_sentences_or_the_problems_and_sets_the_exit_code(tmp_path, monkeypatch, capsys):
    h = make_project(tmp_path)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(h.ws))
    rec = tmp_path / "record.toml"
    rec.write_text(RECORD)
    argv = ["goals", "check", "--record", str(rec), "--goal", REQUEST, "--accept", ACCEPT, "--goals", GOALS]
    stub(monkeypatch, h, MISSING_IMPORT)
    assert lc(argv) == 0 and "The record is good (2 goals)" in capsys.readouterr().out, "PRODUCT-cli: a good record exits 0 with its sentences"
    stub(monkeypatch, h, PASSING, code=0)
    code = None
    try:
        lc(argv)
    except SystemExit as e:
        code = e.code
    out = capsys.readouterr().out
    assert code == 1 and "The record cannot be used (run)" in out and "passes on the start state" in out, f"PRODUCT-cli: a record that is not good exits 1 with the stage and the problems: {code} {out}"
    stub(monkeypatch, h, MISSING_IMPORT)
    assert lc(["item", "add", "Scale", "--goal", REQUEST, "--primary", "calc", "--accept", ACCEPT, "--hooks", "prove", "--record", str(rec), "--goals", GOALS]) == 0
    first = capsys.readouterr().out.splitlines()[0]
    assert first == "P-001", f"PRODUCT-cli: `item add --record` prints the item's id first: {first!r}"


def test_the_mcp_tools_take_a_record_and_say_what_the_check_cannot_find(tmp_path):
    h = make_project(tmp_path)
    tools = {t.name: t for t in asyncio.run(build_server(h).list_tools())}
    assert "check_goals" in tools, "PRODUCT-mcp: a check_goals tool"
    assert "goal_record" in tools["add_item"].input_schema["properties"], "PRODUCT-mcp: add_item takes a goal record"
    for name in ("check_goals", "add_item"):
        d = tools[name].description
        assert "goal record" in d.lower() and "problems" in d, f"PRODUCT-mcp: {name}'s description says what comes back: {d[:80]}"
    assert "cannot tell a goal that is also wrong after a correct change" in tools["check_goals"].description, "PRODUCT-mcp: the description states the check's limit"


@docker
def test_a_python_record_is_checked_and_added_in_the_real_sandbox(tmp_path):
    h = make_project(tmp_path)
    before = state(h.ws)
    good = h.check_goals(RECORD, REQUEST, ACCEPT, GOALS)
    assert good["good"] and state(h.ws) == before, f"PRODUCT-sandbox: the real proof command finds both goals red on the start state: {good}"
    passing = RECORD.replace('call = "scale([], 5)"', 'call = "add(0, 0)"').replace("scale of an empty list is empty", "zero plus zero is zero").replace('equals = "[]"', 'equals = "0"').replace('uses = ["from calc import scale"]', 'uses = ["from calc import scale, add"]')
    bad = h.check_goals(passing, REQUEST, ACCEPT, GOALS)
    assert not bad["good"] and "passes on the start state" in " ".join(bad["problems"]), f"PRODUCT-sandbox: a goal that passes where it must fail is found: {bad}"
    assert state(h.ws) == before, "PRODUCT-sandbox: and nothing is left"


def test_a_python_from_import_is_cut_to_the_names_a_goal_uses_so_a_goal_that_passes_alone_is_seen():
    from locarness.goalq.alone import alone_file
    from locarness.goalq.question import parse
    qf = parse(RECORD.replace('uses = ["from calc import scale"]', 'uses = ["from calc import scale, add", "import math"]').replace('call = "scale([], 5)"', 'call = "add(0, 0)"').replace("scale of an empty list is empty", "zero plus zero is zero"))
    first, second = alone_file(qf, qf.questions[0]), alone_file(qf, qf.questions[1])
    assert first.uses == ("from calc import scale",) and second.uses == ("from calc import add",), f"ALONE-python: each goal alone imports only what it names: {first.uses} {second.uses}"


def test_a_change_made_while_the_record_is_checked_is_refused_and_neither_swept_in_nor_lost(tmp_path, monkeypatch):
    h = make_project(tmp_path)

    def foreign():
        (h.ws / "calc.py").write_text("def add(a, b):\n    return a + b  # the owner's edit\n")
        (h.ws / "notes.txt").write_text("the delegating session's note\n")

    stub(monkeypatch, h, MISSING_IMPORT, during=foreign)
    head = gitops.head(h.ws)
    out = h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    assert out["added"] is False and out["stage"] == "workspace" and "changed during the check" in out["problems"][0], f"PRODUCT-changed: refused, and it says why: {out}"
    assert (h.ws / "calc.py").read_text().endswith("# the owner's edit\n") and (h.ws / "notes.txt").read_text() == "the delegating session's note\n", "PRODUCT-changed: both foreign changes are byte for byte as they were"
    assert gitops.head(h.ws) == head and not (h.ws / "tests_proof").exists() and h.list_items() == [], "PRODUCT-changed: head unchanged, no goals file, no item"
    assert sorted(gitops.changed_files(h.ws)) == ["calc.py", "notes.txt"], "PRODUCT-changed: the status is the foreign changes and nothing else"


def test_the_commit_holds_exactly_the_paths_it_was_given_whatever_else_is_staged_or_changed(tmp_path):
    h = make_project(tmp_path)
    (h.ws / "calc.py").write_text("def add(a, b):\n    return a + b  # staged\n")
    git(h.ws, "add", "calc.py")
    (h.ws / "tests" / "test_calc.py").write_text("# modified, not staged\n")
    (h.ws / "mine.txt").write_text("x")
    gitops.commit_paths(h.ws, ["mine.txt"], "only mine")
    assert git(h.ws, "show", "--name-only", "--format=", "HEAD").split() == ["mine.txt"], "PRODUCT-bypath: the commit holds only the path it was given"
    assert git(h.ws, "diff", "--cached", "--name-only").split() == ["calc.py"] and git(h.ws, "diff", "--name-only").split() == ["tests/test_calc.py"], "PRODUCT-bypath: the foreign staged and unstaged changes are as they were"


def test_an_add_that_fails_after_the_install_takes_back_its_own_commit_and_files_and_leaves_a_change_made_since(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    stub(monkeypatch, h, MISSING_IMPORT)
    head = gitops.head(h.ws)

    def fail(self, *a):
        (h.ws / "calc.py").write_text("def add(a, b):\n    return a + b  # edited after the install\n")
        (h.ws / "late.txt").write_text("made after the install\n")
        raise RuntimeError("store full")

    monkeypatch.setattr(Harness, "_keep_record", fail)
    with pytest.raises(RuntimeError, match="store full"):
        h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    assert gitops.head(h.ws) == head and not (h.ws / "tests_proof").exists(), "PRODUCT-undo: the install's commit and files are gone"
    assert (h.ws / "calc.py").read_text().endswith("# edited after the install\n") and (h.ws / "late.txt").read_text() == "made after the install\n", "PRODUCT-undo: a change made since is still there, byte for byte"
    assert sorted(gitops.changed_files(h.ws)) == ["calc.py", "late.txt"] and git(h.ws, "diff", "--cached", "--name-only") == "", "PRODUCT-undo: nothing of the install is left in the index or the status"
    assert [i["status"] for i in h.list_items()] == ["dropped"], "PRODUCT-undo: the item is dropped"


def test_when_the_head_has_moved_on_after_the_install_history_is_not_rewritten_and_the_error_says_what_was_left(tmp_path, monkeypatch):
    h = make_project(tmp_path)
    stub(monkeypatch, h, MISSING_IMPORT)

    def fail(self, *a):
        (h.ws / "later.txt").write_text("a later commit\n")
        gitops.commit_paths(h.ws, ["later.txt"], "a commit on top of the install's")
        raise RuntimeError("store full")

    monkeypatch.setattr(Harness, "_keep_record", fail)
    seen = ""
    try:
        h.add_item("Scale", REQUEST, "calc", ACCEPT, hooks=["prove"], goals=GOALS, goal_record=RECORD)
    except Exception as e:
        seen = f"{type(e).__name__}: {e}"
    log = git(h.ws, "log", "--format=%s").splitlines()
    assert "history was not rewritten" in seen and "store full" in seen and "tests_proof/test_scale.py" in seen, f"PRODUCT-moved: the error says what was left: {seen!r}"
    assert log[0] == "a commit on top of the install's" and log[1].endswith("(D-219)") and (h.ws / GOALS).exists(), f"PRODUCT-moved: both commits and the goals file are still there: {log}"
    assert [i["status"] for i in h.list_items()] == ["dropped"], "PRODUCT-moved: the item is dropped all the same"
