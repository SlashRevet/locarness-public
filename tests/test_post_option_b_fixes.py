"""Regression tests for Post-Option-B 9B + SWE-bench patch wave."""
from __future__ import annotations

from pathlib import Path

from locarness.ast_index import init_ast_anchors
from locarness.cmd_templates import CommandTemplate, render_command, validate_slot
from locarness.contracts import callers
from locarness.editcheck import refusal
from locarness.feedback import clean_rules, format_check_digest, grep_workspace, keep_result
from locarness.fileview import read_part
from locarness.llm import Completion
from locarness.minimap import request_names
from locarness.run_types import StepView
from locarness.step_turns import ContinueAllTurn, step_turns
from locarness.triage import should_auto_think, stuck_file_nudge
from locarness.actions import Action


def test_keep_result_preserves_auto_test_digest_and_locals():
    body = "replaced in sheet/parser.py\nAutomatic test check after 2 edits:\nTest suite: 3/5 passed\n" + ("x" * 2400) + "\n· locals: tok=Token(',')"
    kept = keep_result("replace", body, base_clip=1500)
    assert "Automatic test check" in kept
    assert "locals: tok=Token(',')" in kept
    assert "chars cut" not in kept


def test_compileall_labeled_syntax_check_not_test_suite():
    class _Lang:
        name = "python"
    out = format_check_digest(_Lang(), 0, "", None, "python3 -m compileall -q sheet", None)
    assert out == "Syntax check (exit 0)"


def test_clean_rules_no_longer_invites_full_rewrites():
    acts = [
        Action("edit_file_replace", "replace", {}),
        Action("write_full_file", "write", {}),
    ]
    rules = clean_rules(acts)
    assert "full rewrites" not in rules
    assert "brand-new files" in rules


def test_continue_all_rescues_mid_json_length_cutoff():
    turn = step_turns("continue_all")
    assert isinstance(turn, ContinueAllTurn)
    partial = Completion('{"note": "fixing", "call": {"action": "edit_file', None, "I found the bug in parser.py.", 3000, 3072, 40.0, "length", "invalid")
    assert turn.wants(partial, None) is True
    assert step_turns("continue").wants(partial, None) is False


def test_stuck_file_nudge_ranks_importers_first(tmp_path: Path):
    (tmp_path / "sheet").mkdir()
    (tmp_path / "sheet/__init__.py").write_text("")
    (tmp_path / "sheet/ast.py").write_text("class Ref: pass\n")
    (tmp_path / "sheet/parser.py").write_text("from .tokens import tokenize\n")
    (tmp_path / "sheet/tokens.py").write_text("def tokenize(s): return []\n")
    steps = [
        StepView(1, "n", "replace", {"path": "sheet/tokens.py"}, "replaced in sheet/tokens.py"),
        StepView(2, "n", "replace", {"path": "sheet/tokens.py"}, "replaced in sheet/tokens.py"),
    ]
    nudge = stuck_file_nudge(steps, ["sheet/__init__.py", "sheet/ast.py", "sheet/parser.py", "sheet/tokens.py"], red=True, current_path="sheet/tokens.py", ws=tmp_path)
    assert "sheet/parser.py" in nudge
    assert nudge.index("sheet/parser.py") < nudge.index("sheet/__init__.py")


def test_should_auto_think_triggers_on_repeated_failed_done():
    class _H:
        checks = []
    steps = [
        StepView(1, "n", "done", {"summary": "ok"}, "acceptance tests FAIL"),
        StepView(2, "n", "done", {"summary": "ok"}, "acceptance tests FAIL"),
    ]
    assert should_auto_think(steps, _H()) is True


def test_editcheck_allows_type_checking_and_conditional_imports():
    before = (
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    from foo import Bar\n"
        "try:\n"
        "    import fastmod as mod\n"
        "except ImportError:\n"
        "    mod = None\n"
        "X = mod\n"
        "def f(a: 'Bar') -> int:\n"
        "    return 1\n"
    )
    after = before.replace("return 1", "return 2")
    assert refusal(before, after, "pkg/mod.py") is None
    broken = after + "\nBROKEN = totally_missing_sym\n"
    assert refusal(before, broken, "pkg/mod.py") is not None


def test_read_part_oversized_class_shows_member_outline_and_nested_def():
    src = "class Big:\n" + "\n".join(f"    def m{i}(self):\n        return {'x' * 60!r}" for i in range(12)) + "\n\ndef outer():\n    def inner_helper():\n        return 42\n    return inner_helper()\n"
    out = read_part("big.py", src, "Big", cap=200)
    assert "Members inside" in out and "m0 " in out and "m11 " in out
    nested = read_part("big.py", src, "inner_helper", cap=500)
    assert "def inner_helper():" in nested


def test_grep_workspace_regex_and_source_before_tests(tmp_path: Path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "pkg").mkdir()
    (tmp_path / "tests/test_a.py").write_text("def test_foo():\n    bar_123()\n")
    (tmp_path / "pkg/core.py").write_text("def bar_123():\n    return 1\n")
    out = grep_workspace(tmp_path, tmp_path, r"bar_\d+")
    lines = out.splitlines()
    assert lines[0].startswith("pkg/core.py:")
    assert any(l.startswith("tests/test_a.py:") for l in lines)


def test_minimap_extracts_unbackticked_symbols():
    names = request_names("Fix ModelAdmin and parse_duration when called on empty input.")
    assert "ModelAdmin" in names and "parse_duration" in names


def test_init_ast_anchors_caches_when_unchanged(tmp_path: Path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/a.py").write_text("def hello():\n    return 1\n")
    r1 = init_ast_anchors(tmp_path, roots=["pkg"])
    r2 = init_ast_anchors(tmp_path, roots=["pkg"])
    assert r1["ok"] and not r1.get("cached")
    assert r2["ok"] and r2.get("cached") is True


def test_contracts_callers_prefilter_finds_real_callers(tmp_path: Path):
    (tmp_path / "a.py").write_text("def target(): pass\n")
    (tmp_path / "b.py").write_text("from a import target\ntarget()\n")
    (tmp_path / "c.py").write_text("x = 1\n")
    sites = callers(tmp_path, "target", exclude={"a.py"})
    assert [s.path for s in sites] == ["b.py", "b.py"]


def test_cmd_templates_multiline_code_slot(tmp_path: Path):
    val, err = validate_slot(tmp_path, "code", "import sys\nprint(1 + 1)\n")
    assert err is None and "\n" in (val or "")
    tpl = CommandTemplate("run_py", "run", "python -c {code}", {"code": "code"})
    cmd, rerr = render_command(tmp_path, tpl, {"code": "x = 1\nprint(x)"})
    assert rerr is None and cmd and "python -c " in cmd
