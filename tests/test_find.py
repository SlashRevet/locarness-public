"""D-126 points 2 and 3: `find(name)` answers from the vocabulary and the codified decisions (the opt-in hook `find`), and a
too-big file's pointer names its definitions with their lines."""
import json
from pathlib import Path

from bench.kit import TEST_CMD, Project
from locarness.fake import ScriptedModel
from locarness.fileview import WholeView
from locarness.find import MAX_ANSWER, decision_index, find_answer, load_vocabulary
from locarness.run import RunConfig, run_item
from locarness.store import Store

TERMS = [
    {"address": "sym:app.src.ui.theme.colorblind_severity_ramp", "name": "colorblind_severity_ramp", "file": "app/src/ui/theme.rs",
     "kind": "function", "domain": "viewer", "start": 335, "end": 355},
    {"address": "sym:app.src.domain.issue.mod.Severity", "name": "Severity", "file": "app/src/domain/issue/mod.rs",
     "kind": "enum", "domain": "issues", "start": 7, "end": 15},
    {"address": "sym:docs.runbook.Severity", "name": "Severity", "file": "docs/runbook.md", "kind": "class", "domain": None},
    {"address": "sym:app.src.domain.issue.mod.Severity.label", "name": "Severity.label", "file": "app/src/domain/issue/mod.rs",
     "kind": "method", "domain": "issues", "start": 30, "end": 40},
]


def _shims(ws: Path, n: int, huge: bool = False):
    folder = ws / "_decision_graph" / "decisions"
    folder.mkdir(parents=True)
    for i in range(1, n + 1):
        head = f"D-{i:03d} [Theme] · RULE · " + ("a very long head " * 20 if huge else f"rule {i}")
        body = "refinement. " * 5000 if huge else ""
        (folder / f"d_{i:03d}.py").write_text(f'"""{head}\n\n{body}"""\nfrom typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n'
                                              f"    from app.src.ui.theme import colorblind_severity_ramp\n"
                                              + ("    from app.src.ui import theme\n" if huge else ""))


def test_find_names_each_definition_with_its_lines_domain_and_decisions(tmp_path):
    _shims(tmp_path, 7)
    answer = find_answer(TERMS, "2026-10-14", decision_index(tmp_path), "colorblind_severity_ramp")
    assert "- colorblind_severity_ramp (function) app/src/ui/theme.rs:335-355, domain viewer" in answer, (
        "FIND-hit: a definition's file and lines and its domain, from the vocabulary")
    assert "decisions: D-001 [Theme] · RULE · rule 1;" in answer and "and 2 more: D-006, D-007" in answer, "five decisions by head, the rest by id"
    severity = find_answer(TERMS, "2026-10-14", {}, "Severity")
    assert severity.index("mod.rs:7-15") < severity.index("docs/runbook.md"), "a source file's definition before a doc's"
    assert "Severity.label (method) app/src/domain/issue/mod.rs:30-40" in find_answer(TERMS, "", {}, "label")


def test_a_definitions_own_decisions_come_before_its_modules(tmp_path):
    """R-564: `_handle_player_spoke` on GameCodebase showed five module-wide heads and its own three only by id."""
    folder = tmp_path / "_decision_graph" / "decisions"
    folder.mkdir(parents=True)
    for i in range(1, 7):
        (folder / f"d_{i:03d}.py").write_text(f'"""D-{i:03d} · module rule {i}"""\nif TYPE_CHECKING:\n    from app.src.ui import theme\n')
    (folder / "d_900.py").write_text('"""D-900 · the ramp keeps six"""\nif TYPE_CHECKING:\n    from app.src.ui.theme import colorblind_severity_ramp\n')
    answer = find_answer(TERMS, "", decision_index(tmp_path), "colorblind_severity_ramp")
    assert "decisions: D-900 · the ramp keeps six; D-001" in answer, f"FIND-order: the definition's own decision first: {answer!r}"


def test_a_huge_decision_never_fills_the_answer(tmp_path):
    """R-556: GameCodebase's decisions with many refinements; the answer carries a cut head line, never the body."""
    _shims(tmp_path, 40, huge=True)
    many = [dict(TERMS[0], address=f"sym:app.src.ui.theme.T{i}.colorblind_severity_ramp", name=f"T{i}.colorblind_severity_ramp")
            for i in range(8)]  # eight definitions in the governed module, five long heads each: past the bound
    answer = find_answer(many, "2026-10-14", decision_index(tmp_path), "colorblind_severity_ramp")
    assert "refinement." not in answer and "…" in answer, "a cut head, never a body"
    assert len(answer) <= MAX_ANSWER and "answer cut at 2000 characters" in answer, "FIND-bound: the answer stays within its bound"


def test_a_miss_says_what_was_searched_and_the_closest_names():
    answer = find_answer(TERMS, "2026-10-14 17:13", {}, "colorblind_ramp")
    assert answer.startswith("no definition named `colorblind_ramp` among the 4 terms of the vocabulary (written 2026-10-14 17:13)")
    assert "closest: `colorblind_severity_ramp`" in answer, "FIND-miss: what was searched and the closest names (LOOKUP-1)"
    assert "never onboarded" in find_answer([], "", {}, "x") and find_answer(TERMS, "", {}, "").startswith("no name given")


def test_a_too_big_files_pointer_names_its_definitions_with_lines(tmp_path):
    (tmp_path / "src").mkdir()
    rust = "pub enum Severity {\n    Info,\n}\n\nimpl Severity {\n    pub fn label(self) -> &'static str {\n        \"x\"\n    }\n}\n" + "// pad\n" * 3000
    (tmp_path / "src" / "theme.rs").write_text(rust)
    answer = WholeView(tmp_path, ["src"], RunConfig(write_roots=["src"])).read("src/theme.rs", tmp_path / "src" / "theme.rs")
    assert answer.endswith("Definitions: Severity 1-3, Severity.label 6-8"), (
        f"DEFS-pointer: a too-big Rust file names its definitions with their lines: {answer[-120:]!r}")


def test_a_run_with_the_find_hook_offers_and_answers_find(tmp_path):
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    (ws / ".locarness").mkdir()
    (ws / ".locarness" / "vocabulary.json").write_text(json.dumps(TERMS))
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("T", "x", primary="expr", accept=TEST_CMD, budget=5, hooks=["find"])
    store.set_status(item, "approved")
    model = ScriptedModel([{"note": "x", "call": {"action": "find", "args": {"name": "Severity"}}},
                           {"note": "x", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    out = run_item(store, model, item, ws, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False))
    assert "- find(name: string)" in model.seen[0][0]["content"] or "find(" in model.seen[0][0]["content"]
    assert "app/src/domain/issue/mod.rs:7-15" in store.run_steps(out.run_id)[0]["result"], "FIND-run: the hook's action answers in a run"
    assert out.report["hooks"]["find"] == {"calls": 1, "misses": 0} and load_vocabulary(tmp_path) == ([], "")


def test_find_sees_a_definition_the_run_itself_added(tmp_path):
    """R-568: the vocabulary is written before the run; L9b's `find` could not see a function its own edit had added."""
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    (ws / ".locarness").mkdir()
    sheet = {"address": "sym:sheet.old_helper", "name": "old_helper", "file": "sheet/__init__.py", "kind": "function",
             "domain": "expr", "start": 1, "end": 2}
    (ws / ".locarness" / "vocabulary.json").write_text(json.dumps([sheet]))
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("T", "x", primary="expr", accept=TEST_CMD, budget=5, hooks=["find"])
    store.set_status(item, "approved")
    added = "\n\ndef fresh_helper(x):\n    return x\n"
    model = ScriptedModel([{"note": "x", "call": {"action": "append_file", "args": {"path": "sheet/__init__.py", "content": added}}},
                           {"note": "x", "call": {"action": "find", "args": {"name": "fresh_helper"}}},
                           {"note": "x", "call": {"action": "to_plan", "args": {"reason": "x"}}}])
    out = run_item(store, model, item, ws, RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False))
    start = (ws / "sheet" / "__init__.py").read_text().splitlines().index("def fresh_helper(x):") + 1
    answer = store.run_steps(out.run_id)[1]["result"]
    assert f"fresh_helper (function) sheet/__init__.py:{start}-{start + 1}, domain expr" in answer, (
        f"FIND-edited: `find` answers a name the run's own edit added, with its lines and its file's domain: {answer!r}")
    assert json.loads((ws / ".locarness" / "vocabulary.json").read_text()) == [sheet], "nothing written: the refresh for good waits for an accepted commit"


def test_a_proposed_domain_never_reaches_an_answer(tmp_path):
    """R-586: onboarding's unnamed proposal (`fivem_turn.py` in `decisions2`) would mislead; a named one is shown."""
    (tmp_path / ".locarness").mkdir()
    (tmp_path / ".locarness" / "vocabulary.json").write_text(json.dumps(TERMS))
    dom = tmp_path / ".locarness" / "DOMAINS.toml"
    dom.write_text('state = "proposed"\n\n[[domain]]\nid = "DOM-01"\n')
    terms, built = load_vocabulary(tmp_path)
    assert ", domain " not in find_answer(terms, built, {}, "colorblind_severity_ramp"), "DOMAIN-named: a proposed domain is left out"
    dom.write_text('state = "named"\n\n[[domain]]\nid = "DOM-01"\ntag = "viewer"\n')
    assert ", domain viewer" in find_answer(*load_vocabulary(tmp_path), {}, "colorblind_severity_ramp"), "a named domain is shown"

