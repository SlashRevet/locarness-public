"""EXEC-1 (D-091) as the opt-in moment hook `snippet`: one action, `run_snippet(code)`, runs a few lines of Python
in the sandbox against the workspace and shows what they print.

The class it targets, read in full five times (E16 twice, E14, E19 twice): the acceptance is green, one proof is red,
the model reads the proof right and traces its own code wrong by hand, then re-runs the same tests or rewrites blind.
It has every fact and no execution of its own code on the stated example; the suite is its only way to run anything.

The snippet runs exactly like a test (the sandbox, no network, a timeout) with the workspace mounted read-only, so it
can never change files. The output is bounded by construction (D-083): the last lines, each cut, the exception's last
line always among them. It is not a test run: LOOP-2/LOOP-3's counter is untouched; LOOP-5 covers identical repeats.
Off unless a plan item names the hook `snippet`; dark until screened on E16 alone (D-091's criterion).
"""
from __future__ import annotations

import shlex

from .actions import Action
from .hooks import Hook, HookContext, register
from .sandbox import CmdResult, run_in_sandbox

MAX_CODE = 2000  # characters of code per call
MAX_LINES = 30  # output lines kept, the last ones
MAX_LINE = 200  # characters per kept line
TIMEOUT = 20  # seconds per snippet
DESCRIPTION = ("run a few lines of Python against the workspace and see what they print (import your module and "
               "try the proof's example before guessing what the code does)")


@register("snippet")
class Snippet(Hook):
    name = "snippet"

    def __init__(self, ctx: HookContext, cfg):
        self.ws = ctx.ws
        self.image = cfg.sandbox_image
        self.mounts, self.env = tuple(cfg.sandbox_mounts), dict(cfg.sandbox_env)  # D-221: the project's mounts and variables reach a snippet too
        self.runs = 0
        self.refused = 0

    def actions(self) -> list[Action]:
        return [Action("run_snippet", DESCRIPTION, {"code": "string"})]

    def execute(self, name: str, args: dict) -> str | None:
        if name != "run_snippet":
            return None
        code = args.get("code", "")
        if not code.strip():
            self.refused += 1
            return "run_snippet refused: `code` is empty"
        if len(code) > MAX_CODE:
            self.refused += 1
            return f"run_snippet refused: {len(code)} characters of code, at most {MAX_CODE}"
        self.runs += 1
        result = run_in_sandbox(f"python3 -c {shlex.quote(code)}", self.ws, timeout=TIMEOUT, image=self.image, read_only=True, mounts=self.mounts, env=self.env)
        return bounded(result)

    def report(self) -> dict:
        return {"runs": self.runs, "refused": self.refused}


def bounded(r: CmdResult) -> str:
    """`exit N in S s` then the last MAX_LINES output lines, each cut at MAX_LINE characters; a count of what was cut;
    the exception's last line is among the kept lines by construction (it is the last line)."""
    head = f"exit {r.exit_code} in {r.seconds:.1f}s" + (f" (timed out after {TIMEOUT} s)" if r.timed_out else "")
    lines = r.output.rstrip("\n").splitlines()
    if not lines:
        return head + "\n(no output: print what you want to see)"
    cut = len(lines) - MAX_LINES
    kept = [(l[:MAX_LINE] + "…") if len(l) > MAX_LINE else l for l in lines[-MAX_LINES:]]
    note = [f"… [{cut} earlier lines cut]"] if cut > 0 else []
    return "\n".join([head, *note, *kept])


__all__ = ["DESCRIPTION", "MAX_CODE", "MAX_LINE", "MAX_LINES", "TIMEOUT", "Snippet", "bounded"]
