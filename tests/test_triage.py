"""Tests for Triage Trinity failure classifier (`locarness/triage.py`)."""
from __future__ import annotations

import json
from pathlib import Path

from types import SimpleNamespace

from locarness.triage import classify_failure, progress_budget_extension


def test_triage_routes_missing_scope_on_rejection_and_undefined_ref(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "bus.c").write_text("void bus_init(void *b) {\n    (void)b;\n}\n", encoding="utf-8")
    steps = [
        {"action": "replace", "result": "only files under src/boot.c may be changed, not 'src/cpu.h'", "call": "{}"},
        {"action": "run_tests", "result": "undefined reference to `bus_init'", "call": "{}"},
    ]
    res = classify_failure(
        tmp_path, "blocked", steps,
        write_roots=["src/boot.c"],
        accept_cmd="gcc -Isrc src/boot.c tests/t.c -o /tmp/t && /tmp/t",
    )
    assert res.kind == "missing_scope"
    assert res.action == "heal_scope"
    assert "src/cpu.h" in res.scope_files
    assert "src/bus.c" in res.link_files


def test_triage_routes_missing_knowledge_on_read_ref_miss_or_zero_edit_read_loop(tmp_path: Path):
    steps_ref = [
        {"action": "read_ref", "result": "no matching section for 'rom header magic'", "call": json.dumps({"query": "rom header magic"})},
        {"action": "read_file", "result": "...", "call": json.dumps({"path": "src/boot.c"})},
    ]
    r1 = classify_failure(tmp_path, "budget", steps_ref, write_roots=["src/boot.c"])
    assert r1.kind == "missing_knowledge"
    assert r1.action == "stop_missing_ref"
    assert r1.missed_queries == ["rom header magic"]

    steps_loop = [
        {"action": "read_part", "result": "lines 1-20 of src/boot.c:", "call": json.dumps({"path": "src/boot.c"})},
        {"action": "read_part", "result": "lines 1-20 of src/boot.c:", "call": json.dumps({"path": "src/boot.c"})},
    ]
    # At depth < max_depth, try autosplit before declaring missing_knowledge (no missed read_ref)
    r2_split = classify_failure(tmp_path, "blocked", steps_loop, write_roots=["src/boot.c"], depth=0, max_depth=2)
    assert r2_split.kind == "too_big"
    assert r2_split.action == "autosplit"

    # Once autosplit depth is exhausted, a zero-edit read-loop is classified as missing_knowledge
    r2_cap = classify_failure(tmp_path, "blocked", steps_loop, write_roots=["src/boot.c"], depth=2, max_depth=2)
    assert r2_cap.kind == "missing_knowledge"
    assert r2_cap.action == "stop_missing_ref"


def test_triage_routes_too_big_to_autosplit_when_actively_editing(tmp_path: Path):
    steps = [
        {"action": "replace", "result": "replaced in src/cpu.c", "call": "{}"},
        {"action": "replace", "result": "replaced in src/cpu.c", "call": "{}"},
        {"action": "replace", "result": "replaced in src/cpu.c", "call": "{}"},
    ]
    r = classify_failure(tmp_path, "budget", steps, write_roots=["src/cpu.c"], depth=0, max_depth=2)
    assert r.kind == "too_big"
    assert r.action == "autosplit"

    r_cap = classify_failure(tmp_path, "budget", steps, write_roots=["src/cpu.c"], depth=2, max_depth=2)
    assert r_cap.action == "stop_missing_ref"


def test_progress_budget_extension_rewards_momentum_not_repetition():
    step = lambda a, args, res: SimpleNamespace(action=a, args=args, result=res)
    # Fresh landed edit on final steps -> extend
    r_edit = SimpleNamespace(budget=24, circles=0, steps=[
        step("read_part", {"path": "a.c", "part": "1-10"}, "lines 1-10"),
        step("replace", {"path": "a.c"}, "replaced in a.c"),
    ], history=SimpleNamespace(entries=[]))
    assert progress_budget_extension(r_edit) == 6
    # Repeating identical reads -> 0 extension
    r_rep = SimpleNamespace(budget=24, circles=0, steps=[
        step("read_part", {"path": "a.c", "part": "1-10"}, "lines 1-10"),
        step("read_part", {"path": "a.c", "part": "1-10"}, "lines 1-10"),
    ], history=SimpleNamespace(entries=[]))
    assert progress_budget_extension(r_rep) == 0
    # Shrinking failure count -> extend
    r_shrink = SimpleNamespace(budget=24, circles=0, steps=[
        step("read_part", {"path": "a.c", "part": "1-10"}, "lines 1-10"),
        step("run_tests", {}, "FAIL 1"),
    ], history=SimpleNamespace(entries=[
        SimpleNamespace(failing=["t1", "t2", "t3"]),
        SimpleNamespace(failing=["t1"]),
    ]))
    assert progress_budget_extension(r_shrink) == 6
    # Circling -> 0 extension
    r_circle = SimpleNamespace(budget=24, circles=1, steps=r_edit.steps, history=r_edit.history)
    assert progress_budget_extension(r_circle) == 0
