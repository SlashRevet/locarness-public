"""Unit tests for v0.2.6 automation & safety features (#12, #15, #17, #18)."""
from __future__ import annotations

from pathlib import Path

from locarness.editcheck import UNDEFINED_NAME, undefined_names
from locarness.scope_heal import detect_scope_block, estimate_preflight_split, normalize_write_roots
from locarness.triage import classify_failure
from locarness.wave_escalation import render_wave_escalation_md, write_wave_escalation
from locarness.workspace import restore_workspace, snapshot_workspace


def test_protected_tests_proof_never_widened_or_kept(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int f(void) { return 1; }\n", encoding="utf-8")
    (tmp_path / "tests_proof").mkdir()
    (tmp_path / "tests_proof" / "verify_real_boot.py").write_text("assert True\n", encoding="utf-8")

    roots = normalize_write_roots(
        tmp_path,
        ["src/a.c", "tests_proof/verify_real_boot.py"],
        accept_cmd="python3 tests_proof/verify_real_boot.py",
    )
    assert roots == ["src/a.c"]

    steps = [
        {"action": "read_file", "call": '{"path": "tests_proof/verify_real_boot.py"}', "result": "assert True"},
        {"action": "read_file", "call": '{"path": "tests_proof/verify_real_boot.py"}', "result": "assert True"},
        {"action": "replace", "call": "{}", "result": "only files under src/a.c may be changed, not 'tests_proof/verify_real_boot.py'"},
    ]
    assert detect_scope_block(steps, ["src/a.c"]) == []


def test_preflight_split_estimator(tmp_path: Path):
    small = tmp_path / "small.c"
    small.write_text("int x = 1;\n", encoding="utf-8")
    flag, _ = estimate_preflight_split(tmp_path, "fix bug", ["small.c"], context_tokens=32768)
    assert not flag

    flag, reason = estimate_preflight_split(
        tmp_path, "implement 5 funcs", ["small.c"], context_tokens=32768,
        required_symbols=["f1", "f2", "f3", "f4"],
    )
    assert flag and "4" in reason

    big = tmp_path / "big.c"
    big.write_text("int x = 1;\n" * 450, encoding="utf-8")
    flag, reason = estimate_preflight_split(tmp_path, "x" * 1300, ["big.c"], context_tokens=32768)
    assert flag and "450" in reason


def test_triage_complete_edit_guard_blocks_autosplit(tmp_path: Path):
    steps = [
        {"action": "read_part", "result": "lines 1-20 of src/boot.c:\nvoid gba_run_frame() {}"},
        {"action": "replace", "result": "replaced in src/boot.c"},
        {"action": "run_tests", "result": "exit 1\ntest_integration: PASSED\nFAIL: frame is blank (got colors=1)"},
    ]
    tri = classify_failure(tmp_path, "budget", steps, write_roots=["src/boot.c"])
    assert tri.kind == "edited_and_failed_gate"
    assert tri.action == "escalate"

    # Compile error after edit should STILL allow autosplit (not edited_and_failed_gate)
    compile_fail = [
        {"action": "replace", "result": "replaced in src/boot.c"},
        {"action": "run_tests", "result": "exit 2\nsrc/boot.c:12:5: error: expected ';'"},
    ]
    tri2 = classify_failure(tmp_path, "budget", compile_fail, write_roots=["src/boot.c"])
    assert tri2.kind == "too_big"
    assert tri2.action == "autosplit"

    # Final-step edit after an earlier runtime crash (segfault) must STILL route to escalate
    crash_then_edit = [
        {"action": "replace", "result": "replaced in src/bios.c"},
        {"action": "run_tests", "result": "exit 2\nmake: *** [Makefile:18: test_integration] Speicherzugriffsfehler"},
        {"action": "replace", "result": "replaced in src/bios.c"},
    ]
    tri3 = classify_failure(tmp_path, "budget", crash_then_edit, write_roots=["src/bios.c"])
    assert tri3.kind == "edited_and_failed_gate"
    assert tri3.action == "escalate"


def test_workspace_snapshot_and_restore(tmp_path: Path):
    (tmp_path / "src").mkdir()
    orig = tmp_path / "src" / "cpu.c"
    orig.write_text("int ok = 1;\n", encoding="utf-8")
    snap = snapshot_workspace(tmp_path)

    # Simulate broken failed headless run modifying orig and creating stray file
    orig.write_text("int broken = 0;\n", encoding="utf-8")
    stray = tmp_path / "src" / "stray_helper.h"
    stray.write_text("#define STRAY 1\n", encoding="utf-8")

    reverted = restore_workspace(tmp_path, snap)
    assert orig.read_text(encoding="utf-8") == "int ok = 1;\n"
    assert not stray.exists()
    assert "restored:src/cpu.c" in reverted
    assert "deleted:src/stray_helper.h" in reverted


def test_wave_escalation_report_fact_vs_inference(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "demo.py").write_text("def hello():\n    return 42\n", encoding="utf-8")
    md = render_wave_escalation_md(
        tmp_path,
        accept_cmd="python3 -c 'import sys; print(\"FAIL: colors=1\"); sys.exit(1)'",
        diag_cmd="python3 -c 'print(\"DIAG: PC=080099EA VRAM=0\")'",
        write_roots=["src/demo.py"],
        protected=[".git", ".locarness", "tests_proof"],
    )
    assert "Observed Facts" in md
    assert "Inferred Causes" in md
    assert "FAIL: colors=1" in md
    assert "DIAG: PC=080099EA VRAM=0" in md
    assert "src/demo.py" in md
    assert "tests_proof" in md

    res = write_wave_escalation(tmp_path, write_roots=["src/demo.py"])
    assert res["ok"] and Path(res["bundle_path"]).is_file()


def test_undefined_names_catches_missing_import_without_annotation_fp():
    before = "from __future__ import annotations\ndef f(x: SomeType) -> int:\n    return 1\n"
    after = "from __future__ import annotations\ndef f(x: SomeType) -> int:\n    return Ref(x) + cells_in(x)\n"
    hints = undefined_names(before, after, "sheet/evaluate.py")
    assert [h.code for h in hints] == [UNDEFINED_NAME, UNDEFINED_NAME]
    assert "Ref" in hints[0].text and "cells_in" in hints[1].text
    assert all("SomeType" not in h.text for h in hints)


def test_to_plan_autosplits_once_at_depth0_and_stops_at_depth1(tmp_path: Path):
    steps = [{"action": "read_file", "result": "def f(): pass"}, {"action": "to_plan", "result": "handed back to planning"}]
    t0 = classify_failure(tmp_path, "to_plan", steps, write_roots=["sheet"], depth=0, max_depth=2)
    assert t0.action == "autosplit"
    t1 = classify_failure(tmp_path, "to_plan", steps, write_roots=["sheet"], depth=1, max_depth=2)
    assert t1.action == "stop_missing_ref"


def test_headless_autodiscovers_docs_refs_and_honors_opt_out(tmp_path: Path):
    import argparse
    from locarness.cli_headless import _build_headless_config

    (tmp_path / "docs" / "refs").mkdir(parents=True)
    (tmp_path / "docs" / "refs" / "spec.md").write_text("# Spec\n", encoding="utf-8")
    ns = argparse.Namespace(
        write_roots=".", ref_roots="", no_ref_roots=False, protected="",
        accept="true", context=32768, max_output=4096, local_exec=True, no_find_symbol=False,
    )
    _, ref_roots, rc = _build_headless_config(ns, tmp_path)
    assert ref_roots == ["docs/refs"] and rc.ref_roots == ["docs/refs"] and rc.enable_find_symbol is True
    assert "docs/refs" in rc.protected
    ns.no_ref_roots = True
    ns.no_find_symbol = True
    _, ref_roots2, rc2 = _build_headless_config(ns, tmp_path)
    assert ref_roots2 == [] and rc2.enable_find_symbol is False


def test_micro_cot_fires_selectively_on_failures_and_pre_edit_only():
    from types import SimpleNamespace
    from locarness.triage import micro_cot_notice

    s = lambda a, r: SimpleNamespace(action=a, result=r)
    assert micro_cot_notice([]) is None
    assert micro_cot_notice([s("read_file", "ok")]) is None
    assert micro_cot_notice([s("read_file", "ok"), s("read_part", "ok")]) is not None
    assert micro_cot_notice([s("read_file", "ok"), s("replace", "replaced in a.py")]) is None
    assert micro_cot_notice([s("run_tests", "3 passed")]) is None
    assert micro_cot_notice([s("run_tests", "FAILED test_x - AssertionError")]) is not None
    assert micro_cot_notice([s("replace", "replaced in a.py\nHINT [UNDEFINED_NAME]: Ref")]) is not None


def test_build_sub_accept_cmd_skips_test_symbols_when_tests_protected(tmp_path: Path):
    from locarness.autosplit import build_sub_accept_cmd

    (tmp_path / "sheet").mkdir()
    cmd = build_sub_accept_cmd(tmp_path, "python3 -m compileall -q sheet", ["sheet"], ["Range", "test_tokenizer_basic", "TokenizeFormulaText"], protected=["tests"], source_goal="Add Range AST node")
    assert "Range" in cmd and "test_tokenizer_basic" not in cmd and "TokenizeFormulaText" not in cmd


def test_apply_edit_unique_whitespace_and_single_line_indent_fallback():
    from locarness.editcheck import apply_edit

    before = "def f():\n    x = 1   \n    return x\n"
    after, msg = apply_edit("replace", {"path": "a.py", "old": "    x = 1\n    return x", "new": "    x = 2\n    return x"}, before)
    assert after is not None and "x = 2" in after and "auto-aligned" in msg
    after2, msg2 = apply_edit("replace", {"path": "a.py", "old": "        x = 1", "new": "        x = 9"}, before)
    assert after2 is not None and "    x = 9\n" in after2 and "auto-aligned" in msg2


def test_classify_edge_result_distinguishes_impl_crash_from_test_setup_error():
    from locarness.edge_audit import classify_edge_result

    impl_tb = 'ERROR: test_x\nTraceback:\n  File "test_edge_audit.py", line 8\n  File "/ws/sheet/sheet.py", line 42\nRecursionError: max depth'
    test_tb = 'ERROR: test_x\nTraceback:\n  File "test_edge_audit.py", line 4\nImportError: cannot import name foo'
    assert classify_edge_result(1, impl_tb) == "impl_crash"
    assert classify_edge_result(1, test_tb) == "harness_error"


def test_dead_ends_notice_and_same_all_escalation():
    from locarness.attempts import escalation
    from locarness.triage import dead_ends_notice

    rows = [
        {"action": "replace", "result": "replaced in sheet/tokens.py"},
        {"action": "write_file", "result": "nothing changed: `new` is the same as `old`"},
        {"action": "run_tests", "result": "exit 1\n- FAIL test_g3_concat_precedence: #VALUE! != '33'"},
    ]
    note = dead_ends_notice(rows, "budget")
    assert "sheet/tokens.py" in note and "no-op resend" in note and "test_g3_concat_precedence" in note
    esc = escalation("same_all")
    assert "budget" in esc.restart_on and "blocked" in esc.restart_on and esc.later is None


def test_run_actions_test_exit_124_skips_hook_checks_and_emits_timeout_hint():
    from types import SimpleNamespace
    from locarness.run_actions import RunActions

    calls = []
    class Dummy(RunActions):
        accept = "python3 -m unittest"
        steps = []
        edits_since_test = 1
        last_test = ""
        history = SimpleNamespace(previous=lambda: None, record=lambda *a: None)
        lang = SimpleNamespace(digest=lambda c, o, *a, **k: f"exit {c}", failure_ids=lambda o: [], failure_lines=lambda o: [])
        hooks = SimpleNamespace(checks=lambda *a, **k: [SimpleNamespace(cmd="proofs", label="proofs")])
        def _run_cmd(self, cmd, label, sid):
            calls.append(cmd)
            return 124, "timed out"
        def _state(self):
            return "s"

    code, text = Dummy()._test(None)
    assert code == 124 and calls == ["python3 -m unittest"] and "TIMEOUT (exit 124)" in text


def test_local_self_rescue_diagnosis_reads_bundle_and_returns_compact_diagnosis(tmp_path: Path):
    from types import SimpleNamespace
    from locarness.escalation import local_self_rescue_diagnosis

    bundle = tmp_path / "escalation_F-001.md"
    bundle.write_text("# Failure\n_check rejects str before _arith\n", encoding="utf-8")
    fake = SimpleNamespace(complete=lambda msgs, **kw: SimpleNamespace(text="- sheet/evaluate.py:51: _check rejects str before &"))
    out = local_self_rescue_diagnosis(fake, {"bundle_path": str(bundle)})
    assert "sheet/evaluate.py:51" in out
