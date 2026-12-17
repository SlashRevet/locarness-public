"""D-108: the sandbox under rootless docker, and the caps a project's config sets."""
import subprocess
from pathlib import Path

from locarness import sandbox
from locarness.config import load_config
from locarness.sandbox import run_in_sandbox, user_args


def test_no_user_flag_under_rootless_docker_and_the_host_user_under_rootful(monkeypatch):
    monkeypatch.setattr(sandbox, "_ROOTLESS", True)
    assert user_args() == [], "SANDBOX-user: no --user under rootless docker (the container's root is the host user; --user maps to a subordinate uid that cannot write the mount)"
    monkeypatch.setattr(sandbox, "_ROOTLESS", False)
    assert user_args()[0] == "--user" and ":" in user_args()[1]


def test_the_caps_reach_the_docker_command(monkeypatch, tmp_path):
    seen = {}

    def fake_run(args, **kw):
        seen["args"] = args
        return subprocess.CompletedProcess(args, 0, "ok", "")
    monkeypatch.setattr(sandbox, "_ROOTLESS", True)
    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    r = run_in_sandbox("true", tmp_path, timeout=5, memory="6g", cpus=4)
    a = seen["args"]
    assert r.exit_code == 0 and a[a.index("--memory") + 1] == "6g" and a[a.index("--cpus") + 1] == "4" and "--user" not in a
    run_in_sandbox("true", tmp_path, timeout=5)
    a = seen["args"]
    assert a[a.index("--memory") + 1] == "2g" and a[a.index("--cpus") + 1] == "2", "the defaults are today's caps"


def test_a_project_config_sets_the_sandbox(tmp_path):
    (tmp_path / ".locarness").mkdir()
    (tmp_path / ".locarness" / "config.toml").write_text('[sandbox]\nimage = "locarness/sandbox-rust:1"\nmemory = "6g"\ncpus = 4\ntest_timeout = 600\n')
    rc = load_config(tmp_path).run_config()
    assert (rc.sandbox_image, rc.sandbox_memory, rc.sandbox_cpus, rc.test_timeout) == ("locarness/sandbox-rust:1", "6g", 4, 600)
    (tmp_path / ".locarness" / "config.toml").write_text("[run]\nbudget = 3\n")
    rc = load_config(tmp_path).run_config()
    assert (rc.sandbox_image, rc.sandbox_memory, rc.sandbox_cpus, rc.test_timeout) == ("locarness/sandbox:1", "2g", 2, 120), "without [sandbox] everything is as before"


def test_the_model_keys_reach_the_client(tmp_path):
    """D-113, R-345: a user project's run on the thinking profile needs [model] thinking and effort in config.toml."""
    (tmp_path / ".locarness").mkdir()
    (tmp_path / ".locarness" / "config.toml").write_text('[model]\nid = "m"\nthinking = true\neffort = "medium"\n')
    m = load_config(tmp_path).model()
    assert m.thinking is True and m.effort == "medium" and m.label.endswith("/think"), "CONFIG-thinking: [model] thinking reaches the client"
    (tmp_path / ".locarness" / "config.toml").write_text('[model]\nid = "m"\neffort = "medium"\n')
    m = load_config(tmp_path).model()
    assert m.thinking is False and m.effort is None, "effort without thinking is nothing, as on the bench (D-109)"
