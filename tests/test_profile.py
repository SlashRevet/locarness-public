"""D-112 (PLAN-9's first form): a profile per item, from the table or from the rule on the item's shape."""
from pathlib import Path

import pytest

from locarness.profile import ARM, THINK, Shape, profile_by_rule, profile_for, shape_of


def _ws(tmp_path: Path, files: dict[str, str]) -> Path:
    ws = tmp_path / "ws"
    for rel, text in files.items():
        p = ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return ws


def test_the_rule_thinks_on_a_contract_under_callers(tmp_path):
    """R1: an existing public symbol named with a contract word and called from another source module."""
    ws = _ws(tmp_path, {"sheet/refs.py": "def parse_ref(name: str) -> tuple[int, int]:\n    return (0, 0)\n",
                        "sheet/sheet.py": "from .refs import parse_ref\n\ndef get(ref):\n    return parse_ref(ref)\n",
                        "sheet/big.py": "x = 1\n" * 40,
                        "tests/test_a.py": "from sheet.refs import parse_ref\nparse_ref('A1')\n"})
    shape = shape_of("`parse_ref(name)` now returns a four-tuple.", ws, ["sheet"])
    assert shape.callers_elsewhere["parse_ref"] == 2, "the import and the call in sheet.py count; the test file's call does not"
    profile, why = profile_by_rule(shape)
    assert profile is THINK and why.startswith("R1"), f"PROFILE-rule-callers: a contract under callers thinks ({why})"


def test_the_rule_thinks_in_the_largest_module(tmp_path):
    """R2: an existing symbol defined in the largest source module, no callers elsewhere."""
    ws = _ws(tmp_path, {"sheet/sheet.py": "class Sheet:\n    def get(self, ref):\n        return ref\n" + "\n" * 50,
                        "sheet/small.py": "y = 2\n"})
    shape = shape_of("In `Sheet`, cycles evaluate to `#CYCLE!`.", ws, ["sheet"])
    assert shape.largest == "sheet/sheet.py"
    profile, why = profile_by_rule(shape)
    assert profile is THINK and why.startswith("R2"), f"PROFILE-rule-largest: the largest module's symbol thinks ({why})"


def test_the_rule_arms_an_additive_change(tmp_path):
    """Only new names, or existing ones without callers elsewhere and outside the largest module: the arm."""
    ws = _ws(tmp_path, {"sheet/format.py": "def format_value(v):\n    return str(v)\n",
                        "sheet/parser.py": "def parse(src):\n    return src\n" + "\n" * 30})
    shape = shape_of("Create `sheet/csvio.py` with `to_csv(sheet)`; `format_value` is used for cells.", ws, ["sheet"])
    profile, why = profile_by_rule(shape)
    assert profile is ARM, f"PROFILE-rule-arm: an additive change takes the arm ({why})"


def test_the_table_wins_over_the_rule():
    shape = Shape(names=("Ref",), existing=("Ref",), callers_elsewhere={"Ref": 4}, in_largest=(), contract_named=("Ref",), largest="sheet/x.py")
    assert profile_by_rule(shape)[0] is THINK
    profile, source, _ = profile_for("arm", shape)
    assert (profile, source) == (ARM, "table"), "PROFILE-table: the record's verdict wins over the rule"
    profile, source, why = profile_for("", shape)
    assert (profile, source) == (ARM, "default") and "would say think" in why, "PROFILE-rule-records: the rule never chooses, its verdict is recorded (R-332)"
    assert profile_for("", None)[0:2] == (ARM, "default")
    with pytest.raises(ValueError):
        profile_for("fast", shape)


def test_profiles_is_the_default_and_does_not_mix_with_thinking():
    """D-112, R-335: on by default (the CLI's default comes from BenchOptions); --profiles with --thinking is refused."""
    from bench.run import build_parser
    from bench.runner import BenchOptions
    base = ["--model", "p0", "--label", "pl-x"]
    assert BenchOptions().profiles is True, "PROFILE-default: a profile per item is the bench's default since R-335"
    assert build_parser().parse_args(base).profiles is True
    assert build_parser().parse_args(base + ["--no-profiles"]).profiles is False
    import subprocess, sys
    r = subprocess.run([sys.executable, "-m", "bench.run", *base, "--profiles", "--thinking", "--base-url", "http://127.0.0.1:1"],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "one or the other" in r.stderr, f"PROFILE-cli-mix: --profiles and --thinking do not mix ({r.stderr[-200:]})"


def test_the_record_marks_exactly_the_four_items_thinking():
    """D-112: the table is the record's verdict: the arm misses 3/3 on E08, E13, E15, E16 (R-256, R-257, D-109, R-316)."""
    from bench.kit import Project
    marked = sorted(i.id for i in Project().items if i.profile == "think")
    assert marked == ["E08", "E13", "E15", "E16"], f"PROFILE-marks: the four items the arm loses are marked, no other ({marked})"
    assert all(i.profile in ("", "think", "arm") for i in Project().items)


def test_model_for_builds_the_client_from_the_item_profile():
    from bench.kit import Project
    from bench.profiles import model_for
    project = Project()
    e15, _ = model_for(project, project.by_id["E15"], "m", "http://127.0.0.1:1/v1", "pl-x")
    assert e15.thinking is True and e15.effort == "medium", "PROFILE-client: the item's profile reaches its model client"
    e01, record = model_for(project, project.by_id["E01"], "m", "http://127.0.0.1:1/v1", "pl-x")
    assert e01.thinking is False and record["source"] == "default" and "shape" in record and "would say" in record["why"]
