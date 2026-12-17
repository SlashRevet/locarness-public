"""D-127 step 6 (R-838, FOUNDATION §8 point 1): onboarding ends by showing goal 1's door, and never writes it (R-581)."""
import json

from test_onboard import _repo

from locarness import door
from locarness.cli import main
from locarness.onboard import run as run_unit

MINE = [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}]
OWN = {"hooks": {"PreToolUse": MINE, "SessionStart": MINE}, "permissions": {"allow": ["Bash(ls)"]}}  # the project's own hooks on both of the door's events


def test_the_closing_names_the_hooks_from_the_block_and_the_two_commands_when_they_are_not_installed(tmp_path):
    text = "\n".join(door.closing_lines(tmp_path))
    assert "SessionStart" in text and "PreToolUse" in text and all(tool in text for tool in door.MATCHER.split("|")), (
        "DOOR-closing-hooks: the events and every tool the matcher names are in the text, derived from hooks_block")
    assert "lc hooks install\n" in text + "\n" and "lc hooks install --write" in text, "DOOR-closing-commands: the command that shows and the one that writes"
    assert "uninstall" not in text and '"command"' not in text and "CLAUDE_PROJECT_DIR" not in text, "plain words, not the raw JSON"


def test_the_closing_says_so_when_the_hooks_are_installed_and_not_when_only_the_projects_own_hooks_or_one_event_are(tmp_path):
    path = tmp_path / ".claude" / "settings.json"
    path.parent.mkdir()
    path.write_text(json.dumps(door.with_hooks(OWN, "/x/lc")))
    done = door.closing_lines(tmp_path)
    assert len(done) == 1 and "is installed" in done[0] and "lc hooks uninstall --write" in done[0], f"DOOR-closing-installed: one line and the way back: {done}"
    path.write_text(json.dumps(OWN))
    assert "Not in this project yet" in "\n".join(door.closing_lines(tmp_path)), "DOOR-closing-ours: the project's own hooks are not the door's"
    one = door.with_hooks({}, "/x/lc")
    del one["hooks"]["PreToolUse"]
    path.write_text(json.dumps(one))
    assert "Not in this project yet" in "\n".join(door.closing_lines(tmp_path)), "DOOR-closing-partial: one of the two events is not the door installed"
    path.write_text("{ not json")
    bad = door.closing_lines(tmp_path)
    assert len(bad) == 1 and "cannot be read" in bad[0], "DOOR-closing-badjson: an unreadable settings file is said, not raised"


def _start(tmp_path, monkeypatch, capsys, settings=None):
    root = _repo(tmp_path, {"a.py": "def f():\n    return 1\n", "tests/test_a.py": "def test_f():\n    assert True\n"})
    if settings is not None:
        (root / ".claude").mkdir()
        (root / ".claude" / "settings.json").write_text(settings)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(root))
    monkeypatch.setenv("LOCARNESS_DB", str(tmp_path / "p.db"))
    monkeypatch.setattr(run_unit, "project_graph", lambda r: None)
    assert main(["start", "--initial"]) == 0
    return root, capsys.readouterr().out


def test_lc_start_initial_ends_with_the_door_and_leaves_claude_settings_untouched_or_absent(tmp_path, monkeypatch, capsys):
    root, out = _start(tmp_path / "a", monkeypatch, capsys)
    tail = out.split("written in")[1]
    assert "The door for Claude Code" in tail and "lc hooks install --write" in tail, "DOOR-closing-print: the report ends with the door's closing"
    assert not (root / ".claude").exists(), "DOOR-closing-readonly: with no settings file none is made (ONBOARD-readonly holds)"
    assert main(["start"]) == 0 and "The door" not in capsys.readouterr().out, "lc start without --initial is as it was"
    mine = json.dumps(OWN, indent=2) + "\n"
    root, out = _start(tmp_path / "b", monkeypatch, capsys, mine)
    assert (root / ".claude" / "settings.json").read_text() == mine and "Not in this project yet" in out, "DOOR-closing-readonly: the project's own settings are byte for byte as they were"
    installed = json.dumps(door.with_hooks(OWN, "/x/lc"), indent=2) + "\n"
    root, out = _start(tmp_path / "c", monkeypatch, capsys, installed)
    assert (root / ".claude" / "settings.json").read_text() == installed and "is installed in .claude/settings.json" in out.split("written in")[1], (
        "DOOR-closing-readonly: and so are settings that already hold the door")
