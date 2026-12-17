"""D-116 amended (L3 on RustProject, 2026-10-12): when the prompt builder falls back to its collapsed shapes, the latest step's answer
stays whole; a read the model just made must reach it as content, never as a one-liner (READ-2, D-056)."""
import json

from bench.kit import TEST_CMD, Project
from locarness.fake import ScriptedModel
from locarness.run import RunConfig, run_item
from locarness.store import Store


def _run(tmp_path, cfg, extra_files: int = 0):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E02"].request, primary="expr", accept=TEST_CMD, budget=10)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E02"], ws)
    for i in range(extra_files):  # a real project's shape: more files than the budget shows whole
        (ws / "sheet" / f"extra_{i:02d}.py").write_text(f"# extra module {i}\n" + "x = 1\n" * 40)
    steps = [{"note": "look", "call": {"action": "read_part", "args": {"path": "sheet/tokens.py", "part": "1-4"}}},
             {"note": "look again", "call": {"action": "read_part", "args": {"path": "sheet/tokens.py", "part": "5-8"}}},
             {"note": "", "call": {"action": "to_plan", "args": {"reason": "done looking"}}}]
    out = run_item(store, ScriptedModel(steps), item, ws, cfg)
    return [json.loads(r["prompt"])[-1]["content"] for r in store.run_steps(out.run_id)]


def test_the_fallback_keeps_the_latest_answer_whole_and_collapses_the_rest(tmp_path):
    tiny = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, context_tokens=1400, output_reserve=100)
    prompts = _run(tmp_path, tiny)
    third = prompts[2]
    assert "[1] read_part" in third and "-> lines 1-4" in third and "    result: lines 1-4" not in third, \
        "the premise: the budget forced a fallback attempt, which renders the older read as a one-liner"
    assert "    result: lines 5-8 of sheet/tokens.py:\n" in third, "FEED-1-latest: the latest step's answer is never collapsed"


def test_under_budget_nothing_collapses(tmp_path):
    prompts = _run(tmp_path, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False))
    assert "    result: lines 1-4 of sheet/tokens.py:\n" in prompts[2] and "    result: lines 5-8 of sheet/tokens.py:\n" in prompts[2], \
        "under budget every read's content is in the history, never a one-liner"


def test_the_files_are_cut_before_the_history_is_collapsed(tmp_path):
    """L3 on RustProject, 2026-10-12: with every prompt a fallback, older reads collapsed to one-liners and the model re-read them.
    The builder's second attempt cuts the files to eight ranked ones and keeps every step whole."""
    import shutil
    hits = []
    for ctx in (6000, 5000, 4200, 3600, 3000, 2600):
        d = tmp_path / f"c{ctx}"; d.mkdir()
        prompts = _run(d, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, context_tokens=ctx, output_reserve=100), extra_files=14)
        third = prompts[2]
        cut = "Not shown (use read_file)" in third
        older_whole = "    result: lines 1-4 of sheet/tokens.py:\n" in third
        hits.append((ctx, cut, older_whole))
        shutil.rmtree(d, ignore_errors=True)
    assert any(cut and older_whole for _, cut, older_whole in hits), f"FEED-1-files-first: a budget the cut files fit keeps the history whole; seen {hits}"
