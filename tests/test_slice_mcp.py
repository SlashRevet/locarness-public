"""Offline unit tests for the slim Slice MCP bridge (`locarness/slice_core.py`, `locarness/mcp_slice.py`)."""
from __future__ import annotations

import asyncio
from pathlib import Path

from locarness.slice_core import (
    coder_budget,
    diagnose_failure,
    extract_non_python_symbols,
    inspect_repo,
    load_handover,
    order_by_imports,
    precheck_slices,
    read_slice_config as read_bionic_config,
    record_completed_slice,
    save_handover_data,
    select_slices,
    validate_slice_entries,
)
from locarness.config import init_workspace, load_config
from locarness.mcp_slice import build_server
from locarness.sandbox import CmdResult


def test_bionic_config_reads_planner_and_coder_overrides(tmp_path: Path):
    init_workspace(tmp_path)
    missing_global = tmp_path / "no-global.toml"
    empty_planner, empty_coder, _ = read_bionic_config(tmp_path, global_cfg=missing_global)
    assert empty_planner == [] and empty_coder == "", "BIONIC-cfg: unconfigured repo must not force a local planner swap"
    cfg_file = tmp_path / ".locarness" / "config.toml"
    cfg_file.write_text(
        cfg_file.read_text()
        + '\n[planner]\nload_args = ["load", "my-planner", "-y"]\n'
        + '[coder]\nname = "qwen4-27b"\nmodel_key = "qwen4-27b@q4"\nmodel_id = "coder"\n'
        + 'profile = "fast-16k"\nload_args = ["load", "qwen4-27b@q4", "-y"]\n'
    )
    planner_load, default_coder, coders = read_bionic_config(tmp_path, global_cfg=missing_global)
    assert planner_load == ["load", "my-planner", "-y"], "BIONIC-cfg: planner load_args must come from [planner]"
    assert default_coder == "qwen4-27b" and "qwen4-27b" in coders, "BIONIC-cfg: custom [coder] must be registered"


def test_bionic_inspect_repo_handles_python_and_binary_files(tmp_path: Path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("def helper(x):\n    return x, x + 1\n")
    (tmp_path / "game.gba").write_bytes(b"\x00\xff" * 64)
    info = inspect_repo(tmp_path, ["."], "")
    by_path = {f["path"]: f for f in info["files"]}
    assert by_path["game.gba"].get("binary") is True, "BIONIC-binary: non-text ROM files must be marked binary"
    assert any("helper" in s for s in by_path["pkg/a.py"]["symbols"]), "BIONIC-binary: Python symbols must still be listed"


def test_bionic_order_by_imports_puts_dependency_first():
    slices = [
        {"title": "parser", "write_roots": ["sheet/parser.py"]},
        {"title": "tokens", "write_roots": ["sheet/tokens.py"]},
    ]
    graph = {"sheet/parser.py": {"sheet/tokens.py"}, "sheet/tokens.py": set()}
    ordered, cyclic = order_by_imports(slices, graph)
    assert [s["title"] for s in ordered] == ["tokens", "parser"] and not cyclic, "BIONIC-order: dependency slice must run first"


def test_bionic_validate_refuses_protected_write_root():
    cleaned, err = validate_slice_entries(
        [{"title": "bad", "goal": "edit tests", "write_roots": ["tests/test_a.py"], "accept_cmd": "pytest"}],
        protected=["tests", ".git"],
    )
    assert not cleaned and err and "protected" in err, "BIONIC-protected: protected write_root must be refused"


def test_bionic_precheck_catches_passing_and_syntax_error_not_custom_error(tmp_path: Path):
    init_workspace(tmp_path)
    cfg = load_config(tmp_path)
    slices = [
        {"title": "already-green", "accept_cmd": "true"},
        {"title": "bad-syntax", "accept_cmd": "bad"},
        {"title": "sheet-syntax-ok", "accept_cmd": "sheet"},
    ]
    fake_out = {
        "true": CmdResult(0, "", 0.1, False),
        "bad": CmdResult(1, "  File \"<string>\", line 1\nSyntaxError: invalid syntax\n", 0.1, False),
        "sheet": CmdResult(1, "sheet.errors.SheetSyntaxError: unexpected character '$'\n", 0.1, False),
    }
    problems = precheck_slices(tmp_path, slices, cfg, runner=lambda cmd, *_a, **_kw: fake_out[cmd])
    assert any("already-green" in p for p in problems), "BIONIC-precheck: passing accept_cmd must be rejected"
    assert any("bad-syntax" in p for p in problems), "BIONIC-precheck: top-level SyntaxError must be rejected"
    assert not any("sheet-syntax-ok" in p for p in problems), "BIONIC-precheck: SheetSyntaxError must not false-positive"


def test_bionic_handover_and_server_tools(tmp_path: Path):
    init_workspace(tmp_path)
    save_handover_data(tmp_path, {"goal": "Port GBA", "done": "Wave 1", "next_steps": "Wave 2", "key_facts": ["0x080000C0"]})
    record_completed_slice(tmp_path, {"title": "S1", "write_roots": ["recomp"], "commit": "092f869", "coder": "qwen3.8-27b", "steps": 3, "at": "now"})
    loaded = load_handover(tmp_path)
    md = (tmp_path / ".locarness" / "HANDOVER.md").read_text()
    assert loaded["goal"] == "Port GBA" and len(loaded["completed_slices"]) == 1, "BIONIC-handover: handover and slices must persist"
    assert "092f869" in md and "0x080000C0" in md, "BIONIC-handover: HANDOVER.md must include facts and commit"
    tools = {t.name for t in asyncio.run(build_server(tmp_path).list_tools())}
    assert tools == {"init_repo", "inspect_task", "save_handover", "propose_slices", "run_slices", "log_decision", "query_decisions", "build_edge_tests"}, "BIONIC-handover: server must expose all 8 tools"


def test_bionic_select_slices_picks_single_slice_or_refuses_unknown():
    slices = [{"slice": 1, "title": "S1"}, {"slice": 2, "title": "S2"}]
    picked, err = select_slices(slices, 2)
    assert err is None and picked == [{"slice": 2, "title": "S2"}], "BIONIC-slice-select: slice_num must pick only that slice"
    none_picked, missing_err = select_slices(slices, 9)
    assert not none_picked and missing_err and "9" in missing_err, "BIONIC-slice-select: unknown slice_num must return error"


def test_bionic_extracts_rust_and_c_symbols():
    rs = "pub struct CompareSettings {}\npub fn resolve_color() {}\n"
    c = "int rom_load(const char *p) {\n    return 0;\n}\n"
    assert extract_non_python_symbols(rs, ".rs") == ["struct CompareSettings", "fn resolve_color"], "BIONIC-nonpy-sym: Rust symbols must be extracted"
    assert extract_non_python_symbols(c, ".c") == ["rom_load()"], "BIONIC-nonpy-sym: C function symbols must be extracted"


def test_bionic_coder_budget_adapts_to_context_tokens(tmp_path: Path):
    init_workspace(tmp_path)
    missing_global = tmp_path / "no-global.toml"
    tok16, hint16 = coder_budget(tmp_path, global_cfg=missing_global)
    assert tok16 == 16384 and "1-2" in hint16, "BIONIC-budget: default 16k profile must report 16384 and tight hint"
    cfg_file = tmp_path / ".locarness" / "config.toml"
    cfg_file.write_text(cfg_file.read_text() + '\n[coder]\nname = "big"\nmodel_key = "m"\nmodel_id = "m"\nprofile = "fast-16k"\ncontext_tokens = 32768\n')
    tok32, hint32 = coder_budget(tmp_path, global_cfg=missing_global)
    assert tok32 == 32768 and "2-3" in hint32, "BIONIC-budget: context_tokens override must raise budget and widen hint conservatively"


def test_bionic_diagnose_failure_classifies_blocked_causes():
    reg = diagnose_failure("blocked", "earlier rules broken: test_a", {"regression_red": ["test_a"]}, [])
    assert reg["kind"] == "regression", "BIONIC-diagnose: regression_red must classify as regression"
    harn = diagnose_failure("blocked", "tests/test_rom.c:5:10: fatal error: rom.h: No such file or directory", {}, [])
    assert harn["kind"] == "harness_error", "BIONIC-diagnose: compile/missing-file error must classify as harness_error"
    repeat_steps = [
        {"action": "run_tests", "result": "exit 2\ntest_rom: header checksum invalid"},
        {"action": "run_tests", "result": "exit 2\ntest_rom: header checksum invalid"},
    ]
    stall = diagnose_failure("blocked", "exit 2\ntest_rom: header checksum invalid", {}, repeat_steps)
    assert stall["kind"] == "stalled_on_assertion" and stall["repeated_failures"] == 2, "BIONIC-diagnose: repeated assertion failure must classify as stalled_on_assertion"
    bud = diagnose_failure("budget", "exit 1\nAssertionError: 1 != 2", {}, [{"action": "run_tests", "result": "exit 1\nAssertionError: 1 != 2"}])
    assert bud["kind"] == "budget_exhausted", "BIONIC-diagnose: budget end_reason without repeat must classify as budget_exhausted"
    other = diagnose_failure("blocked", "", {}, [])
    assert other["kind"] == "blocked_other", "BIONIC-diagnose: unknown block must classify as blocked_other"


def test_bionic_slice_loop_uses_list_roots_not_show_roots(tmp_path: Path, monkeypatch):
    from locarness import slice_core
    from locarness.run_types import RunOutcome

    init_workspace(tmp_path)
    cfg = load_config(tmp_path)
    captured = {}

    def fake_run_item(store, model, item_id, ws, rc, project=None):
        captured["rc"] = rc
        return RunOutcome(1, item_id, "accepted", 1, ["a.rs"], "", "", "abc1234", None, {"summary": "ok"})

    monkeypatch.setattr(slice_core, "run_item", fake_run_item)
    slices = [{"slice": 1, "title": "S1", "goal": "do s1", "write_roots": ["a.rs"], "accept_cmd": "true", "kept_contracts": []}]
    results, ok = slice_core._run_slice_loop(tmp_path, cfg, cfg, slices, "test", lambda *_: None)
    assert ok and len(results) == 1
    assert captured["rc"].show_roots is None, "BIONIC-scope: show_roots must be None so only slice write_roots enter the prompt"
    assert captured["rc"].write_roots == ["a.rs"] and captured["rc"].list_roots == list(cfg.write_roots), "BIONIC-scope: repo roots must go to list_roots"


def test_bionic_swap_waits_for_unload_and_model_ready():
    from locarness.slice_state import extract_identifier, wait_model_ready, wait_unloaded

    assert extract_identifier(["load", "ud", "--identifier", "qwen4-35b-a3b", "-y"]) == "qwen4-35b-a3b", "BIONIC-swap-ready: --identifier must be extracted"
    assert extract_identifier(["load", "ud", "--identifier=planner"]) == "planner"
    ps_calls = [[object()], []]
    assert wait_unloaded(lambda: ps_calls.pop(0), timeout=2.0, interval=0.01, settle=0.0), "BIONIC-swap-ready: wait_unloaded must wait until ps is empty"
    model_polls = [[], ["qwen4-35b-a3b"]]
    assert wait_model_ready("http://127.0.0.1:1234/v1", "qwen4-35b-a3b", timeout=2.0, interval=0.01, fetch_ids=lambda _u: model_polls.pop(0)), "BIONIC-swap-ready: wait_model_ready must poll /v1/models until identifier appears"
    assert not wait_model_ready("http://127.0.0.1:1234/v1", "missing", timeout=0.05, interval=0.01, fetch_ids=lambda _u: []), "BIONIC-swap-ready: wait_model_ready must return False on timeout"


def test_bionic_decisions_and_code_anchors_are_bidirectional(tmp_path: Path):
    from locarness.slice_decisions import governing_decisions_for_files, log_decision, query_decisions

    init_workspace(tmp_path)
    (tmp_path / "src").mkdir()
    rom_c = tmp_path / "src" / "rom.c"
    rom_c.write_text("/* D-001 [rom.1] */\nint rom_load(void) { return 0; }\n")

    bad = log_decision(tmp_path, "Bad", "Body", "BAD TOPIC!")
    assert not bad["ok"], "BIONIC-decisions: invalid topic tag must be rejected"

    logged = log_decision(tmp_path, "Ignore 0xBD checksum", "BIOS ignores 0xBD on retail dumps.", "rom", touches=["src/rom.c", "rom_load"])
    assert logged["ok"] and logged["id"] == "D-001" and logged["anchor"] == "[rom.1]", "BIONIC-decisions: must allocate D-001 and [rom.1]"
    assert (tmp_path / ".locarness" / "DECISIONS.md").is_file() and (tmp_path / ".locarness" / "ANCHORS.md").is_file()

    # Forward: D-001 -> anchor + DB touches + live code comment ref
    fwd = query_decisions(tmp_path, decision_id="D-001")
    assert fwd["ok"] and fwd["decision"]["anchors"][0]["anchor"] == "[rom.1]"
    assert any(r["file"] == "src/rom.c" and r["line"] == 1 for r in fwd["decision"]["code_refs"]), "BIONIC-decisions: forward lookup must include live code comment refs"

    # Reverse: [rom.1] -> D-001; file -> D-001 (even via comment-only file); symbol -> D-001; FTS5 query -> D-001
    rev_anc = query_decisions(tmp_path, anchor="[rom.1]")
    assert rev_anc["ok"] and [d["id"] for d in rev_anc["decisions"]] == ["D-001"], "BIONIC-decisions: anchor lookup must resolve back to D-001"
    other_c = tmp_path / "src" / "other.c"
    other_c.write_text("// follows [rom.1]\nint x = 1;\n")
    rev_file = query_decisions(tmp_path, file="src/other.c")
    assert rev_file["ok"] and [d["id"] for d in rev_file["decisions"]] == ["D-001"], "BIONIC-decisions: file lookup must find comment-anchored decisions"
    rev_sym = query_decisions(tmp_path, symbol="rom_load")
    assert rev_sym["ok"] and [d["id"] for d in rev_sym["decisions"]] == ["D-001"]
    rev_q = query_decisions(tmp_path, query="retail")
    assert rev_q["ok"] and [d["id"] for d in rev_q["decisions"]] == ["D-001"]

    # Automatic slice grounding picks up comment-anchored active decisions
    gov = governing_decisions_for_files(tmp_path, ["src/other.c"])
    assert len(gov) == 1 and "D-001 [rom.1]" in gov[0], "BIONIC-decisions: governing_decisions_for_files must surface active comment-anchored decisions"


def test_bionic_edge_templates_render_and_probe_baselines(tmp_path: Path):
    from locarness.slice_templates import probe_python_baselines, render_edge_tests

    init_workspace(tmp_path)
    cfg = load_config(tmp_path)
    probed = probe_python_baselines(
        tmp_path, "x = ''", {"empty": "x"}, cfg,
        runner=lambda _c, _w, _t: CmdResult(0, '__PROBES__{"empty": "\'\'"}\n', 0.1, False),
    )
    assert probed["ok"] and probed["values"]["empty"] == "''", "BIONIC-templates: probe_python_baselines must parse observed repr values"

    cases = [
        {"kind": "self_op", "name": "copy_self", "setup": "v = [1]", "action": "pass", "observe": "list(v)"},
        {"kind": "empty_noop", "name": "copy_empty", "setup": "s = ''", "baseline": "''", "action": "pass", "observe": "s"},
        {"kind": "round_trip", "name": "raw_eq", "setup": "r = '=A1'", "action": "pass", "observe": "r", "assert_expr": "actual.startswith('=')"},
        {"kind": "boundary", "name": "oob", "setup": "x = 1", "action": "x = -1", "observe": "x", "expected": "-1"},
        {"kind": "inverse_pair", "name": "undo_redo", "setup": "a = [1]", "action": "a.append(2)", "inverse": "a.pop()", "observe": "list(a)"},
        {"kind": "isolation", "name": "pure_query", "setup": "a = [1]; b = list(a)", "action": "b.append(2)", "observe_original": "list(a)"},
        {"kind": "determinism", "name": "stable_order", "setup": "a = [2, 1]", "call": "sorted(a)"},
    ]
    py_code, err = render_edge_tests(cases, lang="python")
    assert err is None and "def test_copy_self" in py_code and "expected_empty = ''" in py_code, "BIONIC-templates: python template must render all 7 edge classes"
    assert "def test_undo_redo" in py_code and "def test_pure_query" in py_code and "def test_stable_order" in py_code
    ns = {}
    exec(compile(py_code, "<edge_tests>", "exec"), ns)
    suite = ns["unittest"].defaultTestLoader.loadTestsFromTestCase(ns["TestEdgeContracts"])
    res = ns["unittest"].TextTestRunner(verbosity=0).run(suite)
    assert res.wasSuccessful() and res.testsRun == 7, "BIONIC-templates: all 7 rendered templates must execute and pass"
    c_code, cerr = render_edge_tests([{"kind": "boundary", "name": "c_oob", "body": "assert(1);"}], lang="c")
    assert cerr is None and "int main(void)" in c_code
    rs_code, rerr = render_edge_tests([{"kind": "self_op", "name": "rs_self", "body": "assert_eq!(1, 1);"}], lang="rust")
    assert rerr is None and "#[test]" in rs_code
    _, bad_err = render_edge_tests([{"kind": "bogus"}], lang="python")
    assert bad_err is not None, "BIONIC-templates: unknown template kind must be rejected"


def test_slice_precheck_catches_goal_root_mismatch_and_zero_tests(tmp_path: Path):
    init_workspace(tmp_path)
    cfg = load_config(tmp_path)
    _, err_out = validate_slice_entries(
        [{"title": "Header", "goal": "Update Makefile and create src/header.c", "write_roots": ["src/"], "accept_cmd": "make test"}],
        ["tests"],
    )
    assert err_out and "Makefile" in err_out, "SLICE-goal-roots: goal naming Makefile outside write_roots must be rejected"
    _, err_prot = validate_slice_entries(
        [{"title": "Header", "goal": "Create tests/test_header.c", "write_roots": ["src/"], "accept_cmd": "make test"}],
        ["tests"],
    )
    assert err_prot and "protected" in err_prot, "SLICE-goal-roots: goal naming protected test file must be rejected"

    zero_slices = [
        {"title": "cargo-zero", "accept_cmd": "cargo0"},
        {"title": "unittest-zero", "accept_cmd": "unit0"},
    ]
    fake = {
        "cargo0": CmdResult(0, "running 0 tests\ntest result: ok. 0 passed\n", 0.1, False),
        "unit0": CmdResult(5, "Ran 0 tests in 0.000s\nNO TESTS RAN\n", 0.1, False),
    }
    probs = precheck_slices(tmp_path, zero_slices, cfg, runner=lambda cmd, *_a, **_kw: fake[cmd])
    assert any("cargo-zero" in p and "0 tests" in p for p in probs), "SLICE-zero-tests: cargo 0 tests must be rejected"
    assert any("unittest-zero" in p and "0 tests" in p for p in probs), "SLICE-zero-tests: unittest exit 5 (0 tests) must be rejected"
