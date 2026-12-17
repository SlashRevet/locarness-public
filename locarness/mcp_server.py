"""MCP server: the harness for Claude Code, Codex, or any MCP client (D-017, FE-2, G2).

A thin wrapper around `Harness`: every tool is one call. Runs use the local model; the client
writes items, starts runs, reviews diffs, and adds corrections.

    locarness-mcp --workspace /path/to/project      (stdio)

Claude Code:
    claude mcp add locarness -- uv run --project /home/user/AI/Locarness locarness-mcp --workspace /path/to/project
"""
from __future__ import annotations

import argparse
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from .config import init_workspace
from .service import Harness

INSTRUCTIONS = """Locarness runs coding items on a local model; you plan, delegate, and review.

Workflow:
1. add_domain for each area of the project (once), add_decision for binding rules (with the files they touch).
2. add_item: one item = one well-scoped change, with the exact API to build and an acceptance command
   that runs the tests (e.g. `python3 -m unittest discover -s tests -t .`). Smaller items work better.
   Goals of your own: write a goal record (kind, subject, values per goal), check it with check_goals, and pass it to add_item as goal_record
   with goals = the path of the goals file it becomes; the item then runs on those goals.
3. approve_item, then start_run. It returns at once; poll run_status every ~30 s until state is "ended".
4. Review with get_diff. If something is wrong, add_correction (every later run in that domain gets it)
   and start a new run or a new item. In a project with checkouts, an accepted result waits on its branch (run_status and get_diff name it) until take_item brings it in. When you are done reviewing an accepted item, close_review: code counts from git
   how many lines of its accepted change are gone or altered at that moment and records it; delegated_items lists every
   item with its goals, runs, accepted change, review and, where the door's hooks are installed (`lc hooks install`, the owner's word), the tokens you used between handing the item in, first looking at the result and closing the review.
Accepted runs are committed in the project's git repo; failed attempts are kept on a branch.
"""


def build_server(h: Harness) -> MCPServer:
    """The server with every tool, registered per group; the group order is the order clients list the tools in."""
    server = MCPServer(name="locarness", instructions=INSTRUCTIONS)
    _register_item_tools(server, h)
    _register_run_tools(server, h)
    _register_record_tools(server, h)
    return server


def _register_item_tools(server: MCPServer, h: Harness) -> None:
    """Planning, before a run (INSTRUCTIONS steps 1-3): domains, decisions, items, their approval and listing."""

    @server.tool()
    def add_domain(tag: str, title: str, kind: str = "code", description: str = "") -> str:
        """Create a domain (lower-case tag, e.g. 'auth'). Domains are permanent; every item, decision, and block belongs to one."""
        return h.add_domain(tag, title, kind, description)

    @server.tool()
    def add_decision(title: str, body: str, domains: list[str], touches: list[str] | None = None) -> str:
        """Record a binding decision (D-###). Every run in these domains receives it. `touches`: files it is about; a later commit changing them flags it for review."""
        return h.add_decision(title, body, domains, touches)

    @server.tool()
    def add_item(
        title: str, goal: str, primary_domain: str, accept_cmd: str, touches: list[str] | None = None, budget: int | None = None, frame: str = "", hooks: list[str] | None = None,
        goals: str = "", goal_record: str = "",
    ) -> str | dict:
        """Create a plan item (P-###, status 'proposed'). `goal`: exactly what to build, with names and signatures. `accept_cmd`: the shell command that must pass. `frame` (optional, one line): the task type and what to watch, e.g. "Type: parser change. Watch: invalid input must raise." — emphasis only, no new requirements. `hooks` (optional, opt-in per item): e.g. ["test_first"] = the model writes rule tests first (TEST-1: fixed E06 3/3 in the benchmark, costs ~2x the steps). `goals` (optional, with hooks ["prove"]): the item's own goals file, workspace-relative, e.g. "tests/goals_L9a.rs"; its tests are the goals and the budget gets 2 steps per goal. `goal_record` (optional, needs hooks ["prove"] and `goals` as the path the goals file gets, e.g. "tests/goals_NAME.rs" or "tests_proof/test_NAME.py"): a goal record as TOML text; it is checked as check_goals checks it, a good one is written to `goals` and committed alone and the item is added on it, and the answer is a dict with the item id and each goal's sentence; one that is not good adds nothing and the answer carries its problems (`added`: false)."""
        return h.add_item(title, goal, primary_domain, accept_cmd, touches, budget, frame, hooks, goals, goal_record)

    @server.tool()
    def check_goals(record: str, goal: str, accept_cmd: str, goals: str) -> dict:
        """Check a goal record (TOML text: per goal its kind, subject, values) before it is added; nothing is written. `goal`: the item's request; `accept_cmd`: its acceptance command (its language comes from it); `goals`: the path the goals file would get. Needs a clean git workspace and no run active. The answer is `good` with each goal's sentence, or the stage and the problems. It finds a record that does not parse, render or compile, a name that is neither the project's nor the request's, and a goal that already passes where it must fail. It cannot tell a goal that is also wrong after a correct change (a wrong expected value): that rests on you."""
        return h.check_goals(record, goal, accept_cmd, goals)

    @server.tool()
    def take_item(item_id: str) -> dict:
        """Bring an item's accepted result into the project's branch, in a project whose runs happen in a checkout of their own (`[run] checkout = "worktree"`): a fast-forward where possible, else a merge commit, so the accepted commit stays in the history. Refused, changing nothing, when the merge would not be clean or the result touches a file the project's working tree has changed; it never forces and never resolves a conflict. The item's checkout is removed after. Close the review (close_review) after taking."""
        return h.take_item(item_id)

    @server.tool()
    def close_review(item_id: str, note: str = "") -> dict:
        """Close the review of an item whose run was accepted: records the workspace's head and returns, counted by code from git (not by you), the lines of the accepted change that are gone or altered at this head (`changed`; `used_as_is` when it is 0) and the lines later commits added to the same files (`later`). Call it when you have finished reviewing and fixing; closing again records a new measure and the last counts. Refused for an item with no accepted run."""
        return h.close_review(item_id, note)

    @server.tool()
    def delegated_items() -> list[dict]:
        """Every item that has run, from the store and git: goals (count, from a record or a file), runs (attempts, steps, model seconds, last ending), the accepted change (lines added and removed), the review (closed at a head, or provisional at the current head: lines changed after acceptance, later lines, used as is) and the engine, and `tokens`: the delegating session's own usage between its marks (read by the door's hook from the session's transcript; input, output, cache-written, cache-read and a total without cache reads), per session, or \"no marks\" when the hooks are not installed or the item was handed in by lc. The numbers are code's count, not yours."""
        return h.delegated_items()

    @server.tool()
    def approve_item(item_id: str) -> str:
        """Approve a plan item so it can run. Logged as 'approved via MCP'."""
        return h.approve_item(item_id, via="MCP")

    @server.tool()
    def list_items(status: str | None = None) -> list[dict]:
        """Plan items with status, domain, acceptance command, and their run ids. Filter by status (proposed, approved, active, done, blocked, dropped)."""
        return h.list_items(status)


def _register_run_tools(server: MCPServer, h: Harness) -> None:
    """Runs (INSTRUCTIONS steps 3-4): start or resume, poll, review the diff, correct."""

    @server.tool()
    def start_run(item_id: str, resume_run: int | None = None) -> int:
        """Start a run of an approved item on the local model (or resume an interrupted run). Returns the run id immediately; poll run_status. One run at a time."""
        return h.start_run(item_id, resume=resume_run)

    @server.tool()
    def run_status(run_id: int) -> dict:
        """State of a run: running / ended / interrupted, end reason (accepted, to_plan, budget, blocked, error), steps so far, commit or branch, and the summary."""
        return h.run_status(run_id)

    @server.tool()
    def get_diff(run_id: int) -> str:
        """The changes of a run: its commit if accepted, its attempt branch if not, the working tree while it runs."""
        return h.get_diff(run_id)

    @server.tool()
    def add_correction(item_id: str, text: str) -> str:
        """Feedback after reviewing a run: stored as a steer (S-###) in the item's domain, so every later run there receives it."""
        return h.add_correction(item_id, text)


def _register_record_tools(server: MCPServer, h: Harness) -> None:
    """Read-only lookups in the store: search, anchors, decisions, a domain's page, one record."""

    @server.tool()
    def search(text: str, domain: str | None = None) -> dict:
        """Keyword search over the chat blocks and all records. `searched` says how much was searched; an empty result is not proof that nothing exists unless the index is complete."""
        return h.search(text, domain)

    @server.tool()
    def recall(anchor: str) -> list[dict]:
        """Blocks of an anchor or range, word for word, e.g. 'expr.12' or 'expr.10-14'."""
        return h.recall(anchor)

    @server.tool()
    def decisions(domain: str | None = None) -> list[dict]:
        """Active decisions, optionally of one domain, with where they were worked out and any review flag."""
        return h.decisions(domain)

    @server.tool()
    def domain(tag: str) -> dict:
        """A domain's page: active decisions and steers, open items and questions, decisions flagged for review."""
        return h.domain(tag)

    @server.tool()
    def record(record_id: str) -> dict:
        """One record (D, S, EV, P, ...) with its links and status history."""
        return h.record(record_id)


def main() -> None:
    ap = argparse.ArgumentParser(description="Locarness MCP server (stdio)")
    ap.add_argument("--workspace", required=True, help="the project's repository")
    a = ap.parse_args()
    ws = Path(a.workspace).resolve()
    init_workspace(ws)
    build_server(Harness(ws)).run("stdio")


if __name__ == "__main__":
    main()
