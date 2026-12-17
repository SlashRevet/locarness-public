"""R-683: the E15 contract reader (spikes/e15_contract_study.py) reads a run's `parse_ref` course from its recorded steps."""
from spikes.e15_contract_study import contract_course, map_carried, plain_length, stretches
from locarness.minimap import EDITED_HEADING

_TWO = '''from .errors import SheetSyntaxError


def parse_ref(name: str) -> tuple[int, int]:
    return 1, 2
'''
_FOUR = _TWO.replace("return 1, 2", "return 1, 2, False, False")
_DIGEST = "exit 1\n2 tests ran, 1 failed:\n- FAIL test_parse_ref (tests.test_e06_refs.TestE06Refs): AssertionError at tests/test_e06_refs.py:14"


def _replace(n, old, new):
    return {"n": n, "action": "replace", "args": {"path": "sheet/refs.py", "old": old, "new": new}, "result": "replaced in sheet/refs.py"}


def test_plain_length_calls_parse_ref_on_a_recorded_module():
    assert (plain_length(_TWO), plain_length(_FOUR), plain_length("def parse_ref(:")) == (2, 4, None), (
        "E15-plain-length: a recorded refs.py is measured by what parse_ref('B3') returns, None when it does not run")


def test_contract_course_finds_the_widening_the_first_red_proof_and_the_return(tmp_path):
    (tmp_path / "sheet").mkdir()
    (tmp_path / "sheet" / "refs.py").write_text(_TWO)
    steps = [
        {"n": 1, "action": "read_file", "args": {"path": "sheet/refs.py"}, "result": _TWO},
        _replace(2, "return 1, 2", "return 1, 2, False, False"),
        {"n": 3, "action": "run_tests", "args": {}, "result": _DIGEST},
        _replace(4, "return 1, 2, False, False", "return 1, 2"),
    ]
    c = contract_course(steps, tmp_path)
    assert (c.first_edit, c.widened, c.first_red, c.back, c.end_length, c.gap()) == (2, 2, 3, 4, 2, 2), (
        "E15-course: widened at the first edit past two values, red at the first check naming test_parse_ref, back at two")


def test_map_carried_counts_the_prompts_after_the_first_edit_that_carry_the_parse_ref_line():
    line = f"{EDITED_HEADING}\n- parse_ref: defined in sheet/refs.py"
    prompts = ["start", "after edit, no map", line, f"{EDITED_HEADING}\n- ref_name: defined in sheet/refs.py"]
    assert map_carried(prompts, 1) == (1, 3), (
        "E15-map-carried: only prompts after the first edit count, and only those with a parse_ref line under the heading")


def test_stretches_count_consecutive_steps_on_one_file_and_tests_only_inside():
    def st(n, action, path=None):
        return {"n": n, "action": action, "args": {"path": path} if path else {}, "result": ""}
    steps = [st(1, "run_tests"), st(2, "read_file", "sheet/tokens.py"), st(3, "replace", "sheet/tokens.py"), st(4, "run_tests"),
             st(5, "read_file", "sheet/tokens.py"), st(6, "run_tests"), st(7, "read_file", "sheet/refs.py"),
             st(8, "replace", "sheet/tokens.py")]
    assert stretches(steps) == [(2, 4), (8, 1)], (
        "E15-stretch: a tests run inside a tokens.py stretch counts in it, one at its end does not extend it")
