"""Tests for opt-in model-driven incremental auto-splitter (`locarness/autosplit.py`)."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from locarness.autosplit import build_sub_accept_cmd, propose_sub_slices, should_autosplit


class _FakeModel:
    def __init__(self, payload: dict):
        self._payload = payload

    def complete(self, messages, schema=None, max_tokens=2048):
        return SimpleNamespace(text=json.dumps(self._payload))


def test_should_autosplit_only_on_budget_blocked_or_error():
    assert should_autosplit("budget")
    assert should_autosplit("blocked")
    assert should_autosplit("error")
    assert should_autosplit("budget", depth=1, max_depth=2)
    assert not should_autosplit("budget", depth=2, max_depth=2)
    assert not should_autosplit("accepted")
    assert not should_autosplit("to_plan")


def test_propose_sub_slices_inherits_roots_and_final_symbols():
    fake = _FakeModel({
        "sub_slices": [
            {"title": "Part 1: Skeleton", "goal": "Create header and basic branch decode.", "required_symbols": ["test_part1"]},
            {"title": "Part 2: Full decode", "goal": "Add ALU and memory decode.", "required_symbols": ["test_part2"]},
        ]
    })
    parent = {
        "title": "Decoder",
        "goal": "Build full decoder.",
        "write_roots": ["src/dec.h", "src/dec.c", "tests/test_dec.c"],
        "required_symbols": ["decode_insn"],
        "accept_cmd": "gcc tests/test_dec.c src/dec.c && ./a.out",
    }
    subs = propose_sub_slices(fake, parent, "budget exhausted")
    assert len(subs) == 2
    assert subs[0]["write_roots"] == parent["write_roots"]
    assert subs[0]["accept_cmd"] == parent["accept_cmd"]
    assert "test_part1" in subs[0]["required_symbols"]
    assert "decode_insn" in subs[1]["required_symbols"]

    gated = {**parent, "accept_cmd": "make test_integration && python3 tests_proof/verify_real_boot.py"}
    gsubs = propose_sub_slices(fake, gated, "budget", final_gate="python3 tests_proof/verify_real_boot.py")
    assert gsubs[0]["accept_cmd"] == "make test_integration"
    assert gsubs[1]["accept_cmd"] == gated["accept_cmd"]


def test_build_sub_accept_cmd_guards_new_files_and_symbols(tmp_path: Path):
    (tmp_path / "existing.c").write_text("int a = 1;\n", encoding="utf-8")
    cmd = build_sub_accept_cmd(tmp_path, "make test", ["existing.c", "new.c"], ["fn_one"])
    assert "test -s new.c" in cmd
    assert "test -s existing.c" not in cmd
    assert r'\bfn_one\b' in cmd
    assert "(make test)" in cmd


def test_build_sub_accept_cmd_skips_deferred_goal_symbols(tmp_path: Path):
    goal = (
        "Absolute references: `Ref` gains col_abs and row_abs; "
        "absoluteness only matters later, for `Sheet.copy` (E16)."
    )
    cmd = build_sub_accept_cmd(tmp_path, "python3 -m compileall -q sheet", ["sheet"], ["Ref", "copy"], source_goal=goal)
    assert r'\bRef\b' in cmd
    assert r'\bcopy\b' not in cmd


def test_propose_sub_slices_includes_workspace_file_outline(tmp_path: Path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "tokens.py").write_text("def tokenize(s):\n    return []\n", encoding="utf-8")
    (tmp_path / "pkg" / "evaluate.py").write_text("def evaluate(node):\n    return 0\n", encoding="utf-8")
    seen: list[str] = []

    class _CaptureModel:
        def complete(self, messages, schema=None, max_tokens=2048):
            seen.append(messages[-1]["content"])
            return SimpleNamespace(text=json.dumps({
                "sub_slices": [
                    {"title": "P1", "goal": "Update tokens.py", "required_symbols": ["tokenize"]},
                    {"title": "P2", "goal": "Update evaluate.py", "required_symbols": ["evaluate"]},
                ]
            }))

    parent = {"title": "Strings", "goal": "Add strings", "write_roots": ["pkg"], "required_symbols": [], "accept_cmd": "pytest"}
    subs = propose_sub_slices(_CaptureModel(), parent, "incremental split", ws=tmp_path)
    assert len(subs) == 2
    assert "pkg/tokens.py" in seen[0] and "tokenize" in seen[0]
    assert "pkg/evaluate.py" in seen[0] and "evaluate" in seen[0]


def test_propose_sub_slices_disables_thinking_for_json_split():
    calls: list[bool] = []

    class _ThinkModel:
        def __init__(self, thinking: bool = True):
            self.thinking = thinking

        def with_profile(self, thinking: bool, effort, name: str):
            return _ThinkModel(thinking=thinking)

        def complete(self, messages, schema=None, max_tokens=2048):
            calls.append(self.thinking)
            return SimpleNamespace(text=json.dumps({
                "sub_slices": [
                    {"title": "P1", "goal": "Part 1", "required_symbols": []},
                    {"title": "P2", "goal": "Part 2", "required_symbols": []},
                ]
            }))

    parent = {"title": "T", "goal": "G", "write_roots": ["a.py"], "required_symbols": [], "accept_cmd": "pytest"}
    subs = propose_sub_slices(_ThinkModel(thinking=True), parent, "blocked")
    assert len(subs) == 2
    assert calls == [False]
