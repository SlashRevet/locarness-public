"""D-124: BUDGET-1 on the product path, the budget follows the item's own goals file (locarness/budget.py)."""
import pytest

from locarness.budget import PER_GOAL, item_budget
from locarness.store import StoreError

CARGO = "cargo test --offline --no-fail-fast"


def _ws(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "goals_L1.rs").write_text("/// a\n#[test]\nfn g1() {}\n/// b\n#[test]\nfn g2() {}\n/// c\n#[test]\nfn g3() {}\n")
    (tmp_path / "tests" / "goals_L9a.rs").write_text("/// one\n#[test]\nfn g1_one() {}\n\n/// two\n#[test]\nfn g2_two() {}\n")
    (tmp_path / "tests" / "empty.rs").write_text("fn helper() {}\n")
    return tmp_path


def test_the_budget_follows_the_items_own_goals(tmp_path):
    ws = _ws(tmp_path)
    assert PER_GOAL == 2, "BUDGET-1 (D-079): two steps per goal"
    assert item_budget(20, ws, "tests/goals_L9a.rs", CARGO, ["prove", "minimap"]) == 24, (
        "BUDGET-own: 20 + 2 per goal of the item's own file (2 goals), never the earlier items' goals files")
    assert item_budget(20, ws, "", CARGO, ["prove"]) == 20, "no goals file named: the base budget, as before"


def test_a_goals_file_without_the_prove_hook_or_missing_or_without_goals_is_refused(tmp_path):
    ws = _ws(tmp_path)
    with pytest.raises(StoreError, match="needs the prove hook"):
        item_budget(20, ws, "tests/goals_L9a.rs", CARGO, ["minimap"])
    with pytest.raises(StoreError, match="not found"):
        item_budget(20, ws, "tests/goals_L9b.rs", CARGO, ["prove"])
    with pytest.raises(StoreError, match="not found"):
        item_budget(20, ws, "../outside.rs", CARGO, ["prove"])
    with pytest.raises(StoreError, match="states no goal"):
        item_budget(20, ws, "tests/empty.rs", CARGO, ["prove"])
