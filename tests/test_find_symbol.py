"""Tests for Graph/AST-first `find_symbol` + C/C++/TS/Go indexing + scoped grep fallback."""
from __future__ import annotations

from pathlib import Path

from locarness.find_symbol import find_symbol


def test_find_symbol_ast_python_and_callers(tmp_path: Path):
    (tmp_path / "calc.py").write_text(
        "def helper(x: int) -> int:\n    return x + 1\n\n"
        "def compute(x: int) -> int:\n    return helper(x) * 2\n",
        encoding="utf-8",
    )
    res = find_symbol(tmp_path, "helper")
    assert "[AST symbol match:" in res
    assert "calc.py:L1-L2" in res
    assert "callers: compute" in res


def test_find_symbol_c_header_ts_go(tmp_path: Path):
    (tmp_path / "bus.h").write_text(
        "#define GBA_VRAM_SIZE 0x18000\n"
        "typedef struct Bus { int x; } Bus;\n"
        "uint16_t bus_read16(Bus *b, uint32_t addr);\n",
        encoding="utf-8",
    )
    (tmp_path / "app.ts").write_text("export function renderFrame(id: number): void { draw(id); }\n", encoding="utf-8")
    (tmp_path / "srv.go").write_text("func HandleReq(w int) {\n\tlogReq(w)\n}\n", encoding="utf-8")

    assert "bus.h:L3" in find_symbol(tmp_path, "bus_read16")
    assert "app.ts:L1" in find_symbol(tmp_path, "renderFrame")
    assert "srv.go:L1" in find_symbol(tmp_path, "HandleReq")

    # Non-symbol macro falls back to bounded scoped grep
    macro_res = find_symbol(tmp_path, "GBA_VRAM_SIZE")
    assert "[grep fallback" in macro_res
    assert "bus.h:1:" in macro_res
