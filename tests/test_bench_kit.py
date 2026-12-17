from bench.kit import Project, _render


def test_render_markers():
    src = (
        "#@ file-since E02\n"
        "a = 1\n"
        "#@ when since E03\n"
        "b = 2\n"
        "#@ end\n"
        "#@ when until E03\n"
        "#|b = 0\n"
        "#@ end\n"
        "#@ when range E02 E04\n"
        "#|c = 3\n"
        "#@ end\n"
    )
    assert _render(src, 1) is None
    assert _render(src, 2) == "a = 1\nb = 0\nc = 3\n"
    assert _render(src, 3) == "a = 1\nb = 2\nc = 3\n"
    assert _render(src, 4) == "a = 1\nb = 2\n"


def test_workspace_has_previous_stage_and_visible_tests(tmp_path):
    p = Project()
    p.make_workspace(p.by_id["E03"], tmp_path / "ws")
    files = sorted(f.name for f in (tmp_path / "ws" / "sheet").iterdir())
    assert "parser.py" in files and "evaluate.py" not in files
    tests = sorted(f.name for f in (tmp_path / "ws" / "tests").glob("test_*.py"))
    assert tests == ["test_e01_tokens.py", "test_e02_parser.py", "test_e03_calc.py"]
    assert not list((tmp_path / "ws").rglob("*hidden*"))


def test_render_refuses_nested_and_unbalanced_markers():
    import pytest

    nested = "#@ when since E02\na\n#@ when until E05\n#|b\n#@ end\n#@ end\n"
    with pytest.raises(ValueError, match="x.py:3: nested `when`"):
        _render(nested, 3, "x.py")
    with pytest.raises(ValueError, match="never closed"):
        _render("#@ when since E02\na\n", 3, "x.py")
    with pytest.raises(ValueError, match="`end` without"):
        _render("a\n#@ end\n", 3, "x.py")


def test_every_reference_stage_renders():
    import tempfile
    from pathlib import Path

    p = Project()
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(0, len(p.items) + 1):  # raises if any reference file nests markers
            p.build_stage(k, Path(tmp) / f"s{k}")
