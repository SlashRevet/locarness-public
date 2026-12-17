"""D-108's first run on RustProject found it: a project that ignores .locarness/ made the run's commit fail."""
import subprocess
from pathlib import Path

from locarness.gitops import commit_all


def _repo(tmp_path: Path, ignore_internal: bool) -> Path:
    ws = tmp_path / "ws"; ws.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(ws)], check=True)
    subprocess.run(["git", "-C", str(ws), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(ws), "config", "user.name", "t"], check=True)
    (ws / "a.py").write_text("x = 1\n")
    if ignore_internal:
        (ws / ".gitignore").write_text(".locarness/\n")
    subprocess.run(["git", "-C", str(ws), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(ws), "commit", "-q", "-m", "start"], check=True)
    (ws / ".locarness").mkdir(); (ws / ".locarness" / "project.db").write_text("db")
    (ws / "a.py").write_text("x = 2\n")
    return ws


def _tracked(ws: Path) -> list[str]:
    return subprocess.run(["git", "-C", str(ws), "ls-files"], capture_output=True, text=True, check=True).stdout.split()


def test_a_run_commits_when_the_project_ignores_the_harness_directory(tmp_path):
    ws = _repo(tmp_path, ignore_internal=True)
    sha, files = commit_all(ws, "P-001: L1")
    assert sha and files == ["a.py"], "GIT-internal: the harness's own directory never enters a run's commit"
    assert ".locarness/project.db" not in _tracked(ws)


def test_a_run_keeps_the_harness_directory_out_when_the_project_does_not_ignore_it(tmp_path):
    ws = _repo(tmp_path, ignore_internal=False)
    sha, files = commit_all(ws, "P-001: L1")
    assert sha and ".locarness/project.db" not in _tracked(ws), "GIT-internal: the harness's own directory never enters a run's commit"
    assert "a.py" in _tracked(ws)
