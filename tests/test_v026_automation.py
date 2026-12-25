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
