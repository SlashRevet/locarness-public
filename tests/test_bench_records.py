"""R-115: recorded runs read back in the order they finished, product-loop labels only."""
import json
import os

from bench.records import item_runs, labels_since


def _label(root, name, loop, mtime):
    d = root / name
    d.mkdir()
    (d / "summary.json").write_text(json.dumps({"config": {"loop": loop}, "items": {"E01": {"end_reason": "accepted"}}}))
    os.utime(d / "summary.json", (mtime, mtime))
    (d / "E01.jsonl").write_text(json.dumps({"n": 1, "action": "run_tests", "args": {}, "result": "exit 0"}) + "\n")
    return d


def test_labels_since_keeps_finish_order_and_product_runs_only(tmp_path):
    _label(tmp_path, "b", "product", 300)
    _label(tmp_path, "a", "product", 100)
    _label(tmp_path, "spike", "spike", 200)
    _label(tmp_path, "c", "product", 400)
    assert [d.name for d in labels_since("a", "b", root=tmp_path)] == ["a", "b"], (
        "R-115: labels in the order they finished, spike-loop labels left out")
    runs = list(item_runs(labels_since("a", root=tmp_path)))
    assert [(r.label, r.item) for r in runs] == [("a", "E01"), ("b", "E01"), ("c", "E01")] and runs[0].steps()[0]["action"] == "run_tests"
    assert runs[0].summary() == {"end_reason": "accepted"}


def test_a_noop_episode_runs_to_the_next_edit_that_landed():
    from bench.records import noop_episodes
    same = json.dumps({"note": "fix the indentation", "call": {"action": "replace", "args": {"old": "x", "new": "x"}}})
    rows = [{"result": "replaced in a.py", "action": "replace", "output": "{}"},
            {"result": "nothing changed: `old` and `new` are identical.", "action": "replace", "output": same},
            {"result": "def f(): ...", "action": "read_file", "output": "{}"},
            {"result": "nothing changed: `old` and `new` are identical.", "action": "replace", "output": same},
            {"result": "wrote a.py (3 lines)", "action": "write_file", "output": "{}"}]
    [ep] = noop_episodes(rows)
    assert (ep.start, ep.noops, ep.resends, ep.between, ep.broken_by) == (2, [2, 4], 1, ["read_file"], (5, "write_file")), (
        "R-099: an episode counts its no-ops and exact resends and ends at the edit that landed")


def _st(n, action, args, result=""):
    return {"n": n, "action": action, "args": args, "result": result}


def test_a_read_loop_is_three_identical_reads_in_a_row():
    from bench.records import read_loops
    a, b = {"path": "a.py"}, {"path": "b.py"}
    steps = [_st(1, "read_file", a), _st(2, "read_file", a), _st(3, "read_file", b), _st(4, "read_file", b), _st(5, "read_file", b),
             _st(6, "read_file", b), _st(7, "run_tests", {}), _st(8, "read_file", a), _st(9, "read_file", a), _st(10, "read_file", a)]
    assert [(r.start, r.length, r.args) for r in read_loops(steps)] == [(3, 4, b), (8, 3, a)], (
        "R-067: a read loop is three or more identical reads in a row, ended by any other step")


def test_an_edit_place_episode_needs_the_same_site_red_and_every_edit_elsewhere():
    from bench.records import edit_place_episodes
    red = ("exit 1\n3 tests ran, 2 failed:\n"
           "- ERROR test_tok (tests.test_t.T): KeyError: 'x' at sheet/tokens.py:41 · called from tests/test_t.py:9: tokenize('A$1')\n"
           "- FAIL test_eq (tests.test_t.T): AssertionError: 1 != 2 at tests/test_t.py:12: self.assertEqual(f(), 2)")
    steps = [_st(1, "run_tests", {}, red),
             _st(2, "replace", {"path": "sheet/sheet.py"}, "replaced in sheet/sheet.py"),
             _st(3, "run_tests", {}, red),
             _st(4, "replace", {"path": "sheet/refs.py"}, "replaced in sheet/refs.py\nLOOP-2: the harness ran them:\n" + red),
             _st(5, "replace", {"path": "sheet/tokens.py"}, "replaced in sheet/tokens.py"),
             _st(6, "run_tests", {}, red)]
    got = [(e.test, e.site, e.assertion, e.checks, e.landed_in) for e in edit_place_episodes(steps)]
    assert got == [("tests.test_t.T.test_tok", "sheet/tokens.py", False, [1, 3, 4], ["sheet/sheet.py", "sheet/refs.py"]),
                   ("tests.test_t.T.test_eq", "tests/test_t.py", True, [1, 3, 4, 6], ["sheet/sheet.py", "sheet/refs.py", "sheet/tokens.py"])], (
        "R-133: an episode runs while the test stays red at its site and the edits land elsewhere; an edit of the site ends it")
