"""EXEC-1 (D-091): the opt-in hook `snippet` and its action `run_snippet`."""
from locarness.fake import ScriptedModel
from locarness.run import run_item
from locarness.sandbox import CmdResult
from locarness.snippet import MAX_CODE, MAX_LINES, bounded
from test_hooks import CFG, docker, make, results, step


def test_bounded_keeps_the_last_lines_and_the_exception():
    out = bounded(CmdResult(1, "\n".join(f"line {i}" for i in range(50)) + "\nZeroDivisionError: division by zero\n", 0.31, False))
    lines = out.splitlines()
    assert lines[0] == "exit 1 in 0.3s" and lines[1] == "… [21 earlier lines cut]" and lines[-1] == "ZeroDivisionError: division by zero"
    assert len(lines) == MAX_LINES + 2, "the last MAX_LINES lines, the head and the cut note"
    assert bounded(CmdResult(0, "", 0.1, False)).endswith("(no output: print what you want to see)")
    assert "timed out after" in bounded(CmdResult(124, "x", 20.0, True))
    assert bounded(CmdResult(0, "a" * 500, 0.1, False)).splitlines()[1].endswith("…") and len(bounded(CmdResult(0, "a" * 500, 0.1, False)).splitlines()[1]) == 201


@docker
def test_run_snippet_executes_in_the_sandbox_read_only_and_is_not_a_test_run(tmp_path):
    store, item, ws = make(tmp_path, hooks=["snippet"])
    model = ScriptedModel([
        step("run_snippet", code="print(2 + 2)"),
        step("run_snippet", code="open('sheet/written_by_snippet.py', 'w').write('x')"),
        step("run_snippet", code="1 / 0"),
        step("run_snippet", code="x" * (MAX_CODE + 1)),
        step("write_file", path="sheet/f0.py", content="x = 0\n"),
        step("write_file", path="sheet/f1.py", content="x = 1\n"),
        step("run_snippet", code="print('between edits')"),
        step("write_file", path="sheet/f2.py", content="x = 2\n"),
        step("to_plan", reason="x"),
    ])
    out = run_item(store, model, item, ws, CFG)
    res = results(store, out.run_id)
    assert res[0].startswith("exit 0 in ") and res[0].splitlines()[1] == "4", res[0]
    assert "Read-only file system" in res[1] and not (ws / "sheet" / "written_by_snippet.py").exists(), (
        f"EXEC-1: a snippet must not write the workspace: {res[1]!r}"
    )
    assert res[2].splitlines()[-1] == "ZeroDivisionError: division by zero", "the exception's last line is kept"
    assert res[3].startswith("run_snippet refused:"), "over-long code is refused, not run"
    assert "harness ran them" in res[7], "a snippet is not a test run: the third untested edit still triggers LOOP-3"
    assert "harness ran them" not in res[6]
    assert out.report["hooks"]["snippet"] == {"runs": 4, "refused": 1}
    assert any("run_snippet" in m["content"] for m in model.seen[0] if isinstance(m["content"], str)), "the action is in the prompt with the hook on"
