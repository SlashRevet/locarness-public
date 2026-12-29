"""Tests for Item #26 Deterministic Auto-Think Router (`should_auto_think`, `select_step_model`)."""
from __future__ import annotations

from types import SimpleNamespace

from locarness.run_types import StepView
from locarness.triage import select_step_model, should_auto_think


class _FakeModel:
    def __init__(self, thinking: bool = False, name: str = "base"):
        self.thinking = thinking
        self.name = name

    def with_profile(self, thinking: bool, effort, name: str):
        return _FakeModel(thinking=thinking, name=name)


def _hist(*checks):
    return SimpleNamespace(_checks=[SimpleNamespace(passed=p, failing=f) for p, f in checks])


def test_auto_think_flips_on_edit_thrash_and_resets_on_progress() -> None:
    steps = [
        StepView(1, "", "replace", {"path": "sheet/tokens.py"}, "replaced in sheet/tokens.py"),
        StepView(2, "", "replace", {"path": "sheet/tokens.py"}, "replaced in sheet/tokens.py"),
        StepView(3, "", "replace", {"path": "sheet/tokens.py"}, "replaced in sheet/tokens.py"),
    ]
    # Same failing test across 2 checks + 3 edits to same file -> flip Think-ON
    h_stuck = _hist((False, ["test_a"]), (False, ["test_a"]))
    assert should_auto_think(steps, h_stuck) is True
    m = select_step_model(_FakeModel(False), length_cutoffs=0, auto_think=True, steps=steps, history=h_stuck)
    assert m.thinking is True and m.name == "auto_think"

    # Different failing test (forward progress) -> stay No-Think
    h_prog = _hist((False, ["test_a"]), (False, ["test_b"]))
    assert should_auto_think(steps, h_prog) is False

    # Passing tests -> stay No-Think
    h_pass = _hist((False, ["test_a"]), (True, []))
    assert should_auto_think(steps, h_pass) is False


def test_cutoff_fallback_always_overrides_auto_think() -> None:
    steps = [
        StepView(1, "", "replace", {"path": "a.py"}, "replaced in a.py"),
        StepView(2, "", "replace", {"path": "a.py"}, "replaced in a.py"),
        StepView(3, "", "replace", {"path": "a.py"}, "replaced in a.py"),
    ]
    h_stuck = _hist((False, ["test_a"]), (False, ["test_a"]))
    m = select_step_model(_FakeModel(True), length_cutoffs=1, auto_think=True, steps=steps, history=h_stuck)
    assert m.thinking is False and m.name == "cutoff_fallback"


def test_auto_think_works_for_extension_driven_runs_without_run_tests() -> None:
    empty_hist = _hist()
    # Clean extension progress stays No-Think
    clean = [
        StepView(1, "", "c_write", {"path": "/app/a.py", "content": "x=1"}, "wrote /app/a.py"),
        StepView(2, "", "c_shell_check", {"command": "python3 /app/a.py"}, "exit 0\nok"),
        StepView(3, "", "c_write", {"path": "/app/b.py", "content": "y=2"}, "wrote /app/b.py"),
        StepView(4, "", "c_shell_check", {"command": "python3 /app/b.py"}, "exit 0\nok"),
    ]
    assert should_auto_think(clean, empty_hist) is False

    # Repeated extension failures -> flips Think-ON
    failing = [
        StepView(1, "", "c_write", {"path": "/app/a.py", "content": "x=1"}, "wrote /app/a.py"),
        StepView(2, "", "c_shell_check", {"command": "python3 /app/a.py"}, "exit 1\nTraceback: ValueError"),
        StepView(3, "", "c_write", {"path": "/app/a.py", "content": "x=2"}, "wrote /app/a.py"),
        StepView(4, "", "c_shell_check", {"command": "python3 /app/a.py"}, "exit 1\nAssertionError"),
    ]
    assert should_auto_think(failing, empty_hist) is True

    # REPEAT-STALL breaks identical-command loops by flipping Think-ON immediately
    stalled = [
        StepView(1, "", "c_shell_check", {"command": "rm -f a"}, "exit 0\nremoved"),
        StepView(2, "", "c_shell_check", {"command": "rm -f a"}, "exit 0\nremoved"),
        StepView(3, "", "c_shell_check", {"command": "rm -f a"}, "exit 0\nremoved"),
        StepView(4, "", "c_shell_check", {"command": "rm -f a"}, "REPEAT-STALL: identical call repeated 3x"),
    ]
    assert should_auto_think(stalled, empty_hist) is True
