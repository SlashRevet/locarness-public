"""D-099 (R-099, R-116, R-118): an identical edit is answered with the model's own note beside the unchanged text; an
exact resend is named; LOOP-5 still sees the resend as a repeat."""
import pytest

from bench.kit import TEST_CMD, Project
from locarness.fake import ScriptedModel
from locarness.noop import OWN, REPLACE, RESEND, WRITE, noop_answer, own_answer, own_resend
from locarness.run_types import StepView
from locarness.testhistory import CheckHistory
from locarness.run import RunConfig, run_item
from locarness.store import Store

FILE = "x = 1\n\ndef f():\n    return x\n"
LOOP5 = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, stall_repeats=3)


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


@pytest.fixture
def env(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=10)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    return store, item, ws


def test_an_identical_replace_quotes_the_note_beside_the_unchanged_text():
    f = noop_answer("replace", {"path": "sheet/a.py", "old": "def f():\n    return x", "new": "def f():\n    return x"}, FILE,
                    "Fix the indentation of f so it sits inside the class.")
    assert f.code == REPLACE and f.text.startswith("nothing changed: `new` is the same text as `old` (2 lines from line 3 of "
                                                   "sheet/a.py: `def f():`).") and (
        'Your note says: "Fix the indentation of f so it sits inside the class.". None of that is in `new`.' in f.text), (
        "D-099: the answer puts the model's note beside the unchanged text and its place")
    assert "to move code, `old` must reach from where the code is to where it goes" in f.text
    bare = noop_answer("replace", {"path": "sheet/a.py", "old": "y", "new": "y"}, FILE, "")
    assert "Your note says" not in bare.text and "1 line of sheet/a.py: `y`" in bare.text, "no note, no quote; no line when `old` is not in the file"


def test_an_identical_write_is_answered_with_the_note_and_counted():
    f = noop_answer("write_file", {"path": "sheet/a.py", "content": FILE}, FILE, "Rewrite with the fix.")
    assert f.code == WRITE and f.text == ('nothing changed: sheet/a.py already has exactly this content (4 lines). Your note '
                                          'says: "Rewrite with the fix.". If that change is still missing, it is not in '
                                          '`content` either.'), "D-099: a whole-file write of the file's own content quotes the note"
    assert noop_answer("write_file", {"path": "sheet/a.py", "content": "y = 2\n"}, FILE, "") is None
    assert noop_answer("append_file", {"path": "sheet/a.py", "content": ""}, FILE, "").code == "", "the empty append keeps no code"


def test_an_exact_resend_is_named_and_loop5_still_blocks_it(env):
    store, item, ws = env
    same = {"path": "sheet/x.py", "old": "b = 2", "new": "b = 2"}  # not the text the last edit wrote (that is D-100's case)
    script = [step("write_file", path="sheet/x.py", content="a = 1\nb = 2\n"),
              step("replace", path="sheet/x.py", old="a = 1", new="a = 3")] + [
        step("replace", note=f"Add the check, attempt {i}.", **same) for i in range(4)] + [step("to_plan", reason="x")]
    out = run_item(store, ScriptedModel(script), item, ws, LOOP5)
    res = [r["result"] for r in store.run_steps(out.run_id)]
    assert "This is the same call as step 3." in res[3] and "same call" not in res[2], (
        "D-099: an exact resend of a no-op call names the step it repeats")
    assert out.end_reason == "blocked" and "LOOP-5" in res[-1], (
        "R-118: LOOP-5 keys a no-op step on its call, so resends with varying notes still block the run")
    counts = dict(store.db.execute("select name, count(*) from metrics where name like 'NOOP-%' group by name").fetchall())
    assert counts == {REPLACE: 4, RESEND: 3}, "the codes are counted on the steps, never shown"


def _wrote(n, new, note="Add the REF pattern."):
    return StepView(n, note, "replace", {"path": "sheet/tokens.py", "old": "x", "new": new}, "replaced in sheet/tokens.py")


def test_a_noop_resending_the_runs_own_last_edit_is_found():
    steps = [_wrote(2, "_REF = 1\n"), StepView(3, "", "read_file", {"path": "sheet/tokens.py"}, "..."), _wrote(4, "_REF = 1\n_TOK = 2")]
    resend = {"path": "sheet/tokens.py", "old": "_REF = 1\n_TOK = 2", "new": "_REF = 1\n_TOK = 2"}
    assert own_resend("replace", resend, steps).n == 4, "D-100: a no-op re-sending the text the run's last edit of the file wrote is found"
    assert own_resend("replace", dict(resend, old="y = 0", new="y = 0"), steps) is None, "other text is D-099's case"
    assert own_resend("replace", dict(resend, path="sheet/other.py"), steps) is None, "only the same file's last edit counts"


def test_the_own_resend_answer_names_the_step_its_note_and_the_tests_after_it():
    prior, h = _wrote(4, "_REF = 1"), CheckHistory()
    assert "; no test has run since, so run the tests to see what still fails." in own_answer(prior, None).text, (
        "D-100: no check since the step says so")
    h.record(4, "s1", False, ["t.T.test_a"], ["- ERROR test_a (t.T): SheetSyntaxError: unexpected character '$' at sheet/tokens.py:81"])
    f = own_answer(prior, h.latest_since(4), "Handle empty calls like SUM().")
    assert f.code == OWN and f.text == ('nothing changed: `new` is the same as `old`. This text is what step 4 wrote (its note '
        'then: "Add the REF pattern."). Your note now: "Handle empty calls like SUM().". If that is the change step 4 made, it '
        "is already in the file, and the tests after it (step 4) said: ERROR test_a (t.T): SheetSyntaxError: unexpected "
        "character '$' at sheet/tokens.py:81. If it is a new change, it is not in `new` yet: put the changed lines into `new`."), (
        "D-100: the answer names the step, its note and the failing line the tests gave after it")  # R-128: facts, both cases
    h.record(6, "s2", True)
    assert ", and the tests after it (step 6) passed. If it is a new change" in own_answer(prior, h.latest_since(4)).text, (
        "D-100: a green check after it is said")
