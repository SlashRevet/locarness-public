"""D-217 (R-890), a stand-in for the model in an offline proof of the measurement: the script of a run that makes an item's accepted change and nothing else.

The steps are what a model's run would send: one `write_file` per file the accepted change touches (the file as it is on the accepted commit), `run_tests`, `done`.
The engine runs them as it runs any model's steps (the guards, the sandbox, the acceptance, the commit, the store), so a store written this way is a real run's.
It is a proof tool: no measurement uses it.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .clone import CloneError, git


def changed_paths(repo: Path, start: str, accepted: str, root: str) -> list[str]:
    """The files under `root` the change from `start` to `accepted` touches (added or modified); a deletion or a file outside `root` is an error: a run could not make it."""
    lines = git(repo, "diff", "--name-status", start, accepted).splitlines()
    out = []
    for line in lines:
        status, _, path = line.partition("\t")
        if status not in ("M", "A") or not path.startswith(root.rstrip("/") + "/"):
            raise CloneError(f"the accepted change {start}..{accepted} has {line!r}: not a write under {root}/")
        out.append(path)
    return out


def accepted_steps(repo: Path, start: str, accepted: str, root: str = "app") -> list[dict]:
    """The script: write each changed file whole, run the tests, say done."""
    steps = []
    for path in changed_paths(repo, start, accepted, root):
        content = subprocess.run(["git", "-C", str(repo), "show", f"{accepted}:{path}"], capture_output=True, text=True, check=True).stdout
        steps.append({"note": f"the accepted change: {path}", "call": {"action": "write_file", "args": {"path": path, "content": content}}})
    steps.append({"note": "run the checks", "call": {"action": "run_tests", "args": {}}})
    steps.append({"note": "the goals are met", "call": {"action": "done", "args": {"summary": "the accepted change is in place"}}})
    return steps


__all__ = ["accepted_steps", "changed_paths"]
