"""D-128 (R-593…R-598): onboarding recognises a project's own codification and only reads it."""
import subprocess
import tomllib
from pathlib import Path

from locarness.config import Config
from locarness.onboard import run as run_unit
from locarness.onboard.run import initial_run, tree_snapshot
from locarness.onboard.src_user import choose_head
from locarness.store import Store

LOG = """# Decision log

- **D-044 · [Architecture] · RULE · should the turn pipeline be replay-deterministic?**
  Yes: every turn replays from its record.

- **D-050 · [Process] · DECISION · who validates a fix?**
  The owner, by hand.
"""
SHIM = '"""{id} [Architecture] · RULE · {title}"""\nfrom typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from app.turn import replay\n'
FAMILIES = """if TYPE_CHECKING:
    import app.turn
    import app.money

class DOM_01:
    NAME = 'turn-pipeline'
"""


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    files = {"app/turn.py": "def replay():\n    return 1\n", "app/money.py": "def lend():\n    return 2\n", "app/other.py": "X = 1\n",
             "docs/DECISION_LOG.md": LOG, "_decision_graph/families.py": FAMILIES,
             "_decision_graph/decisions/d_044.py": SHIM.format(id="D-044", title="replay-deterministic"),
             "_decision_graph/decisions/d_099.py": SHIM.format(id="D-099", title="only a shim")}
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    return root


def test_the_codification_becomes_decisions_and_named_domains_and_the_project_is_only_read(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    monkeypatch.setattr(run_unit, "project_graph", lambda r: None)
    before = tree_snapshot(root)
    store = Store(tmp_path / "p.db")
    initial_run(root, store, Config(root))
    assert tree_snapshot(root) == before, "R-598: the project's own files are only read"
    active = {r.title: r for r in store.records(kind="D", status="active")}
    log = next(r for t, r in active.items() if "replay-deterministic" in t)
    assert "their id D-044" in log.body and store.decisions_touching(["app/turn.py"]) == sorted(
        r.id for r in active.values() if "D-044" in r.body or "D-099" in r.body), "CODIFIED-merge: one record per id, the log's text and the shim's files"
    assert len([r for r in active.values() if "their id D-044" in r.body]) == 1
    only_shim = [r for r in active.values() if "their id D-099" in r.body]
    assert len(only_shim) == 1 and "_decision_graph/decisions/d_099.py" in only_shim[0].body, "CODIFIED-shims: a shim's decision, citing the shim"
    doms = tomllib.loads((root / ".locarness" / "DOMAINS.toml").read_text())
    assert doms["state"] == "named" and doms["domain"][0]["name"] == "turn-pipeline", "FAMILIES-named: the project's families are the named domains"
    assert doms["domain"][0]["globs"] == ["app/turn.py", "app/money.py"] and not any(
        g.startswith("_decision_graph/") for d in doms["domain"] for g in d["globs"])
    assert "_decision_graph/decisions" not in (root / ".locarness" / "DOMAINS.toml").read_text(), "RUN-families: the codification is no domain's code, not even uncovered"


def test_the_codified_option_makes_the_shims_candidates(tmp_path, monkeypatch):
    """R-594: confirmed by default, candidates when the user chooses so later."""
    root = _repo(tmp_path)
    monkeypatch.setattr(run_unit, "project_graph", lambda r: None)
    cfg = Config(root)
    cfg.decisions_codified = "candidates"
    store = Store(tmp_path / "p.db")
    initial_run(root, store, cfg)
    shim = [r for r in store.records(kind="D") if "their id D-099" in (r.body or "")]
    assert len(shim) == 1 and shim[0].status == "open", "CODIFIED-candidates: the option imports the shims as candidates"


def test_the_log_shape_is_chosen_by_how_many_entries_it_reads():
    assert choose_head(LOG)[0] == "game_codebase", "HEAD-choice: the known shape that reads the most entries"
    assert choose_head("**D-001** · 2026-10-01 · *one*\n")[0] == "locarness"
