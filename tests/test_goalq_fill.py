"""D-217, the fill step (dark): the model fills the values of goals whose kind and subject code named; a scripted model drives every test."""
import json
import subprocess
import sys
from dataclasses import dataclass, fields, replace

import httpx
import pytest

from locarness.fake import ScriptedModel
from locarness.goalq import Stub, check, fill
from locarness.goalq.checks import CheckResult, python_result, rust_result
from locarness.goalq.definitions import Definitions
from locarness.goalq.fill import FillConfig
from locarness.goalq.prompt import FillContext, estimate_tokens, fill_messages
from locarness.run_prompt import CHARS_PER_TOKEN
from locarness.goalq.question import Expect, Question, QuestionFile, Value
from locarness.goalq.reply import GOAL_SKIP, SCHEMA_NAME, object_schema, reply_schema
from locarness.goalq.styles import PYTHON_STYLE, RUST_STYLE
from locarness.llm import OpenAICompatModel

REQUEST = "In `calc.py`, make `add(a: int, b: int) -> int` return the sum, and add `scale(c: Counter, k: int) -> Counter` that multiplies the count."
CALC = "from dataclasses import dataclass\n\n\n@dataclass\nclass Counter:\n    count: int\n\n\ndef add(a: int, b: int) -> int:\n    return a - b\n"
STUBS = [Stub("g1", "adds", "answer", "calc.add"), Stub("g2", "scales", "answer", "calc.scale"), Stub("g3", "still", "keeps", "calc.add")]


def goal(gid, call, equals, say, **extra):
    """(the goal's id, its entry): the reply keys its goals by id (R-880)."""
    return gid, {"given": extra.pop("given", "two and three"), "steps": extra.pop("steps", []), "call": call,
                 "expect": [{"actual": "result", "equals": equals, "say": say, "msg": ""}], **extra}


def reply(*goals, uses=("import calc",)):
    return {"uses": list(uses), "goals": dict(goals)}


GOOD = reply(goal("g1", "calc.add(2, 3)", "5", "five"), goal("g2", "calc.scale(calc.Counter(2), 3).count", "6", "six"), goal("g3", "calc.add(0, 0)", "0", "zero"))


@pytest.fixture
def project(tmp_path):
    (tmp_path / "calc.py").write_text(CALC)
    return tmp_path


def context(root):
    return FillContext("A test is a unittest method; `uses` are import lines.", Definitions(root, {"calc.py"}, "python"))


def command_ok(rendered, qf):
    return CheckResult(red=tuple(q.test_name for q in qf.questions))


def run(model, root, command=command_ok, cfg=FillConfig()):
    return fill(model, STUBS, REQUEST, context(root), PYTHON_STYLE, command, cfg, item="calc")


def test_a_good_reply_becomes_the_expected_question_file_and_the_call_asks_for_constrained_json(project):
    model = ScriptedModel([GOOD])
    out = run(model, project)
    assert out.ok and len(out.turns) == 1 and out.reason == "", f"FILL-good: {out.reason}"
    q = out.file.questions[0]
    assert (q.id, q.name, q.kind, q.subject, q.call, q.expect) == ("g1", "adds", "answer", "calc.add", "calc.add(2, 3)", (Expect("result", "5", "five", ""),)), "FILL-good"
    assert out.file.item == "calc", "FILL-item: the item is the caller's, the reply does not name it"
    assert out.file.uses == ("import calc",) and check(out.file) == [] and out.rendered.exempt == ("g3_still",), "FILL-good: the file checks and renders"
    assert model.schemas[0] == reply_schema(STUBS) and model.kwargs[0]["schema_name"] == SCHEMA_NAME, "FILL-schema-sent: the call carries the reply's schema (the loop's response_format path)"


def test_a_reply_that_changes_a_stubs_kind_or_subject_is_overruled_by_the_stub(project):
    sly = json.loads(json.dumps(GOOD))
    sly["goals"]["g1"].update(kind="keeps", subject="calc.other", name="renamed", consumer="x.y")
    out = run(ScriptedModel([sly]), project)
    q = out.file.questions[0]
    assert out.ok and (q.kind, q.subject, q.name, q.consumer) == ("answer", "calc.add", "adds", ""), "FILL-stub: a stub's fields come from the stub, never from the reply"


def test_a_reply_failing_the_record_check_gets_one_repair_turn_that_carries_the_problem_lines_and_a_good_second_reply_is_taken(project):
    bad = json.loads(json.dumps(GOOD))
    bad["goals"]["g1"]["expect"] = [{"actual": "result", "equals": "", "say": "five", "msg": ""}]
    model = ScriptedModel([bad, GOOD])
    out = run(model, project)
    assert out.ok and [t.kind for t in out.turns] == ["fill", "repair"] and out.turns[0].stage == "record", f"FILL-repair: {out.turns}"
    repair = model.seen[1]
    assert repair[-2]["role"] == "assistant" and json.loads(repair[-2]["content"]) == bad, "FILL-repair: the first reply goes back as the assistant's"
    assert "goal g1, expectation 1: `equals` is empty" in repair[-1]["content"] and "(record)" in repair[-1]["content"], "FILL-repair: with the check's exact problem line"


def test_a_fill_that_keeps_failing_ends_after_its_repair_turns_as_failed_with_the_reason_and_asks_no_more(project):
    def bad(n):
        return reply(goal("g1", "calc.add(2, 3)", "", f"five {n}"), goal("g2", "calc.scale(2)", "6", "six"), goal("g3", "calc.add(0, 0)", "0", "zero"))
    model = ScriptedModel([bad(1), bad(2), bad(3), bad(4), GOOD])
    out = run(model, project)
    assert not out.ok and len(out.turns) == 4 and len(model.seen) == 4 and out.file is None, f"FILL-fail: one call and three repair turns, no fifth: {len(model.seen)}"
    assert out.reason.startswith("record: goal g1, expectation 1: `equals` is empty"), f"FILL-fail: the reason names the stage and the first problem: {out.reason}"
    short = ScriptedModel([bad(1), bad(2), GOOD])
    assert len(run(short, project, cfg=FillConfig(repairs=1)).turns) == 2, "FILL-fail: the number of repair turns is the config's"


def test_a_compile_failure_from_the_check_command_goes_back_clipped_and_a_clean_second_run_is_taken(project):
    calls = []

    def command(rendered, qf):
        calls.append(1)
        return CheckResult(errors="error: expected `;`\n" + "x" * 5000) if len(calls) == 1 else command_ok(rendered, qf)
    model = ScriptedModel([GOOD, GOOD])
    out = run(model, project, command)
    msg = model.seen[1][-1]["content"]
    assert out.ok and "(run)" in msg and "error: expected `;`" in msg and "[cut:" in msg and len(msg) < 2200, "FILL-compile: the compiler's text goes back, clipped and saying so"


def test_a_goal_green_on_the_start_state_is_worthless_and_a_keeps_is_exempt(project):
    seen = []

    def command(rendered, qf):
        seen.append(1)
        return CheckResult(passed=("g1_adds", "g3_still"), red=("g2_scales",)) if len(seen) == 1 else command_ok(rendered, qf)
    model = ScriptedModel([GOOD, GOOD])
    out = run(model, project, command)
    msg = model.seen[1][-1]["content"]
    assert out.ok and "goal g1: the test passes on the start state, so it proves nothing" in msg, "FILL-worthless: a goal green on the start state is reported"
    assert "goal g3" not in msg, "FILL-worthless: a keeps is exempt (R-529)"


def test_the_schema_follows_the_dataclasses_so_a_field_added_to_one_is_in_the_other():
    """Kept in the form that still makes sense after R-880: a goal's entry is the record's `Question` fields minus the stub's (and its id, now its key), an
    expectation's the record's `Expect` fields; `goals` has one required entry per stub id and nothing else; the record's shared `values` are not in the reply."""
    schema = reply_schema(STUBS)
    props = schema["properties"]
    goals = props["goals"]
    assert set(props) == {"uses", "goals"} and schema["required"] == ["uses", "goals"], "FILL-schema: the reply is `uses` and `goals` (no shared values)"
    assert list(goals["properties"]) == ["g1", "g2", "g3"] and goals["required"] == ["g1", "g2", "g3"] and goals["additionalProperties"] is False, "KEYED-schema: one required entry per stub id"
    one = goals["properties"]["g1"]["properties"]
    assert set(one) == {f.name for f in fields(Question)} - set(GOAL_SKIP), "FILL-schema: a goal's filled fields are the record's, minus the stub's and its id"
    assert set(one["expect"]["items"]["properties"]) == {f.name for f in fields(Expect)}, "FILL-schema: and an expectation's"

    @dataclass(frozen=True)
    class Wider(Expect):
        reason: str = ""
    assert "reason" in object_schema(Wider)["properties"] and object_schema(Wider)["required"][-1] == "reason", "FILL-schema: a field added to a record is in its schema"
    assert schema["additionalProperties"] is False and goals["properties"]["g1"]["additionalProperties"] is False


def test_the_schema_travels_as_the_loops_json_schema_response_format():
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}], "usage": {}})
    model = OpenAICompatModel("m", http=httpx.Client(transport=httpx.MockTransport(handler)))
    model.complete([{"role": "user", "content": "x"}], reply_schema(STUBS), schema_name=SCHEMA_NAME, max_tokens=4096)
    rf = bodies[0]["response_format"]
    assert rf["type"] == "json_schema" and rf["json_schema"]["strict"] is True and rf["json_schema"]["schema"] == reply_schema(STUBS), "FILL-wire: strict json_schema carries the reply's schema"


def test_the_prompt_holds_the_signature_and_types_of_an_existing_subject_and_says_a_new_one_does_not_exist(project):
    text = fill_messages(STUBS, REQUEST, context(project))[1]["content"]
    assert "def add(a: int, b: int) -> int:" in text, "FILL-prompt: the signature of an existing subject"
    assert "- g2 (answer) — subject `calc.scale`\n  it does not exist yet" in text, "FILL-prompt-new: a new subject says so"
    assert "class Counter:\n    count: int" in text, "FILL-prompt-types: the definition of a type the request names for a new subject"
    assert str(project) not in text and "calc.py" not in text.split("The task:")[1].split("The goals")[0].replace(REQUEST, ""), "FILL-prompt-plain: no path of ours beyond the request"
    assert text.count("- answer:") == 1 and text.count("- does:") == 1 and text.count("- reach:") == 1 and text.count("- keeps:") == 1, "FILL-prompt-kinds: the four kinds, one line each"


def test_the_whole_path_runs_for_real_in_python_red_on_a_start_state_green_on_a_change(project, tmp_path_factory):
    work = project

    def run_unittest(rendered, qf):
        (work / "tests_proof").mkdir(exist_ok=True)
        (work / "tests_proof" / "__init__.py").write_text("")
        (work / "tests_proof" / "test_goals.py").write_text(rendered.text)
        p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests_proof", "-t", ".", "-v"], cwd=work, capture_output=True, text=True)
        return python_result(p.returncode, p.stdout + p.stderr, tuple(rendered.sentences))
    out = run(ScriptedModel([GOOD]), project, run_unittest)
    assert out.ok, f"FILL-real-red: {out.reason}"
    assert set(out.check.red) == {"g1_adds", "g2_scales"} and out.check.passed == ("g3_still",), f"FILL-real-red: the goals fail where the change is missing (add is a minus, scale is not there); the keeps stays green: {out.check}"
    (work / "calc.py").write_text(CALC.replace("return a - b", "return a + b") + "\n\ndef scale(c, k):\n    return Counter(c.count * k)\n")
    after = run_unittest(out.rendered, out.file)
    assert after.passed == ("g1_adds", "g2_scales", "g3_still") and after.red == (), f"FILL-real-green: green on the change: {after}"


def test_the_check_readers_tell_a_missing_name_from_an_error_that_must_be_repaired():
    names = ("g1_a", "g2_b")
    missing = "error[E0599]: no method named `facet_counts` found\n  --> tests/x.rs:1\n\nerror: could not compile `rust_project` (test \"x\") due to 1 previous error\n"
    got = rust_result(101, missing, names)
    assert (got.red, got.errors) == (names, ""), "FILL-rust-missing: only a name that is not there yet: every test is red"
    syntax = "error: expected `;`, found `assert_eq`\n  --> tests/x.rs:9:272\n\nerror: could not compile `rust_project` (test \"x\") due to 1 previous error\n"
    assert rust_result(101, syntax, names).errors.startswith("error: expected `;`"), "FILL-rust-error: a syntax error goes back"
    both = "error[E0425]: cannot find value `x`\n  --> t.rs:3\n\nerror: expected `;`, found `assert_eq`\n  --> t.rs:9\n\nerror: could not compile `rust_project` due to 2 previous errors\n"
    assert rust_result(101, both, names).errors.count("error") == 2, "FILL-rust-error: a missing name beside a syntax error is not a red start: the syntax error goes back"
    glued = ("warning: `rust_project` (lib) generated 23 warnings\nerror: this file contains an unclosed delimiter\n  --> tests/x.rs:29:3\n   |\n6 | fn g()\n"
             "warning: `rust_project` (test) generated 1 warning\n\nerror: could not compile `rust_project` due to 1 previous error\nwarning: build failed\n")
    errors = rust_result(101, glued, names).errors
    assert errors == "error: this file contains an unclosed delimiter\n  --> tests/x.rs:29:3\n   |\n6 | fn g()", f"FILL-rust-glued: an error glued to a warning is found and no warning goes back: {errors!r}"
    mixed = "error[E0308]: mismatched types\n  --> t.rs\n\nerror: could not compile\n"
    assert "E0308" in rust_result(101, mixed, names).errors, "FILL-rust-error: a type error goes back"
    run_out = "test g1_a ... ok\ntest g2_b ... FAILED\n"
    assert rust_result(101, run_out, names) == CheckResult(passed=("g1_a",), red=("g2_b",)), "FILL-rust-run"


def test_a_subject_shared_by_goals_has_its_signature_shown_once_and_the_later_goal_points_at_the_first(project):
    text = fill_messages(STUBS, REQUEST, context(project))[1]["content"]
    assert text.count("def add(a: int, b: int) -> int:") == 1, "FILL-prompt-once: a shared subject's signature is shown once"
    assert "- g3 (keeps) — subject `calc.add`\n  the same subject as g1 (shown there)." in text, "FILL-prompt-once: the later goal says where it is shown"


def rust_tree(root):
    (root / "app" / "src" / "calc").mkdir(parents=True)
    (root / "app" / "Cargo.toml").write_text('[package]\nname = "demo"\n[lib]\npath = "src/lib.rs"\n')
    (root / "app" / "src" / "lib.rs").write_text("pub mod calc;\n")
    (root / "app" / "src" / "calc" / "mod.rs").write_text("pub struct Total {\n" + "".join(f"    pub f{i}: u8,\n" for i in range(70)) + "}\n\npub fn add(a: i32, t: &Total) -> i32 {\n    a\n}\n")
    return {"app/Cargo.toml", "app/src/lib.rs", "app/src/calc/mod.rs"}


def test_a_rust_signature_has_no_brace_and_a_long_definition_says_how_much_is_cut(tmp_path):
    defs = Definitions(tmp_path, rust_tree(tmp_path), "rust")
    info = defs.describe("demo::calc::add", "")
    assert info.signature == "pub fn add(a: i32, t: &Total) -> i32", f"FILL-rust-header: the signature stops before the body's brace: {info.signature!r}"
    assert info.types == ("Total",), "FILL-rust-header: the types the signature names"
    cut = defs.type_definition("Total")
    assert cut.count("\n") == 61 and cut.startswith("// demo::calc::Total\n") and cut.endswith("// … (12 more lines of Total are not shown)"), f"FILL-cut: a definition longer than the limit says how much is not shown: {cut[-60:]!r}"
    assert defs.related(("Total",) * 1)[1] == (), "FILL-cut"


def test_types_beyond_the_limit_are_named_as_left_out_not_dropped_silently(tmp_path):
    (tmp_path / "m.py").write_text("\n".join(f"class T{i}:\n    x: int\n" for i in range(12)))
    defs = Definitions(tmp_path, {"m.py"}, "python")
    shown, left = defs.related(tuple(f"T{i}" for i in range(12)))
    assert len(shown) == 8 and left == ("T8", "T9", "T10", "T11"), f"FILL-left-out: {shown} {left}"
    ctx = FillContext("c", defs)
    stub = Stub("g1", "n", "answer", "m.f")
    text = fill_messages([stub], "Add `f(x: T0, y: T1, z: T2, a: T3, b: T4, c: T5, d: T6, e: T7, f: T8, g: T9, h: T10, i: T11)`.", ctx)[1]["content"]
    assert "(Types not shown, too many: T8, T9, T10, T11.)" in text, "FILL-left-out: the prompt names the types it leaves out"


ITEMS = """## L1 — A  ·  x

**The request the model reads:**

> first line
> - second `x`

**Goals** (`tests/goals_L1.rs`):
> not the request

### L9a — the slice

> - only line

### L9b — no request here

text only
"""


def test_the_request_is_the_blockquote_under_the_marker_or_straight_under_a_slices_heading_and_a_missing_one_is_an_error():
    from locarness.goalq.requests import request_of
    assert request_of(ITEMS, "L1") == "first line\n- second `x`", "FILL-request: the blockquote under the marker, nothing after the next paragraph"
    assert request_of(ITEMS, "L9a") == "- only line", "FILL-request: a slice's blockquote under its heading"
    for item in ("L9b", "L5"):
        with pytest.raises(ValueError):
            request_of(ITEMS, item)


def test_the_sources_of_one_commit_are_exported_without_vendor_and_target(tmp_path):
    from locarness.goalq.tree import export_sources
    repo = tmp_path / "repo"
    for rel, text in {"app/src/a.rs": "pub fn a() {}\n", "app/Cargo.toml": "[package]\nname='x'\n", "vendor/z/src/z.rs": "fn z() {}\n", "notes.md": "x\n", "tool.py": "x = 1\n"}.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True, capture_output=True)
    git("init", "-q"), git("add", "."), git("commit", "-qm", "x")
    files = export_sources(repo, "HEAD", tmp_path / "out")
    assert files == {"app/src/a.rs", "app/Cargo.toml", "tool.py"}, f"FILL-tree: the sources and the manifests, not vendor or notes: {files}"
    assert (tmp_path / "out" / "app" / "src" / "a.rs").read_text() == "pub fn a() {}\n" and not (tmp_path / "out" / "vendor").exists(), "FILL-tree"


def test_the_largest_rust_project_prompt_fits_the_window_with_the_output_reserve_by_the_repositorys_own_estimate(tmp_path):
    from pathlib import Path

    from locarness.goalq import load
    from locarness.goalq.conventions import conventions
    from locarness.goalq.requests import request_of
    from locarness.goalq.reply import stubs_of
    from locarness.goalq.tree import export_sources
    from spikes.goalq_rust_project import COPY, MAIN, STATES
    if not COPY.exists():
        pytest.skip("the RustProject copy (runs/rust_project-copy) is not on this machine")
    root = Path(__file__).resolve().parents[1]
    doc = (root / "docs" / "RUST_PROJECT_ITEMS.md").read_text()
    project = doc.split("## Conventions (the project's, shown on every step)")[1].split("\n## ")[0]
    sizes = {}
    for item, (start, _accepted) in STATES.items():
        dest = MAIN / "runs" / "d217" / "starts" / start  # on disk, kept between runs (never the RAM-backed /tmp)
        files = export_sources(COPY, start, dest)
        qf = load(root / "tests" / "fixtures" / "goal_questions" / "rust_project" / f"{item}.toml")
        ctx = FillContext(conventions("rust", project), Definitions(dest, files, "rust"))
        sizes[item] = estimate_tokens(fill_messages(stubs_of(qf), request_of(doc, item), ctx))
    largest = max(sizes, key=sizes.get)
    window, reserve = 16384, FillConfig().max_output
    print(f"largest RustProject fill prompt: {largest} {sizes[largest]} tokens (chars / {CHARS_PER_TOKEN}); window {window}, output reserve {reserve}; all: {sizes}")
    assert sizes[largest] + reserve <= window, f"FILL-size: {largest}'s prompt is {sizes[largest]} tokens, the window less the reserve is {window - reserve}"
    assert sizes[largest] > 500, f"FILL-size: the estimate holds the request and the definitions, not a stub of them ({sizes})"


def test_a_question_file_written_as_toml_loads_back_equal_for_the_31_hand_records():
    from pathlib import Path

    from locarness.goalq import load, parse
    from locarness.goalq.dump import dumps
    folder = Path(__file__).parent / "fixtures" / "goal_questions" / "rust_project"
    files = sorted(folder.glob("L*.toml"))
    assert len(files) == 9, "FILL-dump: the nine items' records"
    for path in files:
        qf = load(path)
        again = parse(dumps(qf), qf.item)
        assert again == qf, f"FILL-dump: {path.name} loses something through TOML text"
    q = Question("g1", "n", "answer", "m.f", call='a "quoted"\nline\\', expect=(Expect("x", "1", "one", ""),))
    assert parse(dumps(QuestionFile("I", ("u",), (), (q,)))).questions[0] == q, "FILL-dump: quotes, newlines and backslashes survive"
