"""D-220 part 2 (R-905): marks of the delegating session's tokens at Locarness's own MCP tools, and the spans between them.

**The hook.** After one of Locarness's MCP tools (`add_item`, `start_run`, `run_status`, `get_diff`, `close_review`) the door's PostToolUse hook (`lc hook post-tool-use`) calls
`record_mark`: it reads the session's usage so far from its transcript (`session_usage.read_usage`, numbers only) and appends one line to `.locarness/token_marks.jsonl`: the
session's id, the time, the tool, the item (and the run) it names, and the sums. A line holds numbers and ids and no text. A JSONL file, not store records: the hook runs in the
client's process beside a run that may hold the store's write lock, and a hook never blocks.

**Whatever the server is called.** The MCP server's name in a client's config is the owner's choice, so the matcher is `mcp__.*__(add_item|...)`, any server. Another server may
have a tool of the same name; a mark is written for the call only when the item or run it names is one of THIS project's store (read-only), and for `add_item` the item named by the
response is a plan item whose title equals the call's `title`. Otherwise a line is written with no item and the reason (so a changed response shape shows up), and no span uses it.
It cannot be proven from here that another server's call never names a real item of this store; it would have to name an id that exists and, for the hand-in, the same title.

**Spans** (`tokens_of`): per session, the sums up to the hand-in (`add_item`), from the hand-in to the first look at the result (`get_diff` or `run_status` once the run has ended), from
there to the closed review (the last `close_review`), each as input, output, cache-written, cache-read and one total without cache reads. Marks of different sessions are never
subtracted from each other: each session is shown apart. An item with no marks says so.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .session_usage import Usage, read_usage, unknown

TOOLS = ("add_item", "start_run", "run_status", "get_diff", "close_review")
MATCHER = f"mcp__.*__({'|'.join(TOOLS)})"  # the owner names the server in his config: any server, these tool names
_TOOL = re.compile(rf"^mcp__.+?__({'|'.join(TOOLS)})$")
MARKS = Path(".locarness") / "token_marks.jsonl"
STATE = Path(".locarness") / "token_state"
NO_MARKS = "no marks (hooks not installed, or handed in by lc)"
LOOKS = ("get_diff", "run_status")


def tool_of(tool_name: object) -> str | None:
    """The Locarness tool a hook payload's tool name stands for (`mcp__<any server>__add_item` is `add_item`); None for any other tool."""
    m = _TOOL.match(tool_name) if isinstance(tool_name, str) else None
    return m.group(1) if m else None


def _texts(value: object, depth: int = 0) -> list[str]:
    """Every string and number inside a tool response, as text (a response may be a string, a list of content blocks or an object: its shape is the client's)."""
    if depth > 6:
        return []
    if isinstance(value, bool):
        return []
    if isinstance(value, (str, int)):
        return [str(value)]
    if isinstance(value, list):
        return [t for v in value for t in _texts(v, depth + 1)]
    if isinstance(value, dict):
        return [t for v in value.values() for t in _texts(v, depth + 1)]
    return []


def _ro(root: Path) -> sqlite3.Connection | None:
    db = root / ".locarness" / "project.db"
    if not db.is_file():
        return None
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=0.2)
    con.row_factory = sqlite3.Row
    return con


def _named(tool: str, tin: dict, tout: object, con: sqlite3.Connection) -> tuple[str | None, int | None, bool | None, str]:
    """(item, run, ended, reason) the call names, checked against this project's store; item None with the reason when it names none of its own."""
    def item_exists(i: object) -> bool:
        return isinstance(i, str) and con.execute("SELECT 1 FROM plan_items WHERE record_id = ?", (i,)).fetchone() is not None
    if tool == "add_item":
        title = tin.get("title")
        for cand in dict.fromkeys(re.findall(r"\bP-\d+\b", " ".join(_texts(tout)))):
            row = con.execute("SELECT title FROM records WHERE id = ?", (cand,)).fetchone()
            if row is not None and row["title"] == title:
                return cand, None, None, ""
        return None, None, None, "the response names no plan item of this project with the call's title"
    if tool in ("start_run", "close_review"):
        if not item_exists(tin.get("item_id")):
            return None, None, None, "the call's item is not an item of this project"
        run = None
        if tool == "start_run":
            run = next((int(t) for t in _texts(tout) if t.isdigit() and con.execute("SELECT 1 FROM runs WHERE id = ? AND item_id = ?", (int(t), tin["item_id"])).fetchone()), None)
        return tin["item_id"], run, None, ""
    rid = tin.get("run_id")  # run_status, get_diff
    row = con.execute("SELECT item_id, ended FROM runs WHERE id = ?", (rid,)).fetchone() if isinstance(rid, int) and not isinstance(rid, bool) else None
    if row is None:
        return None, None, None, "the call's run is not a run of this project"
    return row["item_id"], rid, row["ended"] is not None, ""


def record_mark(data: dict, root: Path, now: datetime | None = None) -> dict | None:
    """Append the mark of one PostToolUse payload; returns it (None when the call is not one of Locarness's tools). Raises nothing the caller must handle: the hook swallows anything."""
    tool = tool_of(data.get("tool_name"))
    if tool is None:
        return None
    tin = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    with closing(_ro(root) or sqlite3.connect(":memory:")) as con:
        con.row_factory = sqlite3.Row
        try:
            item, run, ended, why = _named(tool, tin, data.get("tool_response"), con)
        except sqlite3.Error as e:
            item, run, ended, why = None, None, None, f"this project's store cannot be read ({e.__class__.__name__})"
    session = data.get("session_id") if isinstance(data.get("session_id"), str) else ""
    transcript = data.get("transcript_path")
    state = root / STATE / (hashlib.blake2b((session or str(transcript)).encode("utf-8", "replace"), digest_size=8).hexdigest() + ".json")
    usage = read_usage(Path(transcript), state) if isinstance(transcript, str) and transcript else unknown("the hook was given no transcript path")
    mark = {"v": 1, "time": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"), "session": session, "tool": tool, "item": item, "run": run, "ended": ended,
            **({"why": why} if why else {}), "usage": usage.to_dict()}
    path = root / MARKS
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(mark, separators=(",", ":")) + "\n")
    return mark


def read_marks(root: Path) -> list[dict]:
    """The marks in the order they were written; a line that is not a mark is skipped."""
    path = Path(root) / MARKS
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if isinstance(m, dict) and m.get("v") == 1 and isinstance(m.get("usage"), dict):
            out.append(m)
    return out


def _span(later: dict | None, earlier: dict | None, what: str) -> dict | None:
    if later is None or earlier is None:
        return None
    return Usage.from_dict(later["usage"]).minus(Usage.from_dict(earlier["usage"])).to_dict() | {"between": what}


def _session_spans(marks: list[dict]) -> dict:
    hand = next((m for m in marks if m["tool"] == "add_item"), None)
    after = marks[marks.index(hand) + 1:] if hand else marks
    look = next((m for m in after if m["tool"] in LOOKS and m.get("ended")), None)
    reviews = [m for m in (after[after.index(look) + 1:] if look else after) if m["tool"] == "close_review"]
    review = reviews[-1] if reviews else None
    return {"session": marks[0].get("session", ""), "marks": len(marks),
            "to_hand_in": Usage.from_dict(hand["usage"]).to_dict() if hand else None,
            "hand_in_to_first_look": _span(look, hand, "add_item and the first get_diff or run_status after the run ended"),
            "first_look_to_review": _span(review, look, "the first look and the last close_review")}


def tokens_of(root: Path, item_id: str) -> dict:
    """The item's tokens by session, from the marks that name it; sessions are shown apart and never subtracted from each other."""
    marks = [m for m in read_marks(root) if m.get("item") == item_id]
    if not marks:
        return {"sessions": [], "note": NO_MARKS}
    sessions: dict[str, list[dict]] = {}
    for m in marks:
        sessions.setdefault(m.get("session", ""), []).append(m)
    return {"sessions": [_session_spans(ms) for ms in sessions.values()],
            "note": "tokens are the delegating session's own usage read from its transcript, per session; marks of different sessions are never subtracted from each other; `total` is input, output and cache-written, without cache reads"}


def has_review_mark(root: Path, item_id: str) -> bool:
    return any(m.get("item") == item_id and m["tool"] == "close_review" for m in read_marks(root))


__all__ = ["LOOKS", "MARKS", "MATCHER", "NO_MARKS", "TOOLS", "has_review_mark", "read_marks", "record_mark", "tokens_of", "tool_of"]
