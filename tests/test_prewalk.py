"""Tests for the 1-shot read-only codebase Pre-Walk (`locarness/prewalk.py`)."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from locarness.prewalk import run_prewalk


class _FakePrewalkModel:
    def __init__(self, thinking: bool = False):
        self.thinking = thinking
        self.calls: list[dict] = []

    def with_profile(self, thinking: bool, effort, name: str):
        clone = _FakePrewalkModel(thinking=thinking)
        clone.calls = self.calls
        return clone

    def complete(self, messages, schema=None, max_tokens=768):
        self.calls.append({"thinking": self.thinking, "max_tokens": max_tokens, "prompt": messages[-1]["content"]})
        return SimpleNamespace(text="- Current flow: parse_ref returns (col, row)\n- Invariants: keep 2-tuple return")


def test_run_prewalk_collects_files_and_answers_4_questions(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "refs.py").write_text("def parse_ref(s):\n    return 0, 0\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_refs.py").write_text("assert True\n", encoding="utf-8")
    model = _FakePrewalkModel(thinking=False)
    brief = run_prewalk(model, tmp_path, "Add absolute refs", ["pkg"], show_roots=["tests/test_refs.py"])
    assert "parse_ref returns (col, row)" in brief
    assert len(model.calls) == 1
    assert model.calls[0]["thinking"] is False
    assert "pkg/refs.py" in model.calls[0]["prompt"]
    assert "tests/test_refs.py" in model.calls[0]["prompt"]
    assert "Invariants to preserve" in model.calls[0]["prompt"]


def test_run_prewalk_thinking_only_switches_profile_for_prewalk_call(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("x = 1\n", encoding="utf-8")
    model = _FakePrewalkModel(thinking=False)
    brief = run_prewalk(model, tmp_path, "Goal", ["pkg"], thinking=True)
    assert brief
    assert model.thinking is False
    assert model.calls[0]["thinking"] is True
    assert model.calls[0]["max_tokens"] == 2048
