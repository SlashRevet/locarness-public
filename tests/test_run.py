"""The code-mode run loop on the store (P2 step 3), driven by the scripted fake model."""
import json
import shutil
import subprocess

import pytest

from bench.kit import TEST_CMD, Project
from bench.runner import BenchOptions, parse_overrides, run_config
from locarness.fake import ScriptedModel
from locarness.llm import Completion
from locarness.run import RunConfig, run_item
from locarness.store import Store, StoreError

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)  # ACCEPT-0 has its own tests


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


@pytest.fixture
def env(tmp_path):
    """A store with one approved item and the E01 benchmark workspace."""
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=10)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    return store, item, ws


@docker
def test_scripted_run_is_accepted_and_fully_recorded(env, tmp_path):
    store, item, ws = env
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    script = [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]
    script += [step("run_tests"), step("done", summary="tokenizer done")]

    out = run_item(store, ScriptedModel(script), item, ws, CFG)

    assert out.end_reason == "accepted" and store.record(item).status == "done"
    assert "sheet/tokens.py" in out.files_changed and out.last_test == "exit 0"
    steps = store.run_steps(out.run_id)
    assert [r["action"] for r in steps][-2:] == ["run_tests", "done"]
    assert all(r["result"] for r in steps)  # every step keeps what the harness did
    evs = store.records(kind="EV")
    assert len(evs) == 2 and all((e.id, item, "evidence_for") in e.links for e in evs)
    summary = store.resolve(out.summary_anchor)[0]
    assert summary.author == "tool" and "accepted" in summary.text and "tokenizer done" in summary.text


def test_binding_records_are_fed_and_logged(env):
    store, item, ws = env
    d = store.add_record("D", "Numbers are Decimal, never float", domains=["expr"])
    s = store.add_record("S", "Keep tokens immutable", domains=["expr"])
    model = ScriptedModel([step("to_plan", reason="conflict check")])

    out = run_item(store, model, item, ws, CFG)

    prompt = model.seen[0][1]["content"]
    assert f"{d} (decision, expr): Numbers are Decimal" in prompt and f"{s} (steer, expr)" in prompt
    sid = store.run_steps(out.run_id)[0]["id"]
    assert store.provenance(sid)["fed"] == [item, d, s]
    assert out.end_reason == "to_plan" and store.record(item).status == "blocked"


def test_step1_two_cutoffs_in_a_row_end_the_run(env):
    store, item, ws = env
    cut = Completion("", None, "x" * 5000, 3000, 4096, 60.0, "length", "invalid")
    out = run_item(store, ScriptedModel([cut, cut]), item, ws, CFG)
    assert out.end_reason == "error" and out.steps == 2, "STEP-1: the second cutoff in a row must end the run"
    steps = store.run_steps(out.run_id)
    assert all(not r["valid"] for r in steps) and steps[0]["reasoning"] == "x" * 5000  # output kept (PRIN-8)
    n = store.db.execute("SELECT COUNT(*) FROM metrics WHERE name = 'length_cutoff'").fetchone()[0]
    assert n == 2


def test_step1_one_cutoff_is_retried(env):
    store, item, ws = env
    cut = Completion("", None, "", 3000, 4096, 60.0, "length", "invalid")
    out = run_item(store, ScriptedModel([cut, step("to_plan", reason="stop")]), item, ws, CFG)
    assert out.end_reason == "to_plan" and out.steps == 2


def test_loop4_second_circle_blocks_the_run(env):
    store, item, ws = env
    a = step("write_file", path="sheet/x.py", content="a = 1\n")
    b = step("write_file", path="sheet/x.py", content="b = 2\n")
    out = run_item(store, ScriptedModel([a, b, a, b, a]), item, ws, CFG)
    results = [r["result"] for r in store.run_steps(out.run_id)]
    assert "LOOP" in results[2] and "LOOP" in results[3], "LOOP-1: returning to an earlier state must give a notice"
    assert out.end_reason == "blocked" and out.steps == 4, "LOOP-4: the second circle must block the run"


def test_loop2_asks_for_tests_after_three_edits(env):
    store, item, ws = env
    from dataclasses import replace
    edits = [step("write_file", path=f"sheet/f{i}.py", content=f"x = {i}\n") for i in range(3)]
    out = run_item(store, ScriptedModel([*edits, step("to_plan", reason="x")]), item, ws, replace(CFG, auto_tests=False))
    assert "run_tests now" in store.run_steps(out.run_id)[2]["result"], "LOOP-2's notice when LOOP-3 (auto_tests) is off"


@docker
def test_loop2b_runs_the_tests_at_the_threshold_and_shows_the_digest(env):
    """D-090: pl-map3-reg-r1 E14 made thirteen edits without a test run, the LOOP-2 notice in every third result."""
    from dataclasses import replace
    store, item, ws = env
    edits = [step("write_file", path=f"sheet/f{i}.py", content=f"x = {i}\n") for i in range(5)]
    out = run_item(store, ScriptedModel([*edits, step("to_plan", reason="x")]), item, ws, CFG)  # auto_tests is the default since 2026-10-08
    res = [s["result"] for s in store.run_steps(out.run_id)]
    assert "LOOP-2: 3 edits without a test run; the harness ran them:\nexit " in res[2] and "tests ran" in res[2], (
        f"LOOP-2b: the harness must run the tests at the threshold and show the digest: {res[2]!r}"
    )
    assert "run_tests now" not in res[2], "LOOP-2b replaces the notice"
    assert "harness ran them" not in res[3] and "harness ran them" not in res[4], "the counter resets after the harness's run"
    assert out.report["guards"]["auto_tests"] == 1 and out.report["guards"]["green_done"] == 0
    assert any(r.title.startswith("tests ") for r in store.records(kind="EV")) if hasattr(store, "records") else True


def test_out1_trims_the_prompt_to_keep_output_room(env):
    store, item, ws = env
    (ws / "sheet" / "big.py").write_text("x = 1  # filler\n" * 3000)  # ~48k chars
    model = ScriptedModel([step("to_plan", reason="x")])
    # 4096 tokens: even the first prompt (the 48k file clipped to 12k chars) can't fit, so the later trims must run
    clipped = RunConfig(write_roots=["sheet"], protected=["tests"], context_tokens=4096, accept_must_fail=False, file_view="clipped")
    run_item(store, model, item, ws, clipped)  # the clipped view: OUT-1's trims cut the file (the whole view lists it instead)
    # untrimmed, the prompt is refused before the model call (OUT-1-refuse), so check that it got through at all
    assert model.seen, "OUT-1: the prompt must be trimmed until the output room fits (no prompt reached the model)"
    sent = sum(len(m["content"]) for m in model.seen[0])
    assert sent / 3.0 <= 4096 - 2048, "OUT-1: the prompt must be trimmed until the output room fits"
    assert "chars cut" in model.seen[0][1]["content"]


def test_out1_refuses_a_prompt_that_cannot_fit(env):
    store, item, ws = env
    model = ScriptedModel([])  # must never be called
    out = run_item(store, model, item, ws, RunConfig(write_roots=["sheet"], protected=["tests"], context_tokens=2200, accept_must_fail=False))
    assert out.end_reason == "error" and model.seen == [], "OUT-1: a prompt that cannot fit must never reach the model"
    assert "prompt does not fit" in store.run_steps(out.run_id)[0]["result"]


def test_write_rules_and_append(env):
    store, item, ws = env
    script = [
        step("append_file", path="sheet/long.py", content="part1\n"),
        step("append_file", path="sheet/long.py", content="part2\n"),
        step("write_file", path="tests/test_x.py", content="x"),
        step("write_file", path="../outside.py", content="x"),
        step("to_plan", reason="x"),
    ]
    out = run_item(store, ScriptedModel(script), item, ws, CFG)
    assert (ws / "sheet" / "long.py").read_text() == "part1\npart2\n"
    results = [r["result"] for r in store.run_steps(out.run_id)]
    assert "protected" in results[2] and "outside the workspace" in results[3]
    assert not (ws / "tests" / "test_x.py").exists()


def test_a_run_needs_an_approved_item(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions")
    item = store.add_item("X", "g", primary="expr", accept="true")
    # CFG turns ACCEPT-0 off: with it on, `accept="true"` is refused before the approval check is reached (R-381)
    with pytest.raises(StoreError, match="must be approved"):
        run_item(store, ScriptedModel([]), item, tmp_path, CFG)


def test_store_migrates_v1_to_current(tmp_path):
    import sqlite3

    from locarness import store_schema as st

    v1 = st.SCHEMA_SQL.replace("    result            TEXT NOT NULL DEFAULT '',   -- what the harness did with it (action result)\n", "")
    v1 = v1.replace("    call              TEXT NOT NULL DEFAULT '',   -- D-201: the read step as JSON (either reply form); '' when invalid\n", "")
    v1 = v1.replace("    commit_sha  TEXT,\n    branch      TEXT                              -- failed attempt saved here (D-031)\n", "    commit_sha  TEXT\n")
    v1 = v1.replace(
        "    parent_id    TEXT REFERENCES records(id),\n    frame        TEXT NOT NULL DEFAULT '',       -- PLAN-5: task type + what to watch (D-037)\n"
        "    hooks        TEXT NOT NULL DEFAULT '[]',     -- opt-in moment hooks by name, a JSON list (D-049)\n"
        "    goals        TEXT NOT NULL DEFAULT ''        -- D-124: the item's own goals file, workspace-relative; '' = none named\n",
        "    parent_id    TEXT REFERENCES records(id)\n",
    )
    assert "branch" not in v1 and "result            TEXT" not in v1 and "call              TEXT" not in v1 and "frame" not in v1 and "hooks" not in v1 and "goals" not in v1
    db = sqlite3.connect(tmp_path / "old.db")
    db.executescript(v1)
    db.execute("PRAGMA user_version = 1")
    db.commit()
    db.close()
    s = Store(tmp_path / "old.db")
    assert s.db.execute("PRAGMA user_version").fetchone()[0] == st.SCHEMA_VERSION
    assert {"result", "call"} <= {r[1] for r in s.db.execute("PRAGMA table_info(steps)")}, "migrations 1 and 6 add the steps' columns"
    assert "branch" in [r[1] for r in s.db.execute("PRAGMA table_info(runs)")]
    assert {"frame", "hooks", "goals"} <= {r[1] for r in s.db.execute("PRAGMA table_info(plan_items)")}


def test_frame_line_is_shown_before_the_goal(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions")
    item = store.add_item("T", "Build the tokenizer.", primary="expr", accept="true", frame="Type: tokenizer. Watch: invalid input must raise.")
    store.set_status(item, "approved")
    model = ScriptedModel([step("to_plan", reason="x")])
    run_item(store, model, item, tmp_path, RunConfig(accept_must_fail=False))
    prompt = model.seen[0][1]["content"]
    assert prompt.index("Frame: Type: tokenizer. Watch: invalid input must raise.") < prompt.index("Build the tokenizer.")


@docker
def test_accept0_refuses_an_item_whose_acceptance_already_passes(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions")
    item = store.add_item("Vacuous", "g", primary="expr", accept="true")
    store.set_status(item, "approved")
    with pytest.raises(StoreError, match="ACCEPT-0"):
        run_item(store, ScriptedModel([]), item, tmp_path, RunConfig())
    assert store.runs_of(item) == []
    assert any("ACCEPT-0" in r.title for r in store.records(kind="EV"))


@docker
def test_accept0_lets_a_failing_acceptance_start(env):
    store, item, ws = env  # E01 start state: the tokenizer test fails
    out = run_item(store, ScriptedModel([step("to_plan", reason="x")]), item, ws, RunConfig(write_roots=["sheet"], protected=["tests"]))
    assert out.end_reason == "to_plan"


@docker
def test_gate1_runs_gates_in_order_and_stops_at_the_first_failure(env, tmp_path):
    store, item, ws = env
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    solve = [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]
    gates = ["true", "python3 -c 'raise SystemExit(3)'", "false"]
    cfg = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, gates=gates)
    out = run_item(store, ScriptedModel([*solve, step("done", summary="x"), step("to_plan", reason="gate keeps failing")]), item, ws, cfg)
    results = [r["result"] for r in store.run_steps(out.run_id)]
    assert "gate `python3 -c 'raise SystemExit(3)'` failed (exit 3)" in results[-2]
    gate_evs = [r.title for r in store.records(kind="EV") if r.title.startswith("gate")]
    assert gate_evs == [f"gate {item}: exit 0", f"gate {item}: exit 3"]  # the third gate never ran
    assert out.end_reason == "to_plan"


def test_sum1_summary_has_fixed_fields(env):
    store, item, ws = env
    script = [step("write_file", path="sheet/a.py", content="a = 1\n"), step("to_plan", reason="needs a decision on number types")]
    out = run_item(store, ScriptedModel(script), item, ws, CFG)
    r = out.report
    assert r["end_reason"] == "to_plan" and r["changed"] == ["sheet/a.py"] and r["model_said"] == "needs a decision on number types"
    assert r["guards"] == {"circles": 0, "cutoffs": 0, "outside_edits": 0, "stalls": 0, "missing_reads": 0, "green_done": 0, "budget_done": 0, "auto_tests": 0} and r["last_test"] == "not run"
    text = store.resolve(out.summary_anchor)[0].text
    for field in ("- Changed: sheet/a.py", "- Tests: not run", "- Git:", "- Model said: needs a decision", "- Guards: 0 circle notices"):
        assert field in text, field


def test_prin12_summary_names_the_checks_that_did_not_run(env):
    store, item, ws = env  # not a git repo, ACCEPT-0 switched off in CFG
    out = run_item(store, ScriptedModel([step("to_plan", reason="x")]), item, ws, CFG)
    text = store.resolve(out.summary_anchor)[0].text
    assert "- Checks off: git: no commit, no outside-edit detection, no stale-decision check; ACCEPT-0" in text
    assert len(out.report["checks_off"]) == 2


def test_noop_edits_are_not_circles_and_notices_name_the_right_step(env):
    store, item, ws = env
    a = step("write_file", path="sheet/x.py", content="a = 1\n")
    b = step("write_file", path="sheet/x.py", content="b = 2\n")
    same = step("replace", path="sheet/x.py", old="b = 2", new="b = 2")
    script = [a, b, same, same, step("write_file", path="sheet/x.py", content="b = 2\n"), a, step("to_plan", reason="x")]
    out = run_item(store, ScriptedModel(script), item, ws, CFG)
    res = [r["result"] for r in store.run_steps(out.run_id)]
    assert not any("LOOP" in r for r in res[2:5]) and out.end_reason == "to_plan", "D-054: a no-op edit must not count as a circle"
    assert "This text is what step 2 wrote" in res[2] and "This text is what step 2 wrote" in res[4], (
        "D-100: the run answers a re-send of its own last edit with that step")
    assert "exactly as they were after step 1." in res[5], "D-054: the circle notice must name the step that produced the state"


@docker
def test_an_unchecked_own_resend_runs_the_checks_only_with_the_flag(env):
    """D-104: pl-bundle-reg-r1 E14 re-sent step 4 four times; no test had run after step 4, so D-100's answer could only say
    "run the tests" (a notice). With `noop_runs_checks` the harness runs them and the answer quotes the failing line."""
    store, item, ws = env
    red = store.add_item("Red", "g", primary="expr", accept="echo 'FAIL: test_x (t.T)'; exit 1", budget=10)
    for flag in (True, False):
        line = f"b = {int(flag)}"  # each pass writes new text: the workspace is shared, an identical write would be a no-op
        script = [step("write_file", path="sheet/x.py", content=line + "\n"), step("replace", path="sheet/x.py", old=line, new=line),
                  step("to_plan", reason="x")]
        store.set_status(red, "approved")
        cfg = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, noop_runs_checks=flag)
        out = run_item(store, ScriptedModel(list(script)), red, ws, cfg)
        answer = store.run_steps(out.run_id)[1]["result"]
        assert ("NOOP-1: no test had run since step 1; the harness ran them:" in answer) == flag and (
            "no test has run since" in answer) != flag, (
            "D-104: with the flag an unchecked re-send of the run's own edit runs the checks; without it the answer is D-100's")
    assert RunConfig().noop_runs_checks is False, "D-104: dark until screened (R-220)"


def test_edit_places_answer_a_missed_old_only_with_the_flag(env):
    """D-119: with `edit_places` a `replace` whose `old` is not in the file gets the closest place; without it, today's line."""
    store, item, ws = env
    for flag in (True, False):
        line = f"c = {int(flag)}"
        script = [step("write_file", path="sheet/y.py", content=f"# head\n{line}\n"), step("replace", path="sheet/y.py", old=f"{line}   ", new="c = 9"),
                  step("to_plan", reason="x")]
        store.set_status(item, "approved")
        cfg = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, edit_places=flag)
        out = run_item(store, ScriptedModel(list(script)), item, ws, cfg)
        answer = store.run_steps(out.run_id)[1]["result"]
        assert answer.startswith("`old` occurs 0 times") and ("differs from lines 2–2 of sheet/y.py only by spaces" in answer) == flag, (
            "D-119: the place is added to a missed old's answer only with the flag")
    assert RunConfig().edit_places is True, "D-119: on by default since R-501"


def test_prompt1_files_first_keeps_the_previous_prompt_as_the_next_ones_prefix(env):
    """PROMPT-1 (FEED-5, D-106): on a step that changed no file the next prompt must start with the previous one up to the
    end of its history, so the server reuses its cache; R-242: with the files after the history it re-read 96 % of every
    prompt. `read_part` steps: a repeated `read_file` collapses the earlier read's entry and changes the prefix itself."""
    store, item, ws = env
    script = [step("read_part", path="sheet/__init__.py", part="1-1"), step("read_part", path="sheet/__init__.py", part="1-1"),
              step("to_plan", reason="x")]
    for flag in (True, False):
        model = ScriptedModel(list(script))
        cfg = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, files_first=flag)
        store.set_status(item, "approved")
        run_item(store, model, item, ws, cfg)
        second, third = (model.seen[k][1]["content"] for k in (1, 2))
        head = second[: second.index("Return the next action")]
        assert third.startswith(head) == flag, (
            "PROMPT-1: with files first the next prompt starts with the previous one through its history; without, it does not")
    assert RunConfig().files_first is True, "D-106: on by default since R-262 (E15 x 15 no harm, 5.4 s per step)"


CUT = Completion("", None, "", 3000, 4096, 60.0, "length", "invalid")
LOOP5 = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, stall_repeats=3)
NO_LOOP5 = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, stall_repeats=None)  # the guard off (D-076: on by default)


def test_step2_separated_cutoffs_hit_the_per_run_cap(env):
    store, item, ws = env
    script = [CUT, step("read_file", path="sheet/__init__.py"), CUT, step("to_plan", reason="x")]
    capped = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, cutoffs_per_run=2)
    out = run_item(store, ScriptedModel(list(script)), item, ws, capped)
    assert out.end_reason == "error" and out.steps == 3, "STEP-2: the second separated cutoff must end the run at cap 2"
    last = store.run_steps(out.run_id)[-1]["result"]
    assert last == "cut off at the token limit without an action; 2 cutoffs in this run, the cap is 2"
    off = run_item(store, ScriptedModel(list(script)), item, ws, CFG)
    assert off.end_reason == "to_plan" and off.report["guards"]["cutoffs"] == 2  # default: separated cutoffs go on


@docker
def test_loop5_identical_test_runs_block_the_run(env):
    store, item, ws = env
    stuck = store.add_item("Stuck", "g", primary="expr", accept="echo same failure; exit 1", budget=10)
    store.set_status(stuck, "approved")
    out = run_item(store, ScriptedModel([step("run_tests")] * 4 + [step("to_plan", reason="x")]), stuck, ws, LOOP5)
    last = store.run_steps(out.run_id)[-1]["result"]
    assert out.end_reason == "blocked" and out.steps == 4, "LOOP-5: three exact repeats in a row must block the run"
    assert last.endswith("LOOP-5: the last 3 steps repeated earlier steps exactly "
                         "(step 2 = step 1, step 3 = step 1, step 4 = step 1); this run ends here")
    assert out.report["guards"]["stalls"] == 1 and "- Guards: 0 circle notices, 0 cutoffs, 0 outside edits, stall" in (
        store.resolve(out.summary_anchor)[0].text)


def test_loop5_needs_exact_repeats_and_is_off_by_default(env):
    store, item, ws = env
    same = [step("read_file", path="sheet/__init__.py")] * 4 + [step("to_plan", reason="x")]
    out = run_item(store, ScriptedModel(list(same)), item, ws, LOOP5)
    assert out.end_reason == "blocked" and out.steps == 4, "LOOP-5: identical reads must block the run"
    assert "LOOP-5: the last 3 steps" in store.run_steps(out.run_id)[-1]["result"]
    assert run_item(store, ScriptedModel(list(same)), item, ws, NO_LOOP5).end_reason == "to_plan"  # switched off
    misses = [step("read_file", path=f"sheet/m{i}.py") for i in range(4)] + [step("to_plan", reason="x")]
    out = run_item(store, ScriptedModel(misses), item, ws, LOOP5)
    assert out.end_reason == "to_plan", "LOOP-5: reads of different paths are no repeats"
    assert out.report["guards"] == {"circles": 0, "cutoffs": 0, "outside_edits": 0, "stalls": 0, "missing_reads": 4, "green_done": 0, "budget_done": 0, "auto_tests": 0}
    assert "- Guards: 0 circle notices, 0 cutoffs, 0 outside edits, 4 missing reads" in store.resolve(out.summary_anchor)[0].text


GREEN = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, stall_repeats=3, green_repeat_done=True)


@docker
def test_green_1_takes_an_identical_fully_green_repeat_as_done(env):
    """GREEN-1 (D-086): pl-inv-r1 E11 was fully green and re-ran the tests three times 'to confirm before finishing';
    LOOP-5 blocked it at hidden 8/8. A fully green repeat is a finished item whose done the model has not said."""
    from locarness.run_actions import GREEN_LINE
    store, item, ws = env
    green = store.add_item("Green", "g", primary="expr", accept="echo all good; exit 0", budget=10)
    store.set_status(green, "approved")
    script = [step("run_tests"), step("run_tests"), step("to_plan", reason="never reached")]
    out = run_item(store, ScriptedModel(list(script)), green, ws, GREEN)
    assert out.end_reason == "accepted" and out.steps == 2, "GREEN-1: an identical fully green test repeat must end the run as accepted"
    last = store.run_steps(out.run_id)[-1]
    assert last["action"] == "run_tests" and GREEN_LINE in last["result"] and last["result"].endswith("acceptance tests pass")
    assert out.report["guards"]["green_done"] == 1 and store.record(green).status == "done"
    green2 = store.add_item("Green again", "g", primary="expr", accept="echo all good; exit 0", budget=10)
    store.set_status(green2, "approved")
    off = run_item(store, ScriptedModel(list(script)), green2, ws, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, green_repeat_done=False))
    assert off.end_reason == "to_plan" and off.report["guards"]["green_done"] == 0, "switched off: a green repeat alone ends nothing"
    red = store.add_item("Red", "g", primary="expr", accept="echo nope; exit 1", budget=10)
    store.set_status(red, "approved")
    out = run_item(store, ScriptedModel([step("run_tests"), step("run_tests"), step("to_plan", reason="x")]), red, ws, GREEN)
    assert out.end_reason == "to_plan" and out.report["guards"]["green_done"] == 0, "GREEN-1 never fires on a red repeat"


def test_missed_read_lists_the_directory_only_when_switched_on(env):
    store, item, ws = env
    (ws / "sheet" / "sub").mkdir()
    (ws / "sheet" / "blob.bin").write_bytes(b"\xff\xfe\x00")
    script = [step("read_file", path="sheet/nope.py"), step("read_file", path="gone/x.py"), step("to_plan", reason="x")]
    on = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, list_dir_on_miss=True)
    res = [r["result"] for r in store.run_steps(run_item(store, ScriptedModel(list(script)), item, ws, on).run_id)]
    assert res[0] == "no such text file: sheet/nope.py. Files in sheet: __init__.py, sub/"
    assert res[1] == "no such text file: gone/x.py. no such directory: gone"
    res = [r["result"] for r in store.run_steps(run_item(store, ScriptedModel(list(script)), item, ws, CFG).run_id)]
    assert res[:2] == ["no such text file: sheet/nope.py", "no such text file: gone/x.py"]  # default: the old text


def test_bench_cfg_overrides_are_typed_and_checked():
    got = parse_overrides(["stall_repeats=3", "cutoffs_per_run=none", "list_dir_on_miss=true", "role=x"])
    assert got == {"stall_repeats": 3, "cutoffs_per_run": None, "list_dir_on_miss": True, "role": "x"}
    for bad in (["no_such_field=1"], ["stall_repeats"]):
        with pytest.raises(ValueError):
            parse_overrides(bad)
    cfg = run_config(Project(), Project().by_id["E16"], opts=BenchOptions(run_overrides=got))
    assert (cfg.stall_repeats, cfg.cutoffs_per_run, cfg.list_dir_on_miss, cfg.write_roots) == (3, None, True, ["sheet"])


def test_the_step_call_sends_the_configured_sampling_and_the_report_records_it(env):
    """D-200: the loop passes `RunConfig.sampling` to every step call; the report says what was sent."""
    from dataclasses import replace

    from locarness.llm import Sampling

    store, item, ws = env
    model = ScriptedModel([step("to_plan", reason="x")])
    out = run_item(store, model, item, ws, replace(CFG, sampling=Sampling(top_k=40)))
    assert model.kwargs[0]["sampling"] == Sampling(top_k=40), f"SAMPLING-run: the step call carries the sampling: {model.kwargs[0]}"
    assert out.report["sampling"]["top_k"] == 40


def test_cfg_builds_a_sampling_from_a_json_object():
    from locarness.llm import Sampling

    assert parse_overrides(['sampling={"top_k": 40}']) == {"sampling": Sampling(top_k=40)}, "CFG-unit: a JSON object builds the unit"
    assert parse_overrides(["sampling={}"]) == {"sampling": Sampling()}


def test_a_summary_with_a_sampling_in_its_config_is_written(tmp_path):
    """D-200's block A: every E15 run finished and was scored, then `write_summary` failed on the `Sampling` in `cfg`."""
    from bench.runner import write_summary
    from locarness.llm import Sampling

    write_summary(tmp_path, {"cfg": {"sampling": Sampling(top_k=40)}}, {"E15": {"end_reason": "accepted"}})
    written = json.loads((tmp_path / "summary.json").read_text())
    assert written["config"]["cfg"]["sampling"]["top_k"] == 40, "SUMMARY-unit: a unit in the config is written as its fields"
