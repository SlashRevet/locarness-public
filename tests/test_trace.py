"""READ-1: the trace reader finds failed item runs and prints their steps with notices."""
import json

from spikes.p0 import trace


def _run(root, label, items, steps):
    d = root / label
    d.mkdir(parents=True)
    (d / "summary.json").write_text(json.dumps({"items": items}))
    for item, lines in steps.items():
        (d / f"{item}.jsonl").write_text("\n".join(json.dumps(s) for s in lines) + "\n")


def test_failed_runs_and_trace(tmp_path, monkeypatch):
    monkeypatch.setattr(trace, "RUNS", tmp_path)
    ok = {"end_reason": "accepted", "hidden_passed": 7, "hidden_total": 7}
    hidden_fail = {"end_reason": "accepted", "hidden_passed": 7, "hidden_total": 9, "steps": 2, "seconds": 9.1}
    budget = {"end_reason": "budget", "hidden_passed": 9, "hidden_total": 9}
    steps = [
        {"n": 1, "action": "replace", "args": {"path": "sheet/evaluate.py"}, "result": "replaced in sheet/evaluate.py\nLOOP: the files are now exactly as they were after step 0. You are going in circles.", "valid": True},
        {"n": 2, "action": "", "args": {}, "result": "invalid action: bad", "valid": False, "phase": "implement"},
    ]
    _run(tmp_path, "x-r1", {"E01": ok, "E06": hidden_fail}, {"E06": steps})
    _run(tmp_path, "x-r2", {"E09": budget}, {})

    failed = trace.failed_runs("x")
    assert [(r.name, i) for r, i, _ in failed] == [("x-r1", "E06"), ("x-r2", "E09")]  # accepted-but-wrong counts too
    assert [r.name for r in trace.run_dirs("x-r2")] == ["x-r2"]  # an exact label

    text = trace.format_trace(tmp_path / "x-r1", "E06", hidden_fail)
    assert text.splitlines()[0] == "=== x-r1 E06: accepted, hidden 7/9, 2 steps, 9.1 s"
    assert "  1 replace sheet/evaluate.py | replaced in sheet/evaluate.py" in text
    assert "! LOOP: the files are now exactly as they were after step 0." in text
    assert "  2 [implement] - INVALID | invalid action: bad" in text
    product = {"n": 3, "action": "run_tests", "result": "exit 0\nRan 2 tests\n\nmodel tests `python3 -m unittest discover -s tests_model`: exit 1\nFAIL: x"}
    assert "| exit 0 ; model tests `python3 -m unittest discover -s tests_model`: exit 1" in trace.format_step(product)
