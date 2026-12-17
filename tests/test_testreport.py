"""D-083: the model-facing digest of a test run (`locarness/testreport.py`): which tests failed and why, bounded."""
from locarness.testreport import CALL_CHARS, CAUSE_CHARS, FALLBACK_CHARS, MAX_LISTED, digest, failures

SEP = "=" * 70
DASH = "-" * 70


def block(status, name, where, cause, doc=None, trace_lines=3):
    head = f"{SEP}\n{status}: {name} ({where}.{name})\n" + (f"{doc}\n" if doc else "") + f"{DASH}\nTraceback (most recent call last):\n"
    frames = "".join(f'  File "/workspace/sheet/sheet.py", line {40 + i}, in _value\n    return evaluate(self._formula[key], self._resolve)\n' for i in range(trace_lines))
    return head + frames + cause + "\n\n"


def test_failures_carry_name_place_sentence_and_the_exception_line_but_no_traceback():
    out = ("........................EEE\n"
           + block("ERROR", "test_precedents", "tests.test_e08_cycles.TestE08Cycles", "AttributeError: 'Sheet' object has no attribute 'precedents'")
           + block("ERROR", "test_self_reference", "tests.test_e08_cycles.TestE08Cycles", "RecursionError: maximum recursion depth exceeded", trace_lines=2500)
           + f"{DASH}\nRan 27 tests in 0.024s\n\nFAILED (errors=2)\n")
    assert len(out) > 200_000, "the premise: a RecursionError dump the size of pl-regress2-r1's E08"
    d = digest(1, out)
    assert d.splitlines()[0] == "exit 1" and "27 tests ran, 2 failed:" in d
    assert "- ERROR test_precedents (tests.test_e08_cycles.TestE08Cycles): AttributeError: 'Sheet' object has no attribute 'precedents' at sheet/sheet.py:42" in d
    assert "- ERROR test_self_reference (tests.test_e08_cycles.TestE08Cycles): RecursionError: maximum recursion depth exceeded at sheet/sheet.py:2539" in d
    assert "Traceback" not in d and 'File "' not in d and len(d) < 400, "D-083: a digest names the failures and never carries a traceback"


def test_a_proof_failure_carries_its_goal_sentence():
    out = ("test_g1_direct_cycle (tests_proof.test_E08.ProveE08.test_g1_direct_cycle)\nA cell whose formula depends on itself directly evaluates to #CYCLE!. ... ERROR\n\n"
           + block("ERROR", "test_g1_direct_cycle", "tests_proof.test_E08.ProveE08", "RecursionError: maximum recursion depth exceeded",
                   doc="A cell whose formula depends on itself directly evaluates to #CYCLE!.")
           + f"{DASH}\nRan 1 test in 0.001s\n\nFAILED (errors=1)\n")
    d = digest(1, out, "proofs", "python3 -m unittest discover -s tests_proof -t . -v")
    assert d.splitlines()[0] == "proofs `python3 -m unittest discover -s tests_proof -t . -v`: exit 1", "the exit line keeps the shape the trace tools read"
    assert '- ERROR test_g1_direct_cycle (tests_proof.test_E08.ProveE08) "A cell whose formula depends on itself directly evaluates to #CYCLE!.": RecursionError: maximum recursion depth exceeded' in d


def test_green_import_error_subtest_and_long_cause():
    assert digest(0, "....\n" + f"{DASH}\nRan 4 tests in 0.001s\n\nOK\n") == "exit 0\n4 tests ran, all passed"
    imp = (f"{SEP}\nERROR: tests.test_e03_calc (unittest.loader._FailedTest.tests.test_e03_calc)\n{DASH}\n"
           "ImportError: Failed to import test module: tests.test_e03_calc\nTraceback (most recent call last):\n"
           '  File "/workspace/tests/test_e03_calc.py", line 4, in <module>\n    from sheet.calc import calc\n'
           "SyntaxError: invalid syntax\n\n" + f"{DASH}\nRan 8 tests in 0.001s\n\nFAILED (errors=1)\n")
    [f] = failures(imp)
    assert f.name == "tests.test_e03_calc" and f.cause == "SyntaxError: invalid syntax at tests/test_e03_calc.py:4", "an import error reports the real cause, not the loader's wrapper"
    assert f.call == "", "D-094: an import error has no test frame of its own; its line stays unchanged"
    broken = (f"{SEP}\nERROR: tests.test_e01_tokens (unittest.loader._FailedTest.tests.test_e01_tokens)\n{DASH}\n"
              "ImportError: Failed to import test module: tests.test_e01_tokens\nTraceback (most recent call last):\n"
              '  File "/workspace/tests/test_e01_tokens.py", line 3, in <module>\n    from sheet.tokens import tokenize\n'
              '  File "/workspace/sheet/tokens.py", line 46\n    if src[j + 1] == \'"":\n                     ^\n'
              "SyntaxError: unterminated string literal (detected at line 46)\n\n" + f"{DASH}\nRan 8 tests in 0.001s\n\nFAILED (errors=1)\n")
    assert failures(broken)[0].cause.startswith("SyntaxError: unterminated string literal (detected at line 46) at sheet/tokens.py:46"), (
        "D-083 add.: the digest names where the error is; pl-inv-r1 E13 searched the test files for a line in sheet/tokens.py"
    )
    sub = (f"{SEP}\nFAIL: test_g3_invalid (tests_proof.test_E06.ProveE06.test_g3_invalid) (bad='A0')\nAnything else raises.\n{DASH}\n"
           "Traceback (most recent call last):\n  File \"x\", line 1, in t\nAssertionError: SheetSyntaxError not raised\n\n" + f"{DASH}\nRan 3 tests in 0.001s\n\nFAILED (failures=1)\n")
    [f] = failures(sub)
    assert f.name == "test_g3_invalid (bad='A0')" and f.doc == "Anything else raises." and f.cause == "AssertionError: SheetSyntaxError not raised at x:1"
    long = block("FAIL", "test_x", "t.T", "AssertionError: " + "y" * 500) + f"{DASH}\nRan 1 test in 0.001s\n\nFAILED (failures=1)\n"
    cause = failures(long)[0].cause
    assert cause.endswith(" at sheet/sheet.py:42") and len(cause.rsplit(" at ", 1)[0]) == CAUSE_CHARS, "the message is capped, the location always follows"


def test_many_failures_are_capped_and_counted_and_non_unittest_output_is_clipped():
    out = "".join(block("FAIL", f"test_{i:03d}", "t.T", f"AssertionError: {i}") for i in range(40)) + f"{DASH}\nRan 40 tests in 0.1s\n\nFAILED (failures=40)\n"
    d = digest(1, out)
    assert "40 tests ran, 40 failed:" in d and d.count("\n- ") == MAX_LISTED + 1 and f"- … and {40 - MAX_LISTED} more failing tests" in d
    crash = "python3: can't open file '/workspace/x.py': [Errno 2] No such file or directory\n" * 200
    d = digest(2, crash)
    assert d.startswith("exit 2\n") and "chars cut" in d and len(d) < FALLBACK_CHARS + 120
    assert digest(0, "") == "exit 0"


# Real Python 3.12 output from the sandbox image (locarness/sandbox:1), E15's shape: the input sits only in the test's line.
E15_SHAPE = f"""EFF
{SEP}
ERROR: test_row_absolute_only (tests.test_e15_absolute_refs.TestE15AbsoluteRefs.test_row_absolute_only)
{DASH}
Traceback (most recent call last):
  File "/workspace/tests/test_e15_absolute_refs.py", line 17, in test_row_absolute_only
    self.assertEqual(parse("A$1"), Ref(0, 0, False, True))
                     ^^^^^^^^^^^^
  File "/workspace/sheet/parser.py", line 12, in parse
    return _Parser(tokenize(src)).expr()
                   ^^^^^^^^^^^^^
  File "/workspace/sheet/tokens.py", line 81, in tokenize
    raise SheetSyntaxError(f"unknown name {{word!r}} at position {{i}}")
sheet.errors.SheetSyntaxError: unknown name 'A' at position 0

{SEP}
FAIL: test_both_absolute (tests.test_e15_absolute_refs.TestE15AbsoluteRefs.test_both_absolute)
{DASH}
Traceback (most recent call last):
  File "/workspace/tests/test_e15_absolute_refs.py", line 11, in test_both_absolute
    self.assertEqual(parse("$A$1"), Ref(0, 0, True, True))
AssertionError: Ref(col=0, row=0, col_abs=False, row_abs=False) != Ref(col=0, row=0, col_abs=True, row_abs=True)

{DASH}
Ran 4 tests in 0.002s

FAILED (failures=1, errors=1)
"""


def test_a_failure_names_the_test_line_that_made_the_call():
    d = digest(1, E15_SHAPE)
    assert ("- ERROR test_row_absolute_only (tests.test_e15_absolute_refs.TestE15AbsoluteRefs): sheet.errors.SheetSyntaxError: "
            "unknown name 'A' at position 0 at sheet/tokens.py:81 · called from tests/test_e15_absolute_refs.py:17: "
            'self.assertEqual(parse("A$1"), Ref(0, 0, False, True))') in d, (
        "D-094: the failure line names the test line that made the call, so the model sees the input A$1 (R-030)")
    assert ('at tests/test_e15_absolute_refs.py:11: self.assertEqual(parse("$A$1"), Ref(0, 0, True, True))' in d
            and d.count("called from") == 1), "R-040: when the test line is the raise site, only its source follows the site"
    assert "^^^" not in d and "Traceback" not in d, "caret lines and the traceback stay out of the digest"
    long = E15_SHAPE.replace('parse("A$1"), Ref(0, 0, False, True))', 'parse("A$1"), ' + "x" * 300 + ")")
    call = failures(long)[0].call
    assert call.endswith("…") and len(call.split(": ", 1)[1]) == CALL_CHARS, "the call is capped at CALL_CHARS"
    model_test = E15_SHAPE.replace("tests.test_e15_absolute_refs", "tests_model.test_mine").replace("tests/test_e15_absolute_refs.py", "tests_model/test_mine.py")
    assert "called from tests_model/test_mine.py:17" in digest(1, model_test), "R-041: any test directory, read from unittest's id"


def test_a_syntax_error_line_shows_the_line_itself():
    """D-098: E13's model read `if src[j + 1] == '"":` as correct five times; the digest gave only the line number."""
    broken = (f"{SEP}\nERROR: tests.test_e01_tokens (unittest.loader._FailedTest.tests.test_e01_tokens)\n{DASH}\n"
              "ImportError: Failed to import test module: tests.test_e01_tokens\nTraceback (most recent call last):\n"
              '  File "/workspace/tests/test_e01_tokens.py", line 3, in <module>\n    from sheet.tokens import tokenize\n'
              '  File "/workspace/sheet/tokens.py", line 47\n    if j + 1 < len(src) and src[j + 1] == \'"":\n                                                    ^\n'
              "SyntaxError: unterminated string literal (detected at line 47)\n\n" + f"{DASH}\nRan 8 tests in 0.001s\n\nFAILED (errors=1)\n")
    assert failures(broken)[0].cause == (
        "SyntaxError: unterminated string literal (detected at line 47) at sheet/tokens.py:47: if j + 1 < len(src) and src[j + 1] == \'\"\":"), (
        "D-098: a parse error's failure line carries the line itself")
    imp = (f"{SEP}\nERROR: tests.test_e03_calc (unittest.loader._FailedTest.tests.test_e03_calc)\n{DASH}\n"
           "ImportError: Failed to import test module: tests.test_e03_calc\nTraceback (most recent call last):\n"
           '  File "/workspace/tests/test_e03_calc.py", line 4, in <module>\n    from sheet.calc import calc\n'
           "SyntaxError: invalid syntax\n\n" + f"{DASH}\nRan 8 tests in 0.001s\n\nFAILED (errors=1)\n")
    assert failures(imp)[0].cause == "SyntaxError: invalid syntax at tests/test_e03_calc.py:4", "a code frame's line is not the error's line"


def test_newly_red_failures_come_first_marked_under_one_count_line():
    out = ("FFF\n" + block("FAIL", "test_a", "tests.t.T", "AssertionError: 1 != 2")
           + block("FAIL", "test_b", "tests.t.T", "AssertionError: 3 != 4")
           + block("FAIL", "test_c", "tests.t.T", "AssertionError: 5 != 6") + f"{DASH}\nRan 9 tests in 0.001s\n\nFAILED (failures=3)\n")
    d = digest(1, out, newly=frozenset({"tests.t.T.test_c"}), since="since the check at step 3 (edits at steps 4–6, 8)").splitlines()
    assert d[2] == "1 newly red since the check at step 3 (edits at steps 4–6, 8)", "D-095-first: one count line names the check"
    assert d[3].startswith("- FAIL test_c (tests.t.T)") and d[3].endswith("(newly red)"), (
        "D-095-first: the newly red failure is listed first and marked")
    assert d[4].startswith("- FAIL test_a") and not d[4].endswith("(newly red)")
    assert digest(1, out) == digest(1, out, newly=frozenset(), since="x"), "with nothing newly red the digest is unchanged"
