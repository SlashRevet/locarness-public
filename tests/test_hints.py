"""Tests for externalized pluggable hints (`locarness/hints.py`)."""
from __future__ import annotations

from pathlib import Path

from locarness.editcheck import ANCHORED_REGEX, DROPPED_CODE, VARARG_SIG_CHANGE, edit_hints
from locarness.hints import HINTS_FILE, load_task_hints


def test_custom_toml_rule_fires_only_on_newly_introduced_match(tmp_path: Path) -> None:
    hints_file = tmp_path / HINTS_FILE
    hints_file.parent.mkdir(parents=True, exist_ok=True)
    hints_file.write_text(
        '[[rule]]\n'
        'id = "NO-EVAL"\n'
        'glob = "*.py"\n'
        'pattern = "\\\\beval\\\\("\n'
        'message = "Do not call eval() directly; parse expressions safely."\n',
        encoding="utf-8",
    )
    hints = edit_hints("x = 1\n", "x = eval('1+1')\n", "app.py", ws=tmp_path)
    assert any(h.code == "NO-EVAL" and "eval()" in h.text for h in hints)
    # Already present before -> no repeated noise
    assert not any(h.code == "NO-EVAL" for h in edit_hints("x = eval('1')\n", "x = eval('2')\n", "app.py", ws=tmp_path))


def test_load_task_hints_from_toml_and_markdown(tmp_path: Path) -> None:
    hints_file = tmp_path / HINTS_FILE
    hints_file.parent.mkdir(parents=True, exist_ok=True)
    hints_file.write_text('[[task_hint]]\ntext = "Support unlimited column indices."\n', encoding="utf-8")
    extra = tmp_path / "planner_hints.md"
    extra.write_text("# Hints\n- Keep Neg in refs_in\n- Do not anchor token regexes with $\n", encoding="utf-8")
    loaded = load_task_hints(tmp_path, "planner_hints.md")
    assert loaded == [
        "Support unlimited column indices.",
        "Keep Neg in refs_in",
        "Do not anchor token regexes with $",
    ]


def test_builtin_pluggable_hints_still_exported_and_active() -> None:
    src = 'import re\n_R = re.compile(r"^[a-z]+$")\ndef f(s):\n    return _R.match(s, 0)\n'
    codes = {h.code for h in edit_hints(None, src, "tok.py")}
    assert ANCHORED_REGEX in codes
    assert VARARG_SIG_CHANGE and DROPPED_CODE


def test_return_arity_changed_warns_with_callers(tmp_path: Path) -> None:
    from locarness.hints import RETURN_ARITY
    (tmp_path / "caller.py").write_text("from refs import parse_ref\nc, r = parse_ref('A1')\n", encoding="utf-8")
    before = "def parse_ref(name: str):\n    return 0, 0\n"
    after = "def parse_ref(name: str):\n    return 0, 0, False, False\n"
    hints = edit_hints(before, after, "refs.py", ws=tmp_path)
    assert any(h.code == RETURN_ARITY and "2 values to 4 values" in h.text and "caller.py" in h.text for h in hints)
    assert not any(h.code == RETURN_ARITY for h in edit_hints(before, before, "refs.py", ws=tmp_path))
