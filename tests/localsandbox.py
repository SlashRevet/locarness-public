"""A stand-in for the Docker sandbox in tests that need no container: `run_in_sandbox` runs the command with `sh -c` in the folder it is given, on this machine, and records every call's keywords."""
import os
import subprocess

from locarness.sandbox import CmdResult


class LocalSandbox:
    def __init__(self):
        self.calls = []

    def __call__(self, cmd, workdir, **kw):
        self.calls.append({"cmd": cmd, "workdir": str(workdir), **kw})
        p = subprocess.run(["sh", "-c", cmd], cwd=workdir, capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        return CmdResult(p.returncode, (p.stdout or "") + (p.stderr or ""), 0.1, False)


def install(monkeypatch) -> LocalSandbox:
    """Patch every module that calls the sandbox for a project's run, check or snippet."""
    sb = LocalSandbox()
    for mod in ("locarness.run_actions", "locarness.goalq.workcheck", "locarness.handoff", "locarness.snippet"):
        monkeypatch.setattr(f"{mod}.run_in_sandbox", sb)
    return sb
