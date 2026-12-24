"""Tests for read-only Reference Book (`ref_roots`, `ref_toc`, `read_ref`)."""
from __future__ import annotations

from pathlib import Path

from locarness.refbook import read_ref, ref_toc


def test_ref_toc_and_lookup(tmp_path: Path):
    ref_dir = tmp_path / "docs" / "refs"
    ref_dir.mkdir(parents=True)
    (ref_dir / "isa.md").write_text(
        "# ISA Manual\n\n"
        "## Thumb Format 6: PC-relative Load\n"
        "Bits 15:11 = 01001 (0x09), Bits 10:8 = Rd, Bits 7:0 = Word8 << 2.\n\n"
        "## ARM32 Branch\n"
        "Bits 27:25 = 101 (0x5), Bit 24 = Link, Bits 23:0 = signed offset24 << 2.\n",
        encoding="utf-8",
    )

    toc = ref_toc(tmp_path, ["docs/refs"])
    assert "Thumb Format 6: PC-relative Load" in toc
    assert "ARM32 Branch" in toc
    assert "01001" not in toc  # body stays out of frozen TOC

    hit = read_ref(tmp_path, ["docs/refs"], "Thumb Format 6")
    assert "01001 (0x09)" in hit
    assert "docs/refs/isa.md" in hit

    miss = read_ref(tmp_path, ["docs/refs"], "nonexistent_xyz_register")
    assert "Available headings:" in miss


def test_ref_outside_workspace_ignored(tmp_path: Path):
    assert ref_toc(tmp_path, ["../etc"]) == ""
    assert "no reference manuals found" in read_ref(tmp_path, ["../etc"], "passwd")


def test_ref_repeat_nudge_breaks_loop(tmp_path: Path):
    ref_dir = tmp_path / "docs" / "refs"
    ref_dir.mkdir(parents=True)
    (ref_dir / "isa.md").write_text(
        "## ARM32 ALU\nMask: w[27:26] == 0b00.\n\n## ARM32 Branch\nMask: w[27:25] == 0b101.\n",
        encoding="utf-8",
    )
    seen: set[str] = set()
    first = read_ref(tmp_path, ["docs/refs"], "ARM32 ALU", seen=seen)
    assert "w[27:26] == 0b00" in first
    repeat = read_ref(tmp_path, ["docs/refs"], "ARM32 ALU", seen=seen)
    assert "Already read [docs/refs/isa.md :: ARM32 ALU]" in repeat
    other = read_ref(tmp_path, ["docs/refs"], "ARM32 Branch", seen=seen)
    assert "w[27:25] == 0b101" in other
