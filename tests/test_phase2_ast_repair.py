"""Tests for Phase 2: zero-LLM AST anchor init, god-module outline, F-### bounded repair, and cloud escalation bundle."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from locarness.ast_index import god_module_outline, init_ast_anchors, load_ast_anchors, slice_ast_context
from locarness.config import init_workspace, load_config
from locarness.escalation import write_escalation_bundle
from locarness.repair import (
    build_repair_brief,
    capture_failure,
    check_repair_guardrails,
    promote_regression,
    record_repair_attempt,
    run_slice_repair,
)
from locarness.slice_decisions import log_decision
from locarness.store import Store


def _make_sample_repo(tmp_path: Path) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "math_ops.py").write_text(
        "def add(a: int, b: int) -> int:\n"
        "    return a + b\n\n"
        "def double_add(a: int, b: int) -> int:\n"
        "    return add(a, b) * 2\n"
    )
    (tmp_path / "src" / "god.py").write_text(
        "def helper():\n    return 1\n\n" + "\n".join(f"X_{i} = {i}" for i in range(320)) + "\n"
    )
    (tmp_path / "src" / "lib.rs").write_text(
        "pub fn compute(x: i32) -> i32 {\n"
        "    helper_rs(x) + 1\n"
        "}\n"
        "fn helper_rs(x: i32) -> i32 {\n"
        "    x * 2\n"
        "}\n"
    )
    return tmp_path


def test_zero_llm_ast_init_god_outline_and_1hop_slice(tmp_path: Path):
    ws = _make_sample_repo(tmp_path)
    res = init_ast_anchors(ws, roots=["src"], god_line_threshold=300)
    assert res["ok"] is True
    assert res["files_indexed"] == 3
    assert res["symbols_indexed"] >= 5
    assert any(o["file"] == "src/god.py" for o in res["oversized_files"])

    loaded = load_ast_anchors(ws)
    assert loaded is not None
    assert "sym:src/math_ops.py:add" in {s["anchor"] for s in loaded["symbols"]}
    assert "sym:src/lib.rs:compute" in {s["anchor"] for s in loaded["symbols"]}

    outline = god_module_outline(ws, "src/god.py", threshold_lines=300)
    assert outline is not None and "oversized > 300" in outline and "helper" in outline, "AST-init: oversized file must return outline"
    assert god_module_outline(ws, "src/math_ops.py", threshold_lines=300) is None

    sliced = slice_ast_context(ws, ["sym:src/math_ops.py:add"], hops=1)
    assert sliced["anchors"] == ["sym:src/math_ops.py:add"]
    assert any("def add" in s["code"] for s in sliced["snippets"])
    assert any("double_add" in c for c in sliced["callers_1hop"])


def test_failure_capture_hard_retry_cap_and_immutable_contract(tmp_path: Path):
    ws = _make_sample_repo(tmp_path)
    init_ast_anchors(ws, roots=["src"])
    Store(load_config(ws).db_path).close()
    dec = log_decision(ws, title="Add must stay pure", body="Never mutate inputs", topic="math", touches=["file:src/math_ops.py"])

    rec = capture_failure(
        ws,
        slice_title="Fix add",
        touched_files=["src/math_ops.py"],
        verification_cmd="python3 -m unittest tests/test_math.py",
        test_output="FAIL: test_add_zero\nAssertionError: 1 != 0\n",
        edge_case="add(0, 0) returned 1",
        max_retries=5,  # must clamp to MAX_REPAIR_RETRIES = 2
        model_info={"model": "qwen3.8-27b", "quant": "Q2_K_XL"},
    )
    assert rec["id"] == "F-001"
    assert rec["max_retries"] == 2
    assert dec["id"] in rec["violated_decisions"]

    # Guardrail 2: mutating the verification command must be refused
    ok_mut, reason_mut = check_repair_guardrails(rec, verification_cmd="true")
    assert ok_mut is False and "immutable" in reason_mut, "REPAIR-immutable: mutated verification gate must be refused"

    # Guardrail 1: hard cap at 2 retries
    rec = record_repair_attempt(ws, "F-001", diff="- return a+b+1\n+ return a+b", error_output="AssertionError: still failing", passed=False)
    rec = record_repair_attempt(ws, "F-001", diff="- return a+b\n+ return 0", error_output="AssertionError: broke add(1,2)", passed=False)
    assert rec["status"] == "cap_reached"
    ok_cap, _ = check_repair_guardrails(rec)
    assert ok_cap is False, "REPAIR-cap: hard retry cap must refuse further attempts"
    with pytest.raises(RuntimeError, match="retry cap"):
        record_repair_attempt(ws, "F-001", diff="", error_output="", passed=False)

    brief = build_repair_brief(ws, rec)
    assert "SCOPED REPAIR FOR F-001" in brief and "def add" in brief

    # Escalation bundle contains all 6 required sections
    esc = write_escalation_bundle(ws, "F-001")
    assert esc["ok"] is True
    md = Path(esc["bundle_path"]).read_text()
    assert "qwen3.8-27b" in md and "Q2_K_XL" in md, "ESCALATE-bundle: bundle must contain model and quant metadata"
    assert dec["id"] in md
    assert "1-Hop Caller Signatures" in md and "double_add" in md
    assert "Rejected Attempt 1" in md and "Rejected Attempt 2" in md
    assert rec["contract_hash"] in md
    assert "Strict Output Format Instruction" in md


def test_repair_promotion_creates_permanent_regression_and_decision(tmp_path: Path):
    ws = _make_sample_repo(tmp_path)
    init_ast_anchors(ws, roots=["src"])
    Store(load_config(ws).db_path).close()

    rec = capture_failure(
        ws,
        slice_title="Fix add",
        touched_files=["src/math_ops.py"],
        verification_cmd="python3 -m unittest tests/test_math.py",
        test_output="FAIL: test_add_neg\nAssertionError: 0 != -2\n",
        edge_case="add(-1, -1) == -2",
    )
    try:
        promote_regression(ws, rec["id"], root_cause="unrepaired")
    except RuntimeError as e:
        assert "before promotion" in str(e)
    else:
        raise AssertionError("REPAIR-promote: unrepaired failure must not be promoted")

    record_repair_attempt(ws, rec["id"], diff="+ return a + b", error_output="OK", passed=True)
    promo = promote_regression(ws, rec["id"], root_cause="clamped negative sum to 0")
    assert promo["ok"] is True
    assert promo["decision_id"].startswith("D-")
    assert (ws / promo["regression_test"]).is_file()


def test_run_slice_repair_promotes_on_pass_and_escalates_on_cap(tmp_path: Path):
    ws = _make_sample_repo(tmp_path)
    init_ast_anchors(ws, roots=["src"])
    init_workspace(ws)
    store = Store(load_config(ws).db_path)
    store.add_domain("slice", "Sliced tasks", kind="code")
    try:
        rc = SimpleNamespace(context_tokens=16384, budget=12)
        s = {"title": "Fix add", "write_roots": ["src/math_ops.py"], "accept_cmd": "pytest -q"}
        failed = SimpleNamespace(end_reason="blocked", last_test="AssertionError: 1 != 0", report={})

        # Case 1: repair passes on try 1 -> promoted
        ok_out = SimpleNamespace(end_reason="accepted", last_test="1 passed", report={}, steps=3, files_changed=["src/math_ops.py"], commit_sha="abc")
        res1 = run_slice_repair(ws, store, None, rc, s, failed, "qwen-27b", run_fn=lambda *a, **k: ok_out, escalate_fn=write_escalation_bundle, max_retries=2)
        assert res1["repaired"] is True and res1["promotion"]["ok"] is True

        # Case 2: repair fails both tries -> escalated
        res2 = run_slice_repair(ws, store, None, rc, s, failed, "qwen-27b", run_fn=lambda *a, **k: failed, escalate_fn=write_escalation_bundle, max_retries=2)
        assert res2["repaired"] is False and Path(res2["escalation"]["bundle_path"]).is_file()
    finally:
        store.close()


def test_edge_audit_classifies_harness_error_vs_real_assertion(tmp_path: Path):
    from locarness.edge_audit import classify_edge_result, run_edge_audit
    from locarness.sandbox import CmdResult

    assert classify_edge_result(0, "OK") == "pass"
    assert classify_edge_result(1, "ERROR: test_x\nImportError: No module named foo") == "harness_error", "EDGE-audit-guard: setup/import error must not trigger false repair"
    assert classify_edge_result(1, "FAIL: test_self_copy\nAssertionError: 0 != 8") == "assertion_fail"

    ws = _make_sample_repo(tmp_path)
    fake_model = SimpleNamespace(complete=lambda *a, **k: SimpleNamespace(
        text='{"imports": "from src.math_ops import add", "cases": [{"kind": "determinism", "name": "det_add", "setup": "pass", "call": "add(1, 2)"}]}',
        data=None,
    ))
    out = run_edge_audit(
        ws, fake_model, "add numbers", ["src"], "pytest",
        runner=lambda c, w, t: CmdResult(1, "FAIL: test_zero\nAssertionError: 1 != 0", 0.1, False),
    )
    assert out["status"] == "failed" and "_edge_audit_tests.py" in out["verify_cmd"]


def test_adapt_repair_config_switches_reply_form_and_numbered_parts():
    from locarness.repair import adapt_repair_config
    from locarness.run_types import RunConfig

    rc = RunConfig(write_roots=["sheet"])
    adapted, notes = adapt_repair_config(
        rc,
        [
            "not applied: sheet/sheet.py would not parse: invalid syntax at line 1, column 1: <2367 chars>",
            "`old` occurs 0 times in sheet/sheet.py",
        ],
    )
    assert adapted.reply_form == "template" and adapted.repair_turns == 1, "REPAIR-adapt: JSON newline corruption must switch repair pass to reply_form=template"
    assert adapted.numbered_parts is True and "reply_form=template" in notes and "numbered_parts=True" in notes


def test_loop_collapse_detection_and_checkpoint_resume(tmp_path):
    import subprocess
    from locarness.repair import adapt_repair_config
    from locarness.repair_adapt import build_checkpoint_resume_note, detect_loop_collapse
    from locarness.run_types import RunConfig

    # 1. No-op edit loop detection + config adaptation
    noop_results = [
        "nothing changed: `new` is the same as `old`.",
        "nothing changed: `new` is the same as `old`.",
    ]
    loop = detect_loop_collapse([], noop_results)
    assert loop["detected"] and loop["kind"] == "noop_edit", "REPAIR-loop-collapse: must detect repeated no-op edit loops"
    adapted, notes = adapt_repair_config(RunConfig(write_roots=["src"]), noop_results)
    assert "loop_collapse:noop_edit" in notes and adapted.numbered_parts is True

    # 2. Checkpoint-resume preserves dirty git diff in fresh context
    ws = _make_sample_repo(tmp_path)
    subprocess.run(["git", "-C", str(ws), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(ws), "config", "user.email", "t@t.local"], check=True)
    subprocess.run(["git", "-C", str(ws), "config", "user.name", "t"], check=True)
    subprocess.run(["git", "-C", str(ws), "add", "."], check=True)
    subprocess.run(["git", "-C", str(ws), "commit", "-q", "-m", "init"], check=True)
    (ws / "src" / "math_ops.py").write_text("def add(a, b):\n    return a + b + 1\n")
    note = build_checkpoint_resume_note(ws, loop)
    assert "Checkpoint Resume" in note and "+    return a + b + 1" in note

    # 3. Read-only repetition loop detection (works with both dict and sqlite3.Row)
    import sqlite3
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE t (action TEXT, call TEXT)")
    for _ in range(4):
        con.execute("INSERT INTO t VALUES ('read_file', '{\"path\": \"src/math_ops.py\"}')")
    read_rows = con.execute("SELECT action, call FROM t").fetchall()
    ro_loop = detect_loop_collapse(read_rows, ["ok"] * 4)
    assert ro_loop["detected"] and ro_loop["kind"] == "read_only"
    ro_note = build_checkpoint_resume_note(tmp_path / "clean_non_git", ro_loop)
    assert "Loop Recovery" in ro_note



def test_build_repair_brief_preserves_original_goal(tmp_path):
    from locarness.repair import build_repair_brief

    rec = {
        "id": "F-099",
        "slice_title": "Wave 20 (0x08008016)",
        "edge_case": "Wave 20",
        "verification_cmd": "make test",
        "violated_decisions": ["D-001"],
        "assertion_diff": "exit 2",
        "anchors": ["file:src/wave_020.c"],
        "touched_files": ["src/wave_020.c"],
    }
    brief = build_repair_brief(tmp_path, rec, original_goal="Implement fn_08008016 using gba_read32.")
    assert "Original slice specification" in brief
    assert "Implement fn_08008016 using gba_read32." in brief


def test_prompt_builder_calibrate_tightens_on_dense_code():
    from locarness.run_prompt import CHARS_PER_TOKEN, PromptBuilder

    pb = object.__new__(PromptBuilder)
    pb.chars_per_token = CHARS_PER_TOKEN
    msgs = [{"role": "user", "content": "0x080094b8 " * 500}]  # 5500 chars
    # Simulate dense tokenizer: 5500 chars -> 2500 tokens (2.2 chars/token)
    pb.calibrate(msgs, 2500)
    assert pb.chars_per_token < 2.2
    assert pb.chars_per_token >= 1.6
    # Never loosens back above previous calibrated value
    prev = pb.chars_per_token
    pb.calibrate(msgs, 1000)
    assert pb.chars_per_token == prev



def test_prompt_builder_dedupes_latest_read_file_on_overflow():
    from types import SimpleNamespace
    from locarness.run_prompt import PromptBuilder
    from locarness.run_types import StepView

    pb = object.__new__(PromptBuilder)
    pb.view = SimpleNamespace(
        collapse=lambda s, latest: None,
        shown_above=lambda: {"include/recomp.h"},
    )
    step = StepView(1, "check header", "read_file", {"path": "include/recomp.h"}, "X" * 9000)
    normal = pb.history([step], collapse_before=1, latest_clip=None)
    assert "X" * 100 in normal
    trimmed = pb.history([step], collapse_before=1, latest_clip=1200)
    assert "already shown in Current files" in trimmed
    assert len(trimmed) < 400



def test_preflight_check_structured_output():
    from types import SimpleNamespace
    from locarness.preflight import check_structured_output

    good = SimpleNamespace(complete=lambda *a, **k: SimpleNamespace(text='{"note": "ok", "pattern": "^[A-Z]+\\\\d+$"}'))
    ok, msg = check_structured_output(good)
    assert ok and msg == "ok"

    bad_json = SimpleNamespace(complete=lambda *a, **k: SimpleNamespace(text='{"note": "ok", "pattern": "^[A-Z]+\\d+$"'))
    ok2, msg2 = check_structured_output(bad_json)
    assert not ok2 and "PRE-2" in msg2

    gibberish = SimpleNamespace(complete=lambda *a, **k: SimpleNamespace(text="Smarty工程技术"))
    ok3, msg3 = check_structured_output(gibberish)
    assert not ok3 and "PRE-2" in msg3


def test_escalation_bundle_includes_c_snapshot_goal_and_compiler_errors(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "wave_056.c").write_text("void fn_08008016(void) {\n    while (true) {}\n}\n")
    init_workspace(tmp_path)
    Store(load_config(tmp_path).db_path).close()

    rec = capture_failure(
        tmp_path,
        slice_title="Wave 56 (0x08008016)",
        touched_files=["src/wave_056.c"],
        verification_cmd="make test",
        test_output="src/wave_056.c:2:12: error: 'true' undeclared\nmake: *** [Makefile:12: build/wave_056.o] Error 1\n",
        original_goal="Translate FUN_08008016 into src/wave_056.c without stdbool.h.",
    )
    assert "src/wave_056.c" in rec["file_snapshots"]
    assert "error: 'true' undeclared" in rec["assertion_diff"]

    # Even if workspace file is later rolled back/deleted, bundle still includes the snapshot!
    (tmp_path / "src" / "wave_056.c").unlink()
    esc = write_escalation_bundle(tmp_path, rec["id"])
    md = Path(esc["bundle_path"]).read_text()
    assert "while (true) {}" in md
    assert "Translate FUN_08008016" in md
    assert "error: 'true' undeclared" in md


def test_escalation_apply_patches_and_write_roots_guard(tmp_path: Path):
    from locarness.escalation_apply import apply_escalation_reply, parse_escalation_reply
    from locarness.sandbox import CmdResult

    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "wave_056.c").write_text("void fn_08008016(void) {\n    while (true) { break; }\n}\n")
    (tmp_path / "include").mkdir()
    (tmp_path / "include" / "gba_types.h").write_text("typedef _Bool bool;\n")
    init_workspace(tmp_path)
    Store(load_config(tmp_path).db_path).close()

    rec = capture_failure(
        tmp_path,
        slice_title="Wave 56",
        touched_files=["src/wave_056.c"],
        verification_cmd="make test",
        test_output="src/wave_056.c:2:12: error: 'true' undeclared\n",
    )
    # Simulate rollback deleting the draft
    (tmp_path / "src" / "wave_056.c").unlink()

    reply = '''```json
    {
      "anchors": ["sym:fn_08008016"],
      "root_cause": "true is undeclared without stdbool.h",
      "advice_for_local_llm": "Replace true with 1.",
      "patches": [
        {"file": "include/gba_types.h", "old": "typedef _Bool bool;", "new": "// hacked"},
        {"file": "src/wave_056.c", "old": "while (true)", "new": "while (1)"}
      ]
    }
    ```'''
    parsed = parse_escalation_reply(reply)
    assert parsed["format"] == "json" and len(parsed["patches"]) == 2

    res = apply_escalation_reply(
        tmp_path, rec["id"], reply,
        verify_fn=lambda cmd, root: CmdResult(0, "SMOKE OK", 0.1, False),
    )
    assert res["ok"] is True and res["stage"] == "patches"
    assert res["restored"] == ["src/wave_056.c"]
    assert len(res["patch_report"]["refused"]) == 1  # include/gba_types.h refused!
    assert "typedef _Bool bool;" in (tmp_path / "include" / "gba_types.h").read_text()
    assert "while (1)" in (tmp_path / "src" / "wave_056.c").read_text()


def test_escalation_apply_advice_only_restores_draft_and_runs_local(tmp_path: Path):
    from locarness.escalation_apply import apply_escalation_reply

    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "wave_056.c").write_text("void fn_08008016(void) {\n    while (true) { break; }\n}\n")
    init_workspace(tmp_path)
    Store(load_config(tmp_path).db_path).close()
    rec = capture_failure(
        tmp_path,
        slice_title="Wave 56",
        touched_files=["src/wave_056.c"],
        verification_cmd="make test",
        test_output="src/wave_056.c:2:12: error: 'true' undeclared\n",
    )
    (tmp_path / "src" / "wave_056.c").unlink()

    captured_brief = {}
    def fake_local(brief, r):
        captured_brief["text"] = brief
        assert (tmp_path / "src" / "wave_056.c").is_file()  # draft restored before local runs!
        return SimpleNamespace(end_reason="accepted", steps=2)

    reply = '{"root_cause": "true undeclared", "advice_for_local_llm": "Use 1 instead of true.", "patches": []}'
    res = apply_escalation_reply(tmp_path, rec["id"], reply, run_local_fn=fake_local)
    assert res["ok"] is True and res["stage"] == "local_advised"
    assert "Use 1 instead of true." in captured_brief["text"]
    assert "SURGICAL EDIT RULE" in captured_brief["text"]


def test_cli_escalate_list_show_apply(tmp_path: Path, monkeypatch, capsys):
    from locarness.cli import main

    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(tmp_path))
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int f(void) { return x; }\n")
    init_workspace(tmp_path)
    Store(load_config(tmp_path).db_path).close()
    capture_failure(tmp_path, slice_title="Fix f", touched_files=["src/a.c"], verification_cmd="true", test_output="src/a.c:1: error: 'x' undeclared")

    assert main(["escalate", "list"]) == 0
    assert "F-001" in capsys.readouterr().out

    assert main(["escalate", "show", "F-001"]) == 0
    assert "Cloud Escalation Bundle" in capsys.readouterr().out

    rc = main(["escalate", "apply", "F-001", "--text", "Replace x with 0.", "--no-local"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "Replace x with 0." in out and "SURGICAL EDIT RULE" in out


def test_forbid_large_rewrite_lines_blocks_full_overwrite_and_allows_replace(tmp_path: Path):
    from locarness.run_actions import RunActions
    from locarness.run_types import RunConfig

    (tmp_path / "src").mkdir()
    big = tmp_path / "src" / "big.c"
    big.write_text("\n".join(f"int x_{i} = {i};" for i in range(100)) + "\n")

    dummy = RunActions()
    dummy.ws = tmp_path.resolve()
    dummy.write_roots = ["src"]
    dummy.cfg = RunConfig(write_roots=["src"], forbid_large_rewrite_lines=80)
    dummy.hooks = SimpleNamespace(refusal=lambda *a, **k: None)
    res, end = dummy._edit("write_file", {"path": "src/big.c", "content": "int y = 0;\n"}, "step-1")
    assert end is None and "not applied:" in res and "use `read_part`" in res
    assert "int x_99 = 99;" in big.read_text()


def test_bounded_grep_action_finds_symbols_and_caps_hits(tmp_path: Path):
    from locarness.run_actions import RunActions
    from locarness.run_types import RunConfig

    (tmp_path / "include" / "waves").mkdir(parents=True)
    (tmp_path / "include" / "waves" / "wave_300.h").write_text("void fn_080000c0(void);\n")
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "ignored.c").write_text("void fn_080000c0(void);\n")

    dummy = RunActions()
    dummy.ws = tmp_path.resolve()
    dummy.write_roots = ["."]
    dummy.cfg = RunConfig(write_roots=["."], enable_grep=True)
    out = dummy._grep("fn_080000c0", "include")
    assert "include/waves/wave_300.h:1: void fn_080000c0(void);" in out
    assert "build/ignored.c" not in out
