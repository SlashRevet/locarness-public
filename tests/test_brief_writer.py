"""D-205: a second model writes the sentences of each slice's brief on the code-written cut; code refuses what does not fit."""
import json
import shutil
import sys
import tomllib
from dataclasses import replace

from bench.kit import Project
from bench.proofs import proof_file
from bench.slices import load_slices
from locarness.brief_writer import (STAYS_PHRASES, SYSTEM, Brief, brief_messages, merge, plan_file, python_files, read_brief, refusals,
                                    write_briefs)
from locarness.llm import Completion
from locarness.slicer_check import generate
from locarness.slicer_split import Record, background_text, read_records
from locarness.store import Store
from spikes.plan_brief import main

PROJECT = Project()
GOOD_A = ("Make the tokenizer keep the `$` signs of a reference in the token's text.", "Only `sheet/tokens.py` changes. `sheet/refs.py` stays.")
GOOD_B = ("Teach the parser the three absolute shapes and give `Ref` two flags; edit `sheet/parser.py`.", "`parse_ref` keeps its two return values; `sheet/refs.py` is not changed.")


def reply(request: str, background: str) -> str:
    return f"REQUEST:\n<<<\n{request}\n>>>\nBACKGROUND:\n<<<\n{background}\n>>>"


class FakeModel:
    """A ChatModel with scripted replies, in call order; every call is kept as it was made."""
    label = "fake-model"

    def __init__(self, *replies: str):
        self.replies, self.calls = list(replies), []

    def complete(self, messages, schema=None, *, schema_name="action", max_tokens=4096, temperature=0.2, sampling=None):
        assert self.replies, "BRIEF-repair-once: the model was called more often than the test scripted"
        self.calls.append({"messages": json.loads(json.dumps(messages)), "schema": schema, "max_tokens": max_tokens, "temperature": temperature})
        return Completion(self.replies.pop(0), None, "thought", 100, 20, 0.5, "stop")


class Cut:
    """E15 cut by code, at its start state: what the script holds before the first call."""

    def __init__(self, tmp_path):
        parent = PROJECT.by_id["E15"]
        ws = tmp_path / "ws"
        PROJECT.make_workspace(parent, ws)
        _, hand = read_records((PROJECT.root / "splits" / "E15.toml").read_text())
        self.parent = parent
        self.split, text = generate(ws, proof_file(PROJECT, parent), "E15", parent.title, parent.visible, hand, ["sheet"])
        self.records = read_records(text)[1]
        self.code, self.workspace = python_files(ws, ["sheet"]), set(python_files(ws, ["."]))

    def write(self, model, store):
        return write_briefs(model, store, self.parent.title, self.parent.request, self.split, self.code, self.workspace)


def test_the_prompt_for_a_slice_carries_every_slices_facts_marks_the_target_and_holds_the_code(tmp_path):
    cut = Cut(tmp_path)
    a, b = brief_messages("T", "the request", cut.split, "E15a", cut.code), brief_messages("T", "the request", cut.split, "E15b", cut.code)
    assert [m["role"] for m in a] == ["system", "user"] and a[0]["content"] == SYSTEM, "BRIEF-prompt: one system and one user message"
    user = a[1]["content"]
    assert user.startswith("# The task: T\nthe request\n\n# The slices, in order\n## E15a: "), "BRIEF-prompt: the task, then the slices"
    assert "(write this one)" in user.split("## E15b:")[0] and "(write this one)" not in user.split("## E15b:")[1].split("# The code")[0], (
        "BRIEF-target: the target slice's heading, and only it, ends in (write this one)")
    assert "Files it may change: `sheet/ast.py`, `sheet/parser.py`, `sheet/sheet.py`" in user and "- A REF token's text keeps any `$` signs" in user
    spec_b = cut.split.slices[1]
    assert background_text(spec_b) in user and "returns 2 values; keep it" in user, "BRIEF-facts: each slice's kept-contract and path lines, as the split renders them"
    assert f"# The code\n## {min(cut.code)}\n```python\n" in user and "sheet/refs.py" in cut.code and "## sheet/refs.py\n```python\n" in user, "BRIEF-code: every code file, sorted, in a fenced block"
    assert user.endswith("\n# Write the brief for E15a") and b[1]["content"].endswith("\n# Write the brief for E15b"), "BRIEF-last: the last line names the slice"
    assert a == brief_messages("T", "the request", cut.split, "E15a", cut.code), "the text is deterministic"


def test_the_reader_reads_the_two_blocks_stripped_even_inside_one_code_fence_and_names_what_is_missing():
    good = "REQUEST:\n<<<\n  Change a.  \n>>>\n\nBACKGROUND:\n<<<\nKeep b.\n>>>\n"
    assert read_brief(good) == (Brief("Change a.", "Keep b."), None), "BRIEF-read-strip: a brief is the two block texts, stripped"
    assert read_brief("```\n" + good.strip() + "\n```") == (Brief("Change a.", "Keep b."), None), "BRIEF-read-fence: one code fence around the reply is read"
    assert read_brief("request:\n<<<\nx\n>>>\nBackground:\n<<<\ny\n>>>")[0] == Brief("x", "y"), "labels are read in any case"
    brief, why = read_brief("REQUEST:\n<<<\nx\n>>>\n")
    assert brief is None and "BACKGROUND" in why and "REQUEST" not in why, "BRIEF-read-missing: the reason names the block that is missing"
    brief, why = read_brief("I would change the tokenizer.")
    assert brief is None and "REQUEST" in why and "BACKGROUND" in why, "BRIEF-read-missing: both are named when neither is there"


def test_a_brief_with_an_empty_block_or_naming_a_file_the_project_does_not_have_is_refused():
    workspace = {"sheet/tokens.py", "sheet/refs.py"}
    roots = ("sheet/tokens.py",)
    assert refusals(Brief("Change it.", "Keep it."), roots, workspace) == [], "BRIEF-refuse-empty: a fitting brief passes"
    assert any("BACKGROUND is empty" in r for r in refusals(Brief("Change it.", ""), roots, workspace)), "BRIEF-refuse-empty: an empty block is named"
    assert refusals(Brief("", ""), roots, workspace) == ["REQUEST is empty", "BACKGROUND is empty"]
    for brief in (Brief("Add `tests/test_e15_new.py`.", "x"), Brief("Change it.", "See `sheet/nothing.py`.")):
        reasons = refusals(brief, roots, workspace)
        assert len(reasons) == 1 and "is not a file of the project" in reasons[0], "BRIEF-refuse-unknown: a path in either block that the workspace does not have is refused"
    assert refusals(Brief("Use `parse_ref` and `Ref.col_abs`, see `sheet.py`.", "Notes in `splits/E15.toml` and `x/y.txt`."), roots, workspace) == [], (
        "BRIEF-path-shape: only a backticked path with a / that ends in .py is checked, nothing else is refused")


def test_request_may_name_only_the_slices_files_and_background_may_name_any_existing_file(tmp_path):
    cut = Cut(tmp_path)
    b_roots = cut.split.slices[1].write_roots
    refused = refusals(Brief("Widen `sheet/refs.py` so that it accepts a `$`.", "Keep it."), b_roots, cut.workspace)
    assert len(refused) == 1 and "REQUEST names `sheet/refs.py`" in refused[0] and "may not change" in refused[0], (
        "BRIEF-refuse-root: E15b's REQUEST naming sheet/refs.py is refused")
    assert refusals(Brief("Edit `sheet/parser.py` and `sheet/ast.py`.", "`parse_ref` in `sheet/refs.py` is called from the parser."), b_roots, cut.workspace) == [], (
        "BRIEF-refuse-background: BACKGROUND may name any existing file, and REQUEST the slice's own")


def test_a_plain_path_is_read_like_a_backticked_one_and_a_path_named_twice_counts_once(tmp_path):
    cut = Cut(tmp_path)
    b_roots = cut.split.slices[1].write_roots
    reasons = refusals(Brief("Edit sheet/refs.py so parse_ref returns four values.", "Keep it."), b_roots, cut.workspace)
    assert len(reasons) == 1 and "REQUEST names `sheet/refs.py`" in reasons[0], "BRIEF-path-plain: a plain folder/name.py in REQUEST is read like a backticked one"
    reasons = refusals(Brief("Edit `sheet/ast.py`.", "See tests/test_nope.py for the shapes."), b_roots, cut.workspace)
    assert len(reasons) == 1 and "BACKGROUND names `tests/test_nope.py`, which is not a file of the project" in reasons[0], (
        "BRIEF-path-plain: a plain path in BACKGROUND that the workspace does not have is refused")
    reasons = refusals(Brief("Edit `sheet/ast.py`.", "See `tests/test_nope.py` and tests/test_nope.py again."), b_roots, cut.workspace)
    assert len(reasons) == 1, "BRIEF-path-once: a path in backticks and the same path plain count once"
    assert refusals(Brief("Edit sheet/ast.py.", "Notes in splits/E15.toml and x/y.txt."), b_roots, cut.workspace) == [], (
        "BRIEF-path-shape: only a token folder/name.py is a path, nothing else is refused")


def test_a_request_may_name_a_foreign_file_only_in_a_sentence_that_says_it_stays(tmp_path):
    cut = Cut(tmp_path)
    roots, ws = cut.split.slices[1].write_roots, cut.workspace
    run = lambda request: refusals(Brief(request, "Keep it."), roots, ws)  # noqa: E731
    first_run = "The evaluation logic in `sheet/evaluate.py` must remain unchanged, treating absolute and relative references identically for value lookup."
    assert run(f"Edit `sheet/parser.py`. {first_run}") == [], "BRIEF-stays-phrase: the refused sentence of the first run says unchanged and passes"
    for phrase in STAYS_PHRASES:
        assert run(f"Edit sheet/ast.py. Leave sheet/refs.py: it {phrase}.") == [], f"BRIEF-stays-phrase: {phrase!r} says the file stays"
    assert run("Edit sheet/ast.py. sheet/refs.py is UNCHANGED.") == [], "BRIEF-stays-case: the phrases are matched in any case"
    assert len(run("Edit sheet/refs.py so parse_ref returns four values.")) == 1, "BRIEF-stays-dot: the dot inside a file name ends no sentence"
    assert len(run("Edit sheet/ast.py. Then widen sheet/refs.py. It must stay unchanged elsewhere.")) == 1, (
        "BRIEF-stays-sentence: another sentence that names the file without a phrase is refused, whatever the next one says")
    assert len(run("Keep sheet/refs.py unchanged\nEdit sheet/refs.py now")) == 1, "BRIEF-stays-line: a line break ends a sentence"


def test_a_slices_own_write_root_is_a_file_of_the_project_even_when_it_does_not_exist_yet():
    workspace, roots = {"sheet/tokens.py"}, ("sheet/functions.py",)
    assert refusals(Brief("Create `sheet/functions.py` with the function table.", "Keep `sheet/tokens.py`; sheet/functions.py is new."), roots, workspace) == [], (
        "BRIEF-new-root: a write root that does not exist yet may be named in both blocks")
    (reason,) = refusals(Brief("Create `sheet/functions.py`.", "See sheet/other.py."), roots, workspace)
    assert "BACKGROUND names `sheet/other.py`, which is not a file of the project" in reason, "BRIEF-refuse-unknown: another missing path is still refused"


def test_the_brief_calls_take_their_reply_cap_as_an_argument_and_record_the_completions_reasoning(tmp_path):
    cut = Cut(tmp_path)
    model = FakeModel(reply(*GOOD_A), reply("Widen `sheet/refs.py`.", "x"), reply(*GOOD_B))
    store = Store(tmp_path / "s.db")
    write_briefs(model, store, cut.parent.title, cut.parent.request, cut.split, cut.code, cut.workspace, max_tokens=333)
    assert [c["max_tokens"] for c in model.calls] == [333, 333, 333], "BRIEF-max-tokens BRIEF-max-tokens-repair: the cap is the argument's, on the repair turn too"
    write_briefs(FakeModel(reply(*GOOD_A), reply(*GOOD_B)), Store(tmp_path / "t.db"), cut.parent.title, cut.parent.request, cut.split, cut.code, cut.workspace)
    assert {r["reasoning"] for r in store.db.execute("SELECT reasoning FROM steps")} == {"thought"}, "BRIEF-record-reasoning: the reasoning is kept on the step"


def test_the_brief_reader_stays_strict_a_missing_opener_or_a_wrong_closer_is_refused_as_before_d_210():
    """D-210's tolerances belong to the step reader (`reply_forms.read_step_block`); the briefs' blocks use the strict `read_block`."""
    brief, why = read_brief("REQUEST:\nChange a.\n>>>\nBACKGROUND:\n<<<\nKeep b.\n>>>")
    assert brief is None and "no REQUEST block" in why, "BRIEF-strict: a block with no opening marker is not read as a brief block"
    brief, why = read_brief("REQUEST:\n<<<\nChange a.\n<<<\nBACKGROUND:\n<<<\nKeep b.\n>>>")
    assert brief is None and "no BACKGROUND block" in why, "BRIEF-strict: a block closed with the opening marker is not read either: REQUEST runs on and swallows BACKGROUND, as before"
    assert read_brief("REQUEST:\n<<<\nChange a.\n>>>\nBACKGROUND:\n<<<\nKeep b.\n>>>")[0] == Brief("Change a.", "Keep b."), "the strict form is read as before"


def test_the_prompt_ends_with_the_one_rule_about_code_and_d_211s_three_rules_are_gone():
    """D-211's three rules were reverted (R-790): measured, the planner still said how in words (EXPERIMENTS, "The brief prompt without how")."""
    rules = SYSTEM.split("Rules:\n")[1].splitlines()
    assert rules[3:] == ["- No code blocks and no solution code. Plain sentences, at most 120 words per block."], (
        "BRIEF-last-rule BRIEF-d211-gone: the last rule is the one sentence D-205 built, word for word, and D-211's three are not there")
    assert "Do not say how to build it" not in SYSTEM and "say why it fails" not in SYSTEM, "BRIEF-d211-gone: D-211's three rules are gone"
    assert len(rules) == 4 and "Kept contracts" in rules[1] and "Do not invent tests or files" in rules[2], "the other rules stay as they were"


def test_the_merge_keeps_codes_first_line_and_fact_lines_and_the_records_own_fields(tmp_path):
    cut = Cut(tmp_path)
    for rec, spec in zip(cut.records, cut.split.slices):
        out = merge(rec, Brief("Do the part.", "Keep the rest."))
        assert out.request == rec.request.split("\n")[0] + "\nDo the part." and out.request.startswith("Change"), "BRIEF-merge-head: code's own first line, then the model's REQUEST"
        assert out.background == "Keep the rest." + ("\n\n" + background_text(spec) if background_text(spec) else ""), (
            "BRIEF-merge-facts: the model's BACKGROUND, a blank line, then code's fact lines byte for byte")
        assert (out.id, out.title, out.visible, out.write_roots, out.goals) == (rec.id, rec.title, rec.visible, rec.write_roots, rec.goals), (
            "BRIEF-merge-keep: id, title, visible, write roots and goals never change")
    bare = Record("X", "t", "v.py", "Change only `a.py`.\n- goal", ("a.py",), ("g",), "")
    assert merge(bare, Brief("R", "B")).background == "B", "with no fact lines the background is the model's text alone"


def test_the_call_asks_without_a_schema_at_temperature_zero_and_one_fresh_conversation_per_slice(tmp_path):
    cut, model = Cut(tmp_path), None
    model = FakeModel(reply(*GOOD_A), reply(*GOOD_B))
    results = cut.write(model, Store(tmp_path / "s.db"))
    assert [r.id for r in results] == ["E15a", "E15b"] and all(r.brief and r.calls == 1 and not r.reasons for r in results)
    assert [(c["schema"], c["temperature"], c["max_tokens"]) for c in model.calls] == [(None, 0, 1024)] * 2, (
        "BRIEF-call: no schema, temperature 0, 1024 tokens")
    assert [len(c["messages"]) for c in model.calls] == [2, 2] and model.calls[0]["messages"] != model.calls[1]["messages"], "one fresh conversation per slice"


def test_a_refused_reply_gets_one_repair_turn_that_carries_the_reply_and_the_reasons(tmp_path):
    cut = Cut(tmp_path)
    bad = reply("Widen `sheet/refs.py`.", "x")
    model = FakeModel(reply(*GOOD_A), bad, reply(*GOOD_B))
    results = cut.write(model, Store(tmp_path / "s.db"))
    assert [r.calls for r in results] == [1, 2] and results[1].brief == Brief(*GOOD_B) and results[1].reasons == (), "BRIEF-repair-sent: the refused slice is asked once more"
    first, second = model.calls[1]["messages"], model.calls[2]["messages"]
    assert second[:2] == first and len(second) == 4, "the repair turn starts from the same messages"
    assert second[2] == {"role": "assistant", "content": bad}, "BRIEF-repair-history: the model's own reply goes back as an assistant message"
    assert "REQUEST names `sheet/refs.py`" in second[3]["content"] and "`<<<`" in second[3]["content"] and second[3]["role"] == "user", (
        "BRIEF-repair-reasons: a user message lists the reasons and repeats the two-block form")


def test_a_second_refusal_leaves_the_slice_without_a_brief_and_no_plan_file_is_written(tmp_path):
    cut = Cut(tmp_path)
    model = FakeModel(reply(*GOOD_A), reply("Widen `sheet/refs.py`.", "x"), reply("Widen `sheet/refs.py` now.", "y"))
    results = cut.write(model, Store(tmp_path / "s.db"))
    assert len(model.calls) == 3, "BRIEF-repair-once: a slice gets one repair turn, not more"
    assert results[1].brief is None and results[1].calls == 2 and "REQUEST names `sheet/refs.py`" in results[1].reasons[0], "BRIEF-second-refusal: the second reply's reasons stay"
    assert plan_file("E15", "fake-model", cut.records, results) is None, "BRIEF-plan-none: with a slice without a brief no file is written"


def test_every_call_is_a_plan_step_in_the_store_with_its_reasons_when_refused(tmp_path):
    cut, store = Cut(tmp_path), Store(tmp_path / "s.db")
    bad = reply("Widen `sheet/refs.py`.", "x")
    model = FakeModel(reply(*GOOD_A), bad, reply(*GOOD_B))
    cut.write(model, store)
    rows = store.db.execute("SELECT * FROM steps ORDER BY rowid").fetchall()
    assert [(r["mode"], r["action"]) for r in rows] == [("plan", "brief")] * 3, "BRIEF-record-mode: every call is a plan-mode brief step"
    assert [r["valid"] for r in rows] == [1, 0, 1], "BRIEF-record-valid: a step is valid when its brief fits"
    assert [json.loads(r["prompt"]) for r in rows] == [c["messages"] for c in model.calls], "the prompt is the messages as JSON"
    assert rows[1]["output"] == bad and (rows[1]["prompt_tokens"], rows[1]["completion_tokens"], rows[1]["seconds"]) == (100, 20, 0.5), (
        "BRIEF-record-tokens: the raw reply, the tokens and the seconds are recorded")
    assert "REQUEST names `sheet/refs.py`" in rows[1]["result"] and rows[0]["result"] == "", "BRIEF-record-result: a refused reply stays on record with its reasons"


def test_the_plan_file_loads_as_a_split_of_the_parent_and_says_who_wrote_what(tmp_path):
    cut = Cut(tmp_path)
    results = cut.write(FakeModel(reply(*GOOD_A), reply(*GOOD_B)), Store(tmp_path / "s.db"))
    text = plan_file("E15", "fake-model", cut.records, results)
    assert "written by fake-model (D-205" in text.split("parent =")[0] and "cut by code (D-203" in text and "THE FIRST FORM'S LIMIT (R-706)" in text, (
        "BRIEF-plan-header: the header names the model, the cut and the limit")
    root = tmp_path / "project"
    shutil.copytree(PROJECT.root, root)
    (root / "splits" / "E15-plan.toml").write_text(text)
    project = Project()
    project.root = root
    parent, slices = load_slices(project, "E15-plan")
    assert parent.id == "E15" and [s.id for s in slices] == ["E15a", "E15b"], "BRIEF-plan-load: the plan file is a split of E15 with two slices"
    gen = {r.id: r for r in cut.records}
    for s, (request, background) in zip(slices, (GOOD_A, GOOD_B)):
        assert s.request.strip() == gen[s.id].request.split("\n")[0] + "\n" + request and s.background.startswith(background)
        assert s.background.endswith(gen[s.id].background) and s.write_roots == gen[s.id].write_roots and s.goals == gen[s.id].goals
    assert [r.id for r in read_records(text)[1]] == ["E15a", "E15b"] and tomllib.loads(text)["parent"] == "E15"
    assert replace(read_records(text)[1][0], request="", background="") == replace(cut.records[0], request="", background=""), "the files, goals and test names are code's"


def run_script(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["plan_brief", *argv])
    try:
        main()
    except SystemExit:
        return True
    return False


def test_the_script_prints_both_prompts_on_a_dry_run_without_a_server_and_refuses_a_label_without_the_prefix(monkeypatch, capsys):
    plan = PROJECT.root / "splits" / "E15-plan.toml"
    before = plan.read_bytes() if plan.exists() else None
    exited = run_script(monkeypatch, "--item", "E15", "--model", "x", "--base-url", "http://127.0.0.1:1", "--label", "pl-plan-dry", "--dry-run")
    out = capsys.readouterr().out
    assert not exited and "===== E15a: user (" in out and "===== E15b: user (" in out and "(write this one)" in out, (
        "PLANBRIEF-dry: --dry-run prints each slice's messages and needs no server")
    assert (plan.read_bytes() if plan.exists() else None) == before, "a dry run writes no plan file"
    assert run_script(monkeypatch, "--item", "E15", "--model", "x", "--label", "plan-dry", "--dry-run"), (
        "PLANBRIEF-label: a label without the pl- prefix is refused")
