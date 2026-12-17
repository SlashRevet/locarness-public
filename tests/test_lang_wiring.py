"""D-108 unit 5: the language reaches the prove hook, the mini-map and the prompt's conventions."""
from pathlib import Path

from locarness.hooks import HookContext
from locarness.lang import PYTHON, RUST
from locarness.minimap import MiniMap
from locarness.prove import Prove, frozen_line, goals_heading
from locarness.run_types import RunConfig


def _ctx(ws: Path, lang, request: str = "") -> HookContext:
    return HookContext(ws, lambda cmd, label: (0, ""), lambda: 0, request, lambda: [], lang=lang)


def _rust_ws(tmp_path: Path) -> Path:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "goals_L1.rs").write_text("/// counts add\n#[test]\nfn g1_counts_add() {}\n")
    (tmp_path / "tests" / "issues.rs").write_text("#[test]\nfn extract() {}\n")
    (tmp_path / "app").mkdir(); (tmp_path / "app" / "lib.rs").write_text("pub fn group() {}\n")
    return tmp_path


def test_the_context_defaults_to_python():
    assert HookContext(Path("."), lambda c, l: (0, ""), lambda: 0).lang is PYTHON


def test_the_prove_hook_on_a_rust_project_reads_proves_and_freezes_the_goals_files(tmp_path):
    ws = _rust_ws(tmp_path)
    hook = Prove(_ctx(ws, RUST), RunConfig())
    assert [g.name for g in hook.goals] == ["g1_counts_add"] and hook.regress == []
    assert hook.show_roots() == ["tests/goals_L1.rs"], "the goals files are shown, not the project's whole test folder"
    assert hook.before_steps().startswith(goals_heading("tests/goals_*.rs")) and "- g1_counts_add: counts add" in hook.before_steps()
    checks = hook.checks("run_tests")
    assert [(c.label, c.cmd) for c in checks] == [("proofs", "cargo test --offline --test goals_L1")], "LANG-prove: the language says what is frozen and how it is proven"
    assert hook.before_action("replace", "tests/goals_L1.rs") == frozen_line("tests/goals_*.rs")
    assert hook.before_action("replace", "tests/issues.rs") is None and hook.before_action("replace", "app/lib.rs") is None


def test_the_prove_hook_on_python_is_as_before(tmp_path):
    (tmp_path / "tests_proof").mkdir()
    (tmp_path / "tests_proof" / "test_E01.py").write_text('import unittest\n\nclass P(unittest.TestCase):\n    def test_g1(self):\n        """one"""\n')
    hook = Prove(_ctx(tmp_path, PYTHON), RunConfig())
    assert hook.show_roots() == ["tests_proof"] and hook.before_action("replace", "tests_proof/test_E01.py") == frozen_line()
    assert [(c.label, c.cmd) for c in hook.checks("run_tests")] == [("proofs", "python3 -m unittest discover -s tests_proof -t . -v")]
    assert hook.before_steps().startswith(goals_heading())


def test_the_minimap_is_inert_without_a_contracts_reader(tmp_path):
    ws = _rust_ws(tmp_path)
    hook = MiniMap(_ctx(ws, RUST, "Add `group` and `facet_counts` to `IssueTable`."), RunConfig())
    assert hook.before_steps() == "" and hook.lines == [] and hook.report() == {"names": 0}, "LANG-minimap: inert without a reader (every name would read as new)"
    (ws / "sheet").mkdir(); (ws / "sheet" / "a.py").write_text("def group():\n    pass\n")
    py = MiniMap(_ctx(ws, PYTHON, "Call `group(issues)` and add `facet_counts`."), RunConfig(write_roots=["sheet"]))
    assert py.lines and "group" in py.before_steps()


def test_the_limits_line_joins_the_conventions_on_rust_only():
    assert RUST.spec("Rust 2021.") == "Rust 2021.\n\n" + RUST.limits_line, "LANG-limits: a silent check is named to the model"
    assert PYTHON.spec("Python 3.12.") == "Python 3.12." and RUST.spec("") == RUST.limits_line


def test_the_prove_hook_with_the_items_own_goals_takes_that_file_alone(tmp_path):
    """D-125: L9a's prompt said "Goals: 30 stated" for 4; the earlier items' goals files stay frozen and run with the acceptance."""
    ws = _rust_ws(tmp_path)
    (ws / "tests" / "goals_L2.rs").write_text("/// facets sum\n#[test]\nfn g1_facets() {}\n/// ties by value\n#[test]\nfn g2_ties() {}\n")
    hook = Prove(HookContext(ws, lambda cmd, label: (0, ""), lambda: 0, "", lambda: [], lang=RUST, goals="tests/goals_L2.rs"), RunConfig())
    assert [g.name for g in hook.goals] == ["g1_facets", "g2_ties"], "GOALS-own: the item's own goals file alone is the goals"
    assert hook.show_roots() == ["tests/goals_L2.rs"], "GOALS-own-shown: only the item's own goals file is shown whole"
    assert [c.cmd for c in hook.checks("run_tests")] == ["cargo test --offline --test goals_L2"], "GOALS-own-proven: the proofs run the item's own file"
    assert hook.before_steps().startswith(goals_heading("tests/goals_L2.rs")) and "g1_counts_add" not in hook.before_steps()
    assert hook.before_action("replace", "tests/goals_L1.rs") == frozen_line("tests/goals_*.rs"), "an earlier item's goals file stays frozen"
    assert hook.tail() == "Goals: 2 stated, not checked by done yet.\n"


def test_a_runs_prove_hook_takes_the_goals_file_its_item_names(tmp_path):
    """D-125 end to end: the item's stored goals file (D-124) reaches the hook through `Run`; the prompt lists its goals only."""
    from locarness.fake import ScriptedModel
    from locarness.run import run_item
    from locarness.store import Store
    (tmp_path / "ws").mkdir()
    ws = _rust_ws(tmp_path / "ws")
    (ws / "tests" / "goals_L2.rs").write_text("/// facets sum\n#[test]\nfn g1_facets() {}\n")
    store = Store(tmp_path / "p.db")
    store.add_domain("issues", "Issues", kind="code")
    item = store.add_item("L2", "facets", primary="issues", accept="cargo test --offline", budget=5, hooks=["prove"], goals="tests/goals_L2.rs")
    store.set_status(item, "approved")
    model = ScriptedModel([{"note": "x", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    run_item(store, model, item, ws, RunConfig(write_roots=["app"], accept_must_fail=False, git=False))
    prompt = model.seen[0][1]["content"]
    assert "- g1_facets: facets sum" in prompt and "g1_counts_add" not in prompt, "RUN-goals: the item's goals file reaches the prove hook"
    assert "Goals: 1 stated" in prompt
