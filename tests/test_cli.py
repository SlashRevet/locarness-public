from locarness.cli import main


def test_cli_roundtrip(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("LOCARNESS_DB", str(tmp_path / "p.db"))
    assert main(["init"]) == 0
    assert main(["domain", "add", "auth", "Authentication", "--code"]) == 0
    assert main(["say", "auth", "First.\n\nSecond.", "--user"]) == 0
    assert main(["record", "add", "D", "Use argon2", "--domain", "auth", "--from", "auth.1-2"]) == 0
    assert main(["item", "add", "Refresh", "--goal", "g", "--primary", "auth", "--accept", "pytest"]) == 0
    assert main(["status", "P-001", "approved"]) == 0
    capsys.readouterr()
    assert main(["show", "D-001"]) == 0
    out = capsys.readouterr().out
    assert "worked_out_in--> #1" in out and "worked_out_in--> #2" in out
    assert main(["status", "P-001", "nonsense"]) == 2  # refused, not a crash
    assert main(["resolve", "AUTH.2"]) == 0
    assert "Second." in capsys.readouterr().out


def test_item_add_takes_hooks(tmp_path, monkeypatch):
    """D-108: a user project's goals need the prove hook on the item; the CLI could not set hooks before (D-049's names)."""
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("LOCARNESS_DB", str(tmp_path / "p.db"))
    from locarness.store import Store
    assert main(["init"]) == 0
    assert main(["domain", "add", "issues", "Issues", "--code"]) == 0
    assert main(["item", "add", "L1", "--goal", "g", "--primary", "issues", "--accept", "cargo test --offline --no-fail-fast", "--hooks", "prove,minimap"]) == 0
    store = Store(tmp_path / "p.db")
    item = store.db.execute("SELECT hooks, accept_cmd FROM plan_items ORDER BY rowid DESC LIMIT 1").fetchone()
    import json
    assert json.loads(item["hooks"]) == ["prove", "minimap"] and item["accept_cmd"] == "cargo test --offline --no-fail-fast", "CLI-hooks: the hooks reach the item"


def test_item_add_with_goals_sets_the_budget_and_stores_the_file(tmp_path, monkeypatch, capsys):
    """D-124: `--goals` names the item's own goals file; with the prove hook the budget gets two steps per goal."""
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("LOCARNESS_DB", str(tmp_path / "p.db"))
    from locarness.store import Store
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "goals_L1.rs").write_text("/// earlier\n#[test]\nfn g1() {}\n")
    (tmp_path / "tests" / "goals_L9a.rs").write_text("/// one\n#[test]\nfn g1() {}\n/// two\n#[test]\nfn g2() {}\n")
    assert main(["init"]) == 0
    assert main(["domain", "add", "issues", "Issues", "--code"]) == 0
    capsys.readouterr()
    assert main(["item", "add", "L9a", "--goal", "g", "--primary", "issues", "--accept", "cargo test --offline --no-fail-fast",
                 "--budget", "20", "--hooks", "prove,minimap", "--goals", "tests/goals_L9a.rs"]) == 0
    assert "budget 24: 20 + 2 per goal of tests/goals_L9a.rs" in capsys.readouterr().out
    row = Store(tmp_path / "p.db").db.execute("SELECT budget_steps, goals FROM plan_items ORDER BY rowid DESC LIMIT 1").fetchone()
    assert row["budget_steps"] == 24, "CLI-budget: the item's budget follows its own goals (D-124)"
    assert row["goals"] == "tests/goals_L9a.rs", "CLI-goals: the goals file reaches the item"
    assert main(["item", "add", "L9b", "--goal", "g", "--primary", "issues", "--accept", "cargo test", "--goals", "tests/goals_L9a.rs"]) == 2, "refused without the prove hook"

