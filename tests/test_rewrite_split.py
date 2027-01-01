"""Tests for Item #28: Deterministic large-rewrite detection, section maps, and chunked auto-split."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from locarness.fake import ScriptedModel
from locarness.llm import Completion
from locarness.rewrite_split import (
    build_deterministic_split,
    cutoff_result_message,
    detect_large_rewrite,
    detect_write_cutoff,
    file_section_map,
    large_rewrite_refusal,
)
from locarness.run import run_item
from locarness.run_types import RunConfig, StepView
from locarness.store import Store
from locarness.triage import classify_failure, progress_budget_extension


def test_file_section_map_python_scheme_and_plain_fallback() -> None:
    py_src = "def alpha():\n    return 1\n\nclass Beta:\n    def run(self):\n        return 2\n"
    py_map = file_section_map("pkg/mod.py", py_src)
    assert "alpha (L1-L2)" in py_map and "Beta (L4-L6)" in py_map and "Beta.run (L5-L6)" in py_map

    scm_src = (
        "; evaluator\n"
        "(define (eval-expr env expr)\n"
        "  (if (pair? expr)\n"
        "      (apply-fn env expr)\n"
        "      expr))\n\n"
        "(define (apply-fn env expr)\n"
        "  expr)\n"
    )
    scm_map = file_section_map("/app/eval.scm", scm_src)
    assert "eval-expr (L2-L5)" in scm_map and "apply-fn (L7-L8)" in scm_map

    plain = "\n".join(f"row {i}" for i in range(1, 201))
    plain_map = file_section_map("data.txt", plain)
    assert "section_1 (L1-L80)" in plain_map and "section_3 (L161-L200)" in plain_map


def test_detect_write_cutoff_and_message() -> None:
    partial = '{"note": "writing evaluator", "call": {"action": "c_write", "args": {"path": "/app/eval.scm", "content": "(define...'
    is_w, path = detect_write_cutoff(partial)
    assert is_w is True and path == "/app/eval.scm"
    msg, flagged = cutoff_result_message(partial)
    assert flagged is True
    assert "LARGE-WRITE CUTOFF" in msg and "/app/eval.scm" in msg

    normal_msg, normal_flag = cutoff_result_message('{"note": "still thinking about algorithm')
    assert normal_flag is False and "keep the next answer short" in normal_msg


def test_detect_large_rewrite_all_three_classes_and_triage(tmp_path: Path) -> None:
    # 1. Write cutoff
    cut_rows = [
        {"action": "", "result": "LARGE-WRITE CUTOFF on `/app/eval.scm`: ...", "output": '{"action": "c_write", "args": {"path": "/app/eval.scm"}}', "call": ""},
    ]
    sig_cut = detect_large_rewrite(cut_rows)
    assert sig_cut is not None and sig_cut.kind == "write_cutoff" and "/app/eval.scm" in sig_cut.paths
    tri_cut = classify_failure(tmp_path, "error", cut_rows, write_roots=["."], depth=0, max_depth=2)
    assert tri_cut.kind == "large_rewrite" and tri_cut.action == "autosplit"

    # 2. Repeated large-rewrite refusal (schemelike pattern)
    ref_call = json.dumps({"note": "", "call": {"action": "c_write", "args": {"path": "/app/eval.scm", "content": "..."}}})
    ref_rows = [
        {"action": "c_write", "result": "not applied: `/app/eval.scm` already exists (506 lines). Do NOT rewrite large files...", "call": ref_call, "output": ""},
        {"action": "c_write", "result": "not applied: `/app/eval.scm` already exists (506 lines). Do NOT rewrite large files...", "call": ref_call, "output": ""},
    ]
    sig_ref = detect_large_rewrite(ref_rows)
    assert sig_ref is not None and sig_ref.kind == "large_rewrite_refused" and sig_ref.count == 2
    subs_ref = build_deterministic_split("Fix eval.scm", sig_ref, file_maps={"/app/eval.scm": "eval-expr (L2-L5)"})
    assert len(subs_ref) == 2 and subs_ref[0]["preserve_workspace"] is True and "eval-expr (L2-L5)" in subs_ref[0]["goal"]

    # 3. Untested full-file write thrash (regex-chess pattern)
    thrash_rows = [
        StepView(1, "", "c_write", {"path": "/app/gen1.py", "content": "a"}, "wrote /app/gen1.py (100 lines)"),
        StepView(2, "", "c_write", {"path": "/app/gen2.py", "content": "b"}, "wrote /app/gen2.py (110 lines)"),
        StepView(3, "", "c_write", {"path": "/app/gen3.py", "content": "c"}, "wrote /app/gen3.py (120 lines)"),
    ]
    sig_thr = detect_large_rewrite(thrash_rows)
    assert sig_thr is not None and sig_thr.kind == "write_thrash" and sig_thr.count == 3
    subs_thr = build_deterministic_split("Build regex chess", sig_thr)
    assert len(subs_thr) == 2 and subs_thr[0]["preserve_workspace"] is False

    # Normal write -> test -> write -> test does NOT trigger write_thrash
    healthy = [
        StepView(1, "", "c_write", {"path": "/app/a.py", "content": "a"}, "wrote /app/a.py"),
        StepView(2, "", "run_python", {"script": "/app/a.py"}, "exit 0\nok"),
        StepView(3, "", "c_write", {"path": "/app/a.py", "content": "b"}, "wrote /app/a.py"),
        StepView(4, "", "run_python", {"script": "/app/a.py"}, "exit 0\nok"),
    ]
    assert detect_large_rewrite(healthy) is None


def test_run_records_large_write_cutoff_and_section_map_refusal(tmp_path: Path) -> None:
    src = "\n".join(f"def fn_{i}():\n    return {i}" for i in range(1, 20)) + "\n"
    (tmp_path / "big.py").write_text(src, encoding="utf-8")
    msg = large_rewrite_refusal("big.py", src, src.count("\n") + 1)
    assert "fn_1 (L1-L2)" in msg and "Do NOT rewrite large files" in msg

    store = Store(tmp_path / "project.db")
    try:
        store.add_domain("code", "Code", kind="code")
        iid = store.add_item("Test large rewrite", "Edit big.py", primary="code", accept="true", budget=4, author="user")
        store.set_status(iid, "approved", note="test")
        model = ScriptedModel([
            Completion(
                text='{"note": "full write", "call": {"action": "write_file", "args": {"path": "big.py", "content": "def x():',
                data=None, reasoning="", prompt_tokens=10, completion_tokens=100, seconds=0.1, finish_reason="length",
            ),
            {"note": "try overwrite", "call": {"action": "write_file", "args": {"path": "big.py", "content": "x = 1\n"}}},
            {"note": "done", "call": {"action": "done", "args": {"summary": "ok"}}},
        ])
        rc = RunConfig(write_roots=["big.py"], git=False, accept_must_fail=False, sandbox_local_exec=True, forbid_large_rewrite_lines=10)
        out = run_item(store, model, iid, tmp_path, rc, project=tmp_path)
        assert out.end_reason == "accepted"
        steps = list(store.run_steps(out.run_id))
        assert "LARGE-WRITE CUTOFF on `big.py`" in (steps[0]["result"] or "")
        assert "fn_1 (L1-L2)" in (steps[1]["result"] or "")
        lc_cnt = store.db.execute("SELECT COUNT(*) FROM metrics WHERE name = 'length_cutoff'").fetchone()[0]
        lw_cnt = store.db.execute("SELECT COUNT(*) FROM metrics WHERE name = 'large_write_cutoff'").fetchone()[0]
        assert lc_cnt == 1 and lw_cnt == 1
    finally:
        store.close()


def test_progress_budget_extension_recognizes_extension_edits() -> None:
    step = lambda a, args, res: SimpleNamespace(action=a, args=args, result=res)
    run_ext = SimpleNamespace(
        budget=65,
        circles=0,
        steps=[
            step("c_write", {"path": "/app/seq.py", "content": "x=1"}, "wrote /app/seq.py (291 lines)"),
            step("run_python", {"script": "/app/seq.py"}, "exit 1\nTraceback"),
        ],
        history=SimpleNamespace(entries=[]),
    )
    assert progress_budget_extension(run_ext) == 6


def test_detect_large_rewrite_resets_on_auto_test_replace_and_noop() -> None:
    """Scattered writes separated by auto-tests, surgical replaces, or no-ops must NOT falsely trigger write_thrash."""
    rows = [
        StepView(1, "", "write_file", {"path": "sheet/tokens.py", "content": "a"}, "wrote sheet/tokens.py (60 lines)"),
        StepView(2, "", "write_file", {"path": "sheet/ast.py", "content": "b"}, "wrote sheet/ast.py (67 lines)\nAutomatic test check after 2 edits:\nTest suite: 27/31 passed"),
        StepView(3, "", "write_file", {"path": "sheet/evaluate.py", "content": "c"}, "wrote sheet/evaluate.py (174 lines)"),
        StepView(4, "", "replace", {"path": "sheet/parser.py", "old": "x", "new": "y"}, "replaced in sheet/parser.py"),
        StepView(5, "", "write_file", {"path": "sheet/parser.py", "content": "d"}, "wrote sheet/parser.py (128 lines)"),
        StepView(6, "", "write_file", {"path": "sheet/parser.py", "content": "d"}, "nothing changed: `new` is the same as `old`"),
        StepView(7, "", "write_file", {"path": "sheet/parser.py", "content": "d"}, "nothing changed: `new` is the same as `old`"),
        StepView(8, "", "write_file", {"path": "sheet/parser.py", "content": "e"}, "wrote sheet/parser.py (130 lines)"),
    ]
    assert detect_large_rewrite(rows) is None


def test_autosplit_workspace_outline_shows_importers_and_archetypes(tmp_path: Path) -> None:
    from locarness.autosplit import _SLICING_ARCHETYPES, _workspace_outline

    (tmp_path / "sheet").mkdir()
    (tmp_path / "sheet/tokens.py").write_text("def tokenize(s): return []\n")
    (tmp_path / "sheet/parser.py").write_text("from .tokens import tokenize\ndef parse(s): return tokenize(s)\n")
    outline = _workspace_outline(tmp_path, ["sheet"])
    assert "sheet/tokens.py" in outline and "[used by: sheet/parser.py]" in outline
    assert "Workflow Archetype Reference" in _SLICING_ARCHETYPES and "Pipeline / Dataflow Feature" in _SLICING_ARCHETYPES

