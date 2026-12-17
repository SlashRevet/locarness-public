"""D-127 step 7 (R-865): what a shell command or the Grep tool reads. A grep that filters another command's output searches no code; a file
given to grep or rg is a file being read, as `cat` reads it; a folder is not. The class covers every command the door reads in Bash."""
from test_door import _project

from locarness import door
from locarness.store import Store


def _confirmed(tmp_path):
    root = _project(tmp_path, shims=False)
    store = Store(root / ".locarness" / "project.db")
    store.add_domain("ui", "UI", kind="code")
    rid = store.add_record("D", "Six colours stay in the ramp", domains=["ui"], author="user")
    store.link(rid, "file:app/theme.py", "touches")
    return root, rid


def _subjects(cmd, base):
    files, names = door.bash_subjects(cmd, base)
    return [p.name for p in files], [n for n, _, _ in names]


def test_a_grep_that_filters_a_pipe_searches_no_code_and_a_grep_with_a_path_still_does(tmp_path):
    root, _ = _confirmed(tmp_path)
    assert _subjects('cargo test 2>&1 | grep -E "^test result|FAILED|failed|^error|Running"', root) == ([], []), (
        "DOOR-piped: a grep fed by a pipe and naming no path searches no code, its pattern is no name")
    for piped in ("make | rg error", "make |& grep error", "git log | egrep -n error", "make | head -5 | grep error"):
        assert _subjects(piped, root)[1] == [], f"DOOR-piped: every grep-like command, every pipe: {piped}"
    assert _subjects("make | grep error app/theme.py", root) == (["theme.py"], ["error"]), "DOOR-piped: a pipe and a path: the path is what it searches"
    assert _subjects("make || grep error", root)[1] == ["error"] and _subjects("make; grep error", root)[1] == ["error"] and _subjects("make && grep error", root)[1] == ["error"], (
        "DOOR-piped: `||`, `;` and `&&` feed nothing into a grep")
    assert _subjects("grep -rn ramp app", root) == ([], ["ramp"]), "a grep of a folder, not piped, is as before"


def test_a_file_given_to_grep_or_rg_is_read_and_a_folder_is_not(tmp_path):
    root, rid = _confirmed(tmp_path)
    assert _subjects('grep -n "ramp" app/theme.py', root) == (["theme.py"], ["ramp"]), "DOOR-grep-file: the file is read and the name looked up"
    assert _subjects("rg -n ramp app/theme.py", root)[0] == ["theme.py"] and _subjects("egrep ramp app/theme.py", root)[0] == ["theme.py"], "DOOR-grep-file: rg and egrep too"
    assert _subjects("git grep -n ramp -- app/theme.py", root)[0] == ["theme.py"], "DOOR-grep-file: git grep too"
    assert _subjects("grep -rn ramp app", root)[0] == [] and _subjects("grep ramp missing.py", root)[0] == [], "DOOR-grep-file: a folder, or a file that is not there, is not read"
    assert _subjects("cat app/theme.py | grep ramp", root) == (["theme.py"], []), "the reader reads, the piped grep adds nothing"
    seen: set[str] = set()
    line = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": 'grep -n "stack\\|Stack" app/theme.py'}}, root, seen)
    assert line.startswith("[DECISIONS for app/theme.py] " + rid), f"DOOR-grep-file: the decision arrives at a grep of the file: {line!r}"
    again = door.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "grep -n x app/theme.py"}}, root, seen)
    assert "[DECISIONS" not in again, "once per file per session, as for cat"


def test_the_grep_tool_with_a_file_path_reads_that_file_and_with_a_folder_does_not(tmp_path):
    root, rid = _confirmed(tmp_path)
    file_call = {"tool_name": "Grep", "tool_input": {"pattern": "ramp", "path": str(root / "app" / "theme.py")}}
    assert door.pre_tool_use(file_call, root, set()).startswith("[DECISIONS for app/theme.py] " + rid), "DOOR-grep-tool-file: a file as the Grep tool's path is a file read"
    folder_call = {"tool_name": "Grep", "tool_input": {"pattern": "nothing_known", "path": str(root / "app")}}
    assert door.pre_tool_use(folder_call, root, set()) == "", "DOOR-grep-tool-file: a folder is not"
    glob_call = {"tool_name": "Glob", "tool_input": {"pattern": "*.py", "path": str(root / "app" / "theme.py")}}
    assert door.pre_tool_use(glob_call, root, set()) == "", "the Glob tool lists names, it reads no file"
