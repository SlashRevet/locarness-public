"""ONBOARD-1 (D-107): the initial run on an existing project, unit by unit, on small projects built in tmp_path."""
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from locarness.graphstate import GRAPH
from locarness.sandbox import RUST_SANDBOX_IMAGE
from locarness.onboard import graph as graph_unit
from locarness.onboard.domains import DOMAINS_FILE, domains_toml, propose_domains, write_domains
from locarness.cli import main
from locarness.config import Config
from locarness.onboard import run as run_unit
from locarness.onboard.inventory import Finding, inventory, inventory_lines
from locarness.onboard.review import limits
from locarness.onboard.run import MARKER, OnboardError, initial_run, tree_snapshot
from locarness.store import Store
from locarness.onboard.src_user import DEFAULT_HEAD, parse_entries
from locarness.onboard.profile import profile_lines, project_profile
from locarness.onboard.shape import project_files, project_shape, shape_lines
from locarness.onboard.vocab import vocabulary


def _repo(tmp_path: Path, files: dict[str, str], ignore: str = "") -> Path:
    root = tmp_path / "proj"
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if ignore:
        (root / ".gitignore").write_text(ignore)
    for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"],
                 ["commit", "-qm", "initial: the project as it is"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    return root


def test_the_shape_reads_tracked_code_files_tests_and_decision_files(tmp_path):
    root = _repo(tmp_path, {"a.py": "x = 1\n", "src/lib.rs": "fn a() {}\n", "tests/t.rs": "#[test] fn t() {}\n",
                            "docs/DECISIONS.md": "**D-001** · 2026-01-01 · *x*\n", "target/junk.o": "o"}, ignore="target/\n")
    (root / "target" / "more.o").write_text("o")  # ignored output: never a tracked file
    shape = project_shape(root)
    assert "target/more.o" not in shape.files and "target/junk.o" not in shape.files, "ONBOARD-1 unit 1: git's tracked files only"
    assert shape.languages == {"rust": 2, "python": 1} and shape.main_language == "rust"
    assert shape.test_dirs == ("tests",), "ONBOARD-1 unit 1: the test directories"
    assert shape.decision_files == ("docs/DECISIONS.md",) and shape.commits == 1
    assert shape_lines(shape)[0].startswith("files tracked: 5; languages: rust 2, python 1")
    plain = tmp_path / "plain"
    (plain / "node_modules" / "x").mkdir(parents=True)
    (plain / "node_modules" / "x" / "i.js").write_text("")
    (plain / "m.py").write_text("")
    assert project_files(plain) == ["m.py"], "outside git the walk skips output folders"


def test_the_graph_unit_loads_an_existing_graph_and_never_raises(tmp_path, monkeypatch):
    root = _repo(tmp_path, {"a.py": "x = 1\n"})
    timeouts = []
    monkeypatch.setattr(graph_unit, "ensure_graph", lambda r, timeout=None: timeouts.append(timeout) and False)  # no build
    assert graph_unit.project_graph(root) is None, "no graph, no error"
    assert timeouts == [graph_unit.FIRST_BUILD_TIMEOUT] and graph_unit.FIRST_BUILD_TIMEOUT > 25, "ONBOARD-1 unit 2: a first build gets its own timeout"
    g = root / GRAPH
    g.parent.mkdir()
    g.write_text(json.dumps({"nodes": [{"id": "n", "source_file": "a.py"}], "links": []}))
    assert graph_unit.project_graph(root)["nodes"][0]["id"] == "n", "ONBOARD-1 unit 2: an existing graph is loaded"


def _rust_graph():
    files = [f"src/{m}.rs" for m in ("viewer", "render", "issues", "knowledge", "packs", "theme")]
    nodes = [{"id": f"n{i}", "label": Path(f).name, "source_file": f, "community": i} for i, f in enumerate(files)]
    nodes += [{"id": "n0_open", "label": "open()", "source_file": files[0], "community": 0},
              {"id": "n0_priv", "label": "_scan()", "source_file": files[0], "community": 0},
              {"id": "n2_cls", "label": "Issue", "source_file": files[2], "community": 2},
              {"id": "n2_m", "label": ".dedupe()", "source_file": files[2], "community": 2}]
    links = [{"source": "n0", "target": "n1", "relation": "calls"}] * 3 + [{"source": "n2", "target": "n3", "relation": "calls"}] * 2
    links += [{"source": "n4", "target": "n5", "relation": "calls"}, {"source": "n2_cls", "target": "n2_m", "relation": "method"}]
    return files, {"nodes": nodes, "links": links}


def test_the_domain_proposal_covers_a_foreign_projects_code_and_is_only_a_proposal(tmp_path):
    files, graph = _rust_graph()
    root = _repo(tmp_path, {**{f: "fn a() {}\n" for f in files}, "src/orphan.rs": "", "tests/t.rs": "#[test] fn t() {}\n"})
    shape = project_shape(root)
    proposal = propose_domains(graph, shape, target=3)
    assert sorted(map(len, proposal.groups)) == [2, 2, 2] and proposal.uncovered == ["src/orphan.rs"], "MAP-3: the gap is listed"
    assert all(not t.startswith("tests") for t in proposal.tags) and len(set(proposal.tags)) == 3, proposal.tags
    assert proposal.tag_of("src/viewer.rs") == proposal.tag_of("src/render.rs")
    text = domains_toml(proposal)
    assert 'state = "proposed"' in text, "ONBOARD-1 unit 3: a proposal, never named by code"
    assert text.count("[[domain]]") == 3 and 'name = ""' in text and "src/orphan.rs" in text
    assert write_domains(root, proposal) == root / DOMAINS_FILE and (root / DOMAINS_FILE).read_text() == text


def test_the_vocabulary_lists_public_symbols_as_addresses_with_kinds(tmp_path):
    files, graph = _rust_graph()
    root = _repo(tmp_path, {**{f: "fn a() {}\n" for f in files}, "pkg/mod.py": "class K:\n    def m(self): pass\n\ndef f():\n    pass\n\ndef _h():\n    pass\n"})
    shape = project_shape(root)
    terms = vocabulary(root, graph, set(shape.files), propose_domains(graph, shape, target=3))
    addresses = {t.address: t for t in terms}
    assert "sym:src.viewer.open" in addresses and addresses["sym:src.viewer.open"].kind == "function"
    assert "sym:src.issues.Issue.dedupe" in addresses and addresses["sym:src.issues.Issue.dedupe"].kind == "method"
    assert addresses["sym:src.viewer._scan"].private and addresses["sym:pkg.mod._h"].private, "R-562: a private name is kept, marked"
    assert not addresses["sym:src.viewer.open"].private and not any(a.endswith("__init__") for a in addresses)
    assert addresses["sym:pkg.mod.K.m"].kind == "method" and addresses["sym:pkg.mod.f"].kind == "function", "Python kinds from contracts"
    assert not any(t.name.endswith(".rs") for t in terms), "no file node is a term"
    assert addresses["sym:src.viewer.open"].domain is not None, "a term carries its proposed domain"


def test_the_profile_reads_the_manifest_the_readme_and_the_test_command(tmp_path):
    rust = _repo(tmp_path / "r", {"Cargo.toml": '[package]\nname = "rust_project"\ndescription = "Offline-first log viewer"\n\n[[bin]]\nname = "rust_project"\n',
                                  "README.md": "# RustProject\n\n<p>badge</p>\n\nOffline-first universal log viewer.\nIt opens any log.\n\n## Status\n",
                                  "docs/guide.md": "# g\n", "src/main.rs": "fn main() {}\n"})
    prof = project_profile(rust, project_shape(rust))
    assert (prof.name, prof.description, prof.entry_points) == ("rust_project", "Offline-first log viewer", ("rust_project",))
    assert prof.readme_title == "RustProject" and prof.readme_lead == "Offline-first universal log viewer. It opens any log."
    assert prof.test_command == "cargo test", "ONBOARD-1 unit 1: the acceptance command"
    assert prof.docs == ("README.md", "docs/guide.md") and profile_lines(prof)[0].startswith("project: rust_project; description: Offline-first log viewer")
    py = _repo(tmp_path / "p", {"pyproject.toml": '[project]\nname = "sheet"\n[project.scripts]\nsh = "sheet.cli:main"\n', "sheet/a.py": "", "tests/t.py": ""})
    prof = project_profile(py, project_shape(py))
    assert prof.test_command == "python3 -m unittest discover -s tests -t ." and prof.entry_points == ("sh",) and prof.name == "sheet"
    bare = _repo(tmp_path / "b", {"README.md": "no heading\n", "m.py": ""})
    prof = project_profile(bare, project_shape(bare))
    assert prof.name is None and prof.readme_title is None and prof.test_command.startswith("python3 -m unittest"), "missing pieces stay None"


ROOT = Path(__file__).resolve().parents[1]


def test_the_user_source_parses_this_repositorys_log_and_a_foreign_head_by_config(tmp_path):
    log = (ROOT / "docs" / "DECISIONS.md").read_text()
    entries, unparsed = parse_entries(log, DEFAULT_HEAD)
    heads = len(re.findall(r"^\*\*D-\d{3}\*\* · ", log, re.M))
    assert len(entries) == heads >= 107 and unparsed == [], "every entry of this repository's log, none left over"
    last = re.findall(r"^\*\*(D-\d{3})\*\* · ", log, re.M)[-1]
    assert entries[0][0] == "D-001" and entries[-1][0] == last, "the first and the last head of the log, whatever the log's length"
    assert any(e[0] == "D-107" and "ONBOARD-1" in e[1] for e in entries), "D-107's title is read from its head line"
    foreign = ("- **D-913 · [Architecture/Prompts] · DECISION · does the prompt trim proceed by tiers?**\n  body line\n"
               "  - **D-913#2** a child claim, not a head\n- **D-002 · [Architecture] · RULE · where does configuration live?**\n")
    head = r"^- \*\*(?P<id>D-\d+) · \[[^\]]*\] · [A-Z]+ · (?P<title>[^*]+)\*\*"
    entries, unparsed = parse_entries(foreign, head)
    assert [(e[0], e[1]) for e in entries] == [("D-913", "does the prompt trim proceed by tiers?"), ("D-002", "where does configuration live?")]
    assert unparsed == [3], "ONBOARD-1 unit 5: unparsed lines are counted, never guessed"
    assert "body line" in entries[0][2] and entries[0][3] == 1
    try:
        parse_entries(foreign, r"^- \*\*D-\d+")
        raise AssertionError("a head without an id group must be refused")
    except ValueError:
        pass


def test_the_test_git_and_comment_sources_are_candidates_with_their_source(tmp_path):
    assert Finding("git", "t", "b", "r").confirmed is False, "ONBOARD-1 unit 5: a candidate binds nothing until the owner confirms it"
    root = _repo(tmp_path, {
        "pkg/a.py": "x = 1  # deliberately a constant, because the config has no field for it\n# a plain comment\n",
        "src/lib.rs": "// never block the UI thread here\nfn a() {}\n// comment without a reason\n",
        "tests/test_a.py": "class T:\n    def test_one(self):\n        \"\"\"D-001 pins the constant.\"\"\"\n        assert True, \"the constant stays 1 (D-001)\"\n\ndef test_two():\n    pass\n",
        "tests/t.rs": "#[test]\nfn first() {}\n\n#[test]\n#[ignore]\nfn second() {}\n#[test] fn third() {}\n",
        "docs/DECISIONS.md": "**D-001** · 2026-01-01 · *the constant is 1*\nbody\n"})
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "Use argon2 instead of scrypt\n\nBecause scrypt was slow on the 5080."], cwd=root, check=True)
    shape = project_shape(root)
    inv = inventory(root, shape, "docs/DECISIONS.md", DEFAULT_HEAD)
    assert inv.counts == {"user": 1, "codified": 0, "test": 2, "git": 1, "comment": 2}, inv.counts  # D-216: one candidate per test file, five tests in two files
    assert inv.units["test"] == 5
    by = {f.source: [x for x in inv.findings if x.source == f.source] for f in inv.findings}
    assert by["user"][0].confirmed and by["user"][0].foreign_id == "D-001" and by["user"][0].title == "the constant is 1"
    assert all(not f.confirmed for s, fs in by.items() if s != "user" for f in fs)
    tests = {f.ref: f for f in by["test"]}
    assert set(tests) == {"tests/t.rs", "tests/test_a.py"} and tests["tests/t.rs"].title == "pinned by 3 tests: first, second, third", tests["tests/t.rs"].title
    assert "- T.test_one: D-001 pins the constant.; the constant stays 1 (D-001) (names D-001)" in tests["tests/test_a.py"].body and tests["tests/test_a.py"].units == 2
    git = by["git"][0]
    assert git.title == "Use argon2 instead of scrypt" and git.body.startswith("Use argon2 instead of scrypt") and len(git.ref) == 10
    refs = sorted(f.ref for f in by["comment"])
    assert refs == ["pkg/a.py:1", "src/lib.rs:1"] and inv.comment_total == 2 and inv.git_total == 1
    assert inventory_lines(inv)[1] == "candidates: 2 test files pinning 5 tests, 1 of 1 commits with a reason, 2 of 2 comment blocks with a reason"


def _project(tmp_path):
    root = _repo(tmp_path, {
        "README.md": "# Sheet\n\nA small sheet engine.\n",
        "pkg/a.py": "x = 1  # deliberately a constant, because the config has no field for it\n\ndef f():\n    pass\n",
        "pkg/b.py": "def g():\n    pass\n",
        "src/lib.rs": "// never block the UI thread here\nfn a() {}\n",
        "tests/test_a.py": "def test_two():\n    assert True, 'pins f (D-001)'\n",
        "docs/DECISIONS.md": "**D-001** · 2026-01-01 · *the constant is 1*\nbody\n"})
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "Use argon2 instead of scrypt"], cwd=root, check=True)
    files = ["pkg/a.py", "pkg/b.py", "src/lib.rs"]
    graph = {"nodes": [{"id": f"n{i}", "label": Path(f).name, "source_file": f, "community": i} for i, f in enumerate(files)]
             + [{"id": "s0", "label": "f()", "source_file": "pkg/a.py", "community": 0}],
             "links": [{"source": "n0", "target": "n1", "relation": "calls"}]}
    return root, graph


def test_the_initial_run_records_its_findings_and_writes_only_its_own_folders(tmp_path, monkeypatch):
    root, graph = _project(tmp_path)
    monkeypatch.setattr(run_unit, "project_graph", lambda r: graph)
    before = tree_snapshot(root)
    store = Store(tmp_path / "p.db")
    report = initial_run(root, store, Config(root))
    assert tree_snapshot(root) == before and (root / MARKER).is_file() and json.loads((root / MARKER).read_text())["decision"] == "D-107"
    assert (root / ".locarness" / "DOMAINS.toml").is_file() and (root / ".locarness" / "vocabulary.json").is_file()
    assert report.counts == {"user": 1, "test": 1, "git": 1, "comment": 2}, report.counts
    user = store.records(kind="D", status="active")
    assert len(user) == 1 and user[0].author == "user" and user[0].title == "the constant is 1" and "their id D-001" in user[0].body
    candidates = store.records(kind="D", status="open")
    assert len(candidates) == 4 and all(c.author == "code" for c in candidates) and all(c.body.startswith("source: ") for c in candidates)
    assert len(store.records(kind="EV")) >= 4 + 1 and len(store.records(kind="Q")) >= 2, "facts and limits as EV, the review as Q"
    links = store.db.execute("SELECT from_id, to_id, type FROM links").fetchall()
    assert any(l["to_id"] == "file:docs/DECISIONS.md" and l["type"] == "touches" for l in links), "a finding touches its file"
    assert any(l["type"] == "evidence_for" and l["from_id"].startswith("#") for l in links), "the report's block is evidence for its records"
    blocks = store.chat()
    assert len(blocks) >= 5 and all(b.tag == "onboard" and b.anchor for b in blocks), "ANC-1: the first anchors"
    assert any("to review:" == line for line in report.lines()) and any("confirm or reject 4 candidates" in r for r in report.review)
    def stray(root_, terms):
        (root_ / "stray.txt").write_text("x")
        return root_ / "x"
    monkeypatch.setattr(run_unit, "write_vocabulary", stray)
    with pytest.raises(OnboardError, match="ONBOARD-1: the initial run writes only") as e:
        initial_run(root, Store(tmp_path / "q.db"), Config(root))
    assert "stray.txt" in str(e.value)


def test_the_review_names_the_limits_of_a_rust_project_and_lc_start_refuses_without_an_initial_run(tmp_path, monkeypatch, capsys):
    root = _repo(tmp_path, {"Cargo.toml": '[package]\nname = "rust_project"\n', "src/main.rs": "fn main() {}\n", "tests/t.rs": "#[test]\nfn t() {}\n"})
    shape = project_shape(root)
    lim = limits(shape, project_profile(root, shape))
    assert any("Python only" in x for x in lim), "ONBOARD-1 unit 7: the Python-only limit"
    assert any("no cargo" in x and RUST_SANDBOX_IMAGE in x for x in lim) and lim[0].startswith("MAP-9"), "the image limit names the Rust image (D-108)"
    assert not any("digest" in x and "cargo test" in x for x in lim), "D-108: cargo test has its own digest, so the digest limit is not a limit on a Rust project"
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(root))
    monkeypatch.setenv("LOCARNESS_DB", str(tmp_path / "p.db"))
    monkeypatch.setattr(run_unit, "project_graph", lambda r: None)
    try:
        main(["start"])
        refused = False
    except SystemExit as e:
        refused = "lc start refuses without an initial run" in str(e)
    assert refused, "ONBOARD-1: lc start refuses without an initial run"
    assert main(["start", "--initial"]) == 0
    out = capsys.readouterr().out
    assert "to review:" in out and "limit: the sandbox image" in out and "domain proposal: 0 groups (none: no graph)" in out
    assert main(["start"]) == 0 and "not built yet" in capsys.readouterr().out
