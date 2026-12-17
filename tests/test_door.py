"""D-127: goal 1's door, the hooks and `lc find` Locarness gives Claude in a project it onboards (locarness/door.py,
locarness/cli_door.py)."""
import io
import json

from locarness import cli_door, door
from locarness.governing import Lookup
from locarness.store import Store

TERMS = [{"address": "sym:app.theme.colorblind_ramp", "name": "colorblind_ramp", "file": "app/theme.py", "kind": "function",
          "domain": "ui", "start": 3, "end": 9, "private": False}]


def _project(tmp_path, shims: bool = True):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "theme.py").write_text("x = 1\n")
    (tmp_path / ".locarness").mkdir()
    (tmp_path / ".locarness" / "vocabulary.json").write_text(json.dumps(TERMS))
    (tmp_path / ".locarness" / "DOMAINS.toml").write_text('state = "named"\n\n[[domain]]\nid = "DOM-01"\ntag = "ui"\n')
    if shims:
        d = tmp_path / "_decision_graph" / "decisions"
        d.mkdir(parents=True)
        d.joinpath("d_044.py").write_text('"""D-044 [Theme] · RULE · the ramp keeps six"""\nif TYPE_CHECKING:\n    from app.theme import colorblind_ramp\n')
    return tmp_path


def test_a_read_brings_the_files_decisions_once(tmp_path):
    root, seen = _project(tmp_path), set()
    payload = {"tool_name": "Read", "tool_input": {"file_path": str(tmp_path / "app" / "theme.py")}}
    assert door.pre_tool_use(payload, root, seen) == "[DECISIONS for app/theme.py] D-044 · [Theme] · RULE · the ramp keeps six", (
        "DOOR-file: the file's codified decisions before Claude reads it, titled from the shim (GOV-heads)")
    assert door.pre_tool_use(payload, root, seen) == "", "once per file per session"
    assert Lookup(root).for_path("app/theme.py")[0].title == "[Theme] · RULE · the ramp keeps six"


def test_without_shims_the_stores_confirmed_decisions_answer(tmp_path):
    """R-582: codified shims win where a project has them; else the decisions the owner confirmed, with their files."""
    root = _project(tmp_path, shims=False)
    store = Store(root / ".locarness" / "project.db")
    store.add_domain("ui", "UI", kind="code")
    did = store.add_record("D", "Six colours stay in the ramp", domains=["ui"], author="user")
    store.link(did, "file:app/theme.py", "touches")
    assert door.decisions_for(root, "app/theme.py") == [(did, "Six colours stay in the ramp")], "DOOR-store: the store's decisions by file"


def test_a_grep_for_a_known_name_brings_finds_answer(tmp_path):
    root, seen = _project(tmp_path), set()
    text = door.pre_tool_use({"tool_name": "Grep", "tool_input": {"pattern": "colorblind_ramp"}}, root, seen)
    assert text.startswith("[FIND] `colorblind_ramp` is defined at:\n- colorblind_ramp (function) app/theme.py:3-9, domain ui"), (
        f"DOOR-grep: a grep for a known name gets find's answer: {text!r}")
    assert "D-044" in text and door.pre_tool_use({"tool_name": "Grep", "tool_input": {"pattern": "nothing_here"}}, root, seen) == ""
    assert door.pre_tool_use({"tool_name": "Grep", "tool_input": {"pattern": "fn .*ramp"}}, root, seen) == "", "a regex is not a name"


def test_the_session_start_says_what_the_project_holds(tmp_path):
    text = door.session_start(_project(tmp_path))
    assert text.startswith(f"[LOCARNESS] {tmp_path.name}: 1 domains, 1 codified decisions, a vocabulary of 1 names") and "`lc find NAME`" in text, (
        f"DOOR-start: the register names the project's domains, decisions and vocabulary: {text!r}")


def test_lc_find_and_the_hook_are_thin_and_fail_open(tmp_path, monkeypatch, capsys):
    root = _project(tmp_path)
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(root))
    assert cli_door.cmd_find(type("A", (), {"name": "colorblind_ramp"})()) == 0
    assert "app/theme.py:3-9" in capsys.readouterr().out, "CLI-find: `lc find` prints find's answer"
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert cli_door.cmd_hook(type("A", (), {"event": "pre-tool-use"})()) == 0 and capsys.readouterr().out == "", (
        "HOOK-failopen: a broken payload prints nothing and exits 0")
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "app/theme.py"}, "session_id": str(tmp_path)})))
    cli_door.cmd_hook(type("A", (), {"event": "pre-tool-use"})())
    out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["additionalContext"].startswith("[DECISIONS for app/theme.py] D-044")


def test_install_keeps_the_projects_own_hooks_and_uninstall_removes_only_ours():
    own = {"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 tools/guard.py"}]}]}}
    installed = door.with_hooks(own, "/opt/locarness/.venv/bin/lc")
    pre = installed["hooks"]["PreToolUse"]
    assert pre[0]["hooks"][0]["command"] == "python3 tools/guard.py" and installed["model"] == "x", "INSTALL-merge: the project's own hooks stay"
    assert pre[1]["matcher"] == door.MATCHER and "lc hook pre-tool-use" in pre[1]["hooks"][0]["command"]
    assert "lc hook session-start" in installed["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert door.with_hooks(installed, "/opt/locarness/.venv/bin/lc") == installed, "installing twice adds nothing"
    assert door.without_hooks(installed) == own, "uninstall removes exactly the door's hooks"


def test_bash_greps_and_reads_reach_the_door_for_the_project_they_touch(tmp_path):
    """R-587: the owner's clone session searched with `grep` in Bash 39 times and never called the Grep tool, and worked in
    another repository reached by `cd`; the door now reads Bash and answers each path for its own project."""
    (tmp_path / "clone").mkdir()
    (tmp_path / "other").mkdir()
    root, other = _project(tmp_path / "clone"), _project(tmp_path / "other")
    (tmp_path / "plain").mkdir()
    (tmp_path / "plain" / "x.py").write_text("y = 1\n")
    seen = set()
    grep = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "grep -rn colorblind_ramp app/ | head -5"}, "cwd": str(root)}, root, seen)
    assert grep.startswith("[FIND] `colorblind_ramp` is defined at:"), f"DOOR-bash: a grep in Bash for a known name gets find's answer: {grep!r}"
    read = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "sed -n '1,5p' app/theme.py"}, "cwd": str(root)}, root, seen)
    assert read.startswith("[DECISIONS for app/theme.py] D-044"), "a file read in Bash brings its decisions"
    far = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": f'O="{other}"; cd $O && cat app/theme.py'}, "cwd": str(root)}, root, seen)
    assert far.startswith("[DECISIONS for other/app/theme.py] D-044"), f"DOOR-root: a path answered for its own onboarded project: {far!r}"
    plain = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": f"cd {tmp_path / 'plain'} && cat x.py && grep -n y x.py"}}, root, seen)
    assert plain == "", "a folder Locarness never onboarded gets nothing"
    assert door.bash_subjects("git grep -n -e parse_word -- app", tmp_path)[1] == [("parse_word", tmp_path, ())]
    assert door.bash_subjects("grep -A 3 'fn .*(' x.rs", tmp_path) == ([], []), "a regex pattern is not a name"


def test_the_installed_matcher_covers_every_tool_the_door_reads():
    """The owner's second clone session: the door read Bash since R-587, but the installed matcher left Bash out, so no
    Bash call reached it (end to end, N1)."""
    matched = set(door.hooks_block("/x/lc")["PreToolUse"][0]["matcher"].split("|"))
    assert {*door.EDITS, *door.SEARCHES, *door.SHELLS} <= matched, "MATCHER-all: the hook's matcher names every tool the door reads"



def test_a_grep_of_several_names_answers_the_known_ones_at_most_three(tmp_path):
    """R-590: the second session's 11 greps were alternations (`a\\s*=\\|b\\s*=\\|…`), none a plain name."""
    assert door.pattern_names(r"_relevance\s*=\|colorblind_ramp\s*=\|def \|fn .*(") == ["_relevance", "colorblind_ramp", "def"], (
        "DOOR-alternation: each named alternative is a name searched for, a regex part left out")
    root = _project(tmp_path)
    text = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": r'grep -n "_relevance\s*=\|colorblind_ramp\s*=" app/theme.py'},
                              "cwd": str(root)}, root, set())
    assert "[FIND] `colorblind_ramp` is defined at:" in text and text.count("[FIND]") == 1, "the known name answered, the unknown one not"


def test_a_grep_answer_skips_fields_and_keeps_to_the_greps_paths(tmp_path):
    """R-592: the third session's noise: `trust` matched a field of another class, `lend` a test-harness helper."""
    root = _project(tmp_path)
    (root / "tools").mkdir()
    (root / "tools" / "harness.py").write_text("def lend(): pass\n")
    (root / "app" / "money.py").write_text("def lend(): pass\n")
    extra = [{"address": "sym:app.ctx.Situation.trust", "name": "Situation.trust", "file": "app/ctx.py", "kind": "field", "domain": None},
             {"address": "sym:tools.harness.lend", "name": "lend", "file": "tools/harness.py", "kind": "function", "domain": None, "start": 1, "end": 1},
             {"address": "sym:app.money.lend", "name": "lend", "file": "app/money.py", "kind": "function", "domain": None, "start": 1, "end": 1}]
    (root / ".locarness" / "vocabulary.json").write_text(json.dumps(TERMS + extra))
    text = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": r'grep -n "trust\|lend" app/money.py'}, "cwd": str(root)}, root, set())
    assert "Situation.trust" not in text and "tools/harness.py" not in text and "app/money.py:1-1" in text, (
        f"DOOR-scope: no fields, only the grep's own paths: {text!r}")

