"""Tests for generalized slice-scope normalization and dynamic write_roots healing (`scope_heal.py`)."""
from __future__ import annotations

import json
from pathlib import Path

from locarness.run_types import RunConfig
from locarness.scope_heal import (
    apply_scope_heal,
    detect_scope_block,
    heal_link_cmd,
    normalize_write_roots,
    widen_write_roots,
)


def test_normalize_write_roots_pairs_headers_and_accept_tests(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "cpu.c").write_text("int x;\n", encoding="utf-8")
    (tmp_path / "src" / "cpu.h").write_text("extern int x;\n", encoding="utf-8")
    roots = normalize_write_roots(
        tmp_path,
        ["src/cpu.c"],
        accept_cmd="gcc -Isrc src/cpu.c tests/test_cpu.c -o /tmp/t && /tmp/t",
        protected=[".git", "docs/refs"],
    )
    assert roots == ["src/cpu.c", "src/cpu.h", "tests/test_cpu.c"]


def test_detect_scope_block_catches_rejections_and_read_loops_but_ignores_protected():
    steps = [
        {"action": "replace", "result": "only files under src/boot.c may be changed, not 'src/cpu.c'", "call": "{}"},
        {"action": "replace", "result": "only files under src/boot.c may be changed, not 'docs/refs/spec.md'", "call": "{}"},
        {"action": "read_part", "result": "lines 1-20 of src/bus.h:", "call": json.dumps({"path": "src/bus.h"})},
        {"action": "read_part", "result": "lines 21-40 of src/bus.h:", "call": json.dumps({"path": "src/bus.h"})},
        {"action": "read_file", "result": "...", "call": json.dumps({"path": ".git/config"})},
        {"action": "read_file", "result": "...", "call": json.dumps({"path": ".git/config"})},
    ]
    blocked = detect_scope_block(steps, ["src/boot.c"], protected=["docs/refs"])
    assert blocked == ["src/cpu.c", "src/bus.h"]


def test_widen_write_roots_blocks_traversal_and_protected(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "cpu.c").write_text("", encoding="utf-8")
    (tmp_path / "src" / "cpu.h").write_text("", encoding="utf-8")
    (tmp_path / "rom").mkdir()
    (tmp_path / "rom" / "game.gba").write_bytes(b"1234")
    widened, added = widen_write_roots(
        tmp_path,
        ["src/boot.c"],
        ["src/cpu.c", "rom/game.gba", "../etc/passwd", ".locarness/project.db"],
        protected=["rom"],
    )
    assert widened == ["src/boot.c", "src/cpu.c", "src/cpu.h"]
    assert added == ["src/cpu.c", "src/cpu.h"]


def test_apply_scope_heal_updates_rc_and_slice_def(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "cpu.c").write_text("", encoding="utf-8")
    (tmp_path / "src" / "cpu.h").write_text("", encoding="utf-8")
    rc = RunConfig(write_roots=["src/boot.c"], show_roots=["src/boot.c"], protected=[".git", ".locarness"], ref_roots=["docs/refs"])
    sdef = {"title": "Boot", "write_roots": ["src/boot.c"], "accept_cmd": "make test"}
    steps = [{"action": "replace", "result": "only files under src/boot.c may be changed, not 'src/cpu.c'", "call": "{}"}]
    new_rc, added = apply_scope_heal(tmp_path, rc, sdef, steps)
    assert added == ["src/cpu.c", "src/cpu.h"]
    assert new_rc.write_roots == ["src/boot.c", "src/cpu.c", "src/cpu.h"]
    assert sdef["write_roots"] == ["src/boot.c", "src/cpu.c", "src/cpu.h"]
    assert "src/cpu.c" in new_rc.show_roots


def test_heal_link_cmd_adds_missing_c_source_on_undefined_reference(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "bus.c").write_text("void bus_free(void *b) {\n    (void)b;\n}\n", encoding="utf-8")
    cmd = "gcc -Isrc -Wall src/ppu.c tests/test_ppu.c -o /tmp/t && /tmp/t"
    err = "/usr/bin/ld: test_ppu.c: undefined reference to `bus_free'\ncollect2: error: ld returned 1"
    healed, added = heal_link_cmd(tmp_path, cmd, [err])
    assert added == ["src/bus.c"]
    assert healed == "gcc -Isrc -Wall src/ppu.c tests/test_ppu.c src/bus.c -o /tmp/t && /tmp/t"


def test_apply_scope_heal_also_heals_link_cmd(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "bus.c").write_text("void bus_init(void *b) {\n    (void)b;\n}\n", encoding="utf-8")
    rc = RunConfig(write_roots=["src/ppu.c"], show_roots=["src/ppu.c"])
    sdef = {"title": "PPU", "write_roots": ["src/ppu.c"], "accept_cmd": "gcc -Isrc src/ppu.c tests/t.c -o /tmp/t && /tmp/t"}
    steps = [{"action": "run_tests", "result": "undefined reference to `bus_init'", "call": "{}"}]
    _rc, added = apply_scope_heal(tmp_path, rc, sdef, steps)
    assert added == ["link:src/bus.c"]
    assert "src/bus.c -o /tmp/t" in sdef["accept_cmd"]

