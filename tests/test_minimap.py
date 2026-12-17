"""MAP-9 (D-088): the mini-map, where the task's names live, built by code before step 1; the opt-in hook `minimap`."""
from pathlib import Path

from bench.kit import TEST_CMD, Project
from locarness.fake import ScriptedModel
from locarness.minimap import HEADING, map_line, minimap_lines, request_names
from locarness.run import RunConfig, run_item
from locarness.store import Store

CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)


def test_request_names_are_the_called_dotted_and_code_shaped_names_in_backticks():
    text = "Add `dependents(ref) -> set[str]` and `recalc_order()` to `Sheet`; `#CYCLE!` stays; use `Sheet.precedents` and `self._value`."
    assert request_names(text) == ["dependents", "recalc_order", "Sheet", "precedents", "_value"], "builtins, constants and short words are not names to map"


def test_e19_lines_say_the_methods_are_new_and_where_sheet_is_used(tmp_path):
    project = Project()
    item = project.by_id["E19"]
    ws = tmp_path / "ws"
    project.make_workspace(item, ws)
    lines = minimap_lines(ws, item.request, ["sheet"])
    text = "\n".join(lines)
    assert any(l.startswith("- dependents: new in this item · named in: tests/test_e19_dependency_order.py (") for l in lines), (
        "MAP-9: a new method is said to be new, with the test files that name it"
    )
    assert any(l.startswith("- recalc_order: new in this item · named in: tests/test_e19_dependency_order.py (") and l.endswith("· no other caller") for l in lines)
    sheet = next(l for l in lines if l.startswith("- Sheet: defined in sheet/sheet.py · used by: "))
    assert "tests/test_e07_sheet.py (" in sheet and ("+" in sheet or sheet.count("(") >= 3), "a used class lists its callers with counts, capped"
    assert len(lines) <= 8 and all(len(l) < 400 for l in lines), "bounded by construction"
    from bench.proofs import install_regression_proofs
    install_regression_proofs(project, item, ws)
    with_regress = "\n".join(minimap_lines(ws, item.request, ["sheet"]))
    assert "tests_regress/" not in with_regress and "tests/test_e07_sheet.py (" in with_regress, "regression proofs are not the workspace the model edits"


def test_e15_parse_ref_names_its_callers_across_files(tmp_path):
    project = Project()
    ws = tmp_path / "ws"
    project.make_workspace(project.by_id["E15"], ws)
    line = map_line(ws, "parse_ref", {"sheet/refs.py"})
    assert line.startswith("- parse_ref: defined in sheet/refs.py · used by: ") and "sheet/sheet.py (" in line and "tests/test_e06_refs.py (" in line, (
        "MAP-9: the callers a change would break are named before the first edit (E15's class)"
    )


def test_the_hook_puts_the_map_before_step_one_only_and_the_no_hook_prompt_is_unchanged(tmp_path):
    project = Project()
    item = project.by_id["E19"]
    ws = tmp_path / "ws"
    project.make_workspace(item, ws)
    store = Store(tmp_path / "p.db")
    store.add_domain("graph", "Graph", kind="code")
    plain_id = store.add_item("E19", item.request, primary="graph", accept=TEST_CMD, budget=5)
    mapped_id = store.add_item("E19 mapped", item.request, primary="graph", accept=TEST_CMD, budget=5, hooks=["minimap"])
    for i in (plain_id, mapped_id):
        store.set_status(i, "approved")
    plain = ScriptedModel([{"note": "", "call": {"action": "read_file", "args": {"path": "sheet/sheet.py"}}}, {"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    run_item(store, plain, plain_id, ws, CFG)
    mapped = ScriptedModel([{"note": "", "call": {"action": "read_file", "args": {"path": "sheet/sheet.py"}}}, {"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    out = run_item(store, mapped, mapped_id, ws, CFG)
    first, second = mapped.seen[0][1]["content"], mapped.seen[1][1]["content"]
    assert HEADING in first and "- dependents: new in this item" in first, "MAP-9: the mini-map must name where the task's names live"
    assert HEADING not in second, "a notice before step 1 only, like the goal list"
    assert HEADING not in plain.seen[0][1]["content"], "dark: without the hook the prompt is unchanged"
    assert out.report["hooks"]["minimap"] == {"names": len(minimap_lines(ws, item.request, ["sheet"]))}


# --- D-092: MAP-9's second source, the edited files' public names in every prompt's tail ---------------------------------


def test_e15_edited_refs_py_maps_parse_ref_with_its_callers_most_called_first(tmp_path):
    from locarness.minimap import edited_lines
    project = Project()
    ws = tmp_path / "ws"
    project.make_workspace(project.by_id["E15"], ws)
    lines = edited_lines(ws, ["sheet/refs.py", "tests/not_python.txt"])
    pr = next((l for l in lines if l.startswith("- parse_ref: defined in sheet/refs.py · used by: ")), "")
    assert "tests/test_e06_refs.py (" in pr and "sheet/sheet.py (" in pr, f"D-092: the edited file's names carry their callers: {lines}"
    assert lines[0] == pr or "+" in lines[-1] or len(lines) <= 8, "bounded by construction"
    assert lines.index(pr) == 0, f"MAP-9b-rank: the most-called name of the edited file comes first: {lines}"
    assert edited_lines(ws, []) == [] and edited_lines(ws, ["gone.py"]) == [], "nothing edited, nothing mapped"


def _e15_run(tmp_path, sources):
    project = Project()
    item = project.by_id["E15"]
    ws = tmp_path / f"ws-{len(sources)}"
    project.make_workspace(item, ws)
    store = Store(tmp_path / f"p-{len(sources)}.db")
    store.add_domain("refs", "Refs", kind="code")
    iid = store.add_item("E15", item.request, primary="refs", accept=TEST_CMD, budget=5, hooks=["minimap"])
    store.set_status(iid, "approved")
    model = ScriptedModel([{"note": "", "call": {"action": "append_file", "args": {"path": "sheet/refs.py", "content": "\n# touched\n"}}},
                           {"note": "", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    out = run_item(store, model, iid, ws, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, minimap_sources=sources))
    return model, out


def test_the_edited_files_map_reaches_every_prompt_tail_after_an_edit_and_only_when_switched_on(tmp_path):
    from locarness.minimap import EDITED_HEADING
    on, out = _e15_run(tmp_path, ["request", "edited"])
    first, second = on.seen[0][1]["content"], on.seen[1][1]["content"]
    assert EDITED_HEADING not in first, "nothing is edited before step 1"
    assert EDITED_HEADING in second and "- parse_ref: defined in sheet/refs.py · used by: " in second, (
        "MAP-9b: after the edit of sheet/refs.py the next prompt's tail maps parse_ref and its callers (D-092 criterion 1)"
    )
    assert second.index(EDITED_HEADING) > second.index("# Current files"), "in the tail, after the files, where it changes every step"
    assert out.report["hooks"]["minimap"]["edited_prompts"] == 1
    off, _ = _e15_run(tmp_path, ["request"])
    assert EDITED_HEADING not in off.seen[1][1]["content"], "dark: the default sources leave the prompt as it was"


def test_an_unknown_source_is_refused_and_the_cli_passes_the_list(tmp_path):
    import pytest
    from bench.runner import parse_overrides
    assert parse_overrides(['minimap_sources=["request","edited"]']) == {"minimap_sources": ["request", "edited"]}, (
        "CFG-LIST: D-092's criterion command must reach RunConfig as a list, not a string"
    )
    assert parse_overrides(["list_roots=[]"]) == {"list_roots": []}
    with pytest.raises(ValueError, match="minimap_sources: unknown"):
        _e15_run(tmp_path, ["request", "grep"])
