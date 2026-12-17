"""D-220 part 2 (R-905): the delegating session's tokens, read from its transcript by the door's hook. A fabricated transcript carries text, an account id, an organisation id and a key-like string:
none of them may be in anything the reader returns, stores or prints. Every test is named by an entry of `tests/break_checks.toml` and its assertion message carries the entry's id."""
import json
import re
from pathlib import Path

import pytest

from locarness import cli_door, door, door_state
from locarness.session_usage import Usage, read_usage
from locarness.token_marks import MATCHER, NO_MARKS, read_marks, record_mark, tokens_of, tool_of
from test_delegated import make_harness

TEXT = "SECRET-PROMPT-TEXT the owner wrote this"
ACCOUNT = "acct-uuid-1234-ABCD"
ORG = "org-uuid-9999-WXYZ"
KEY = "sk-ant-api03-LEAKYKEYLEAKYKEY"
MSG = "msg_017PRIVATEIDabcdef"


def assistant(msg_id, i, o, cw, cr, extra=None):
    return json.dumps({"type": "assistant", "accountUuid": ACCOUNT, "organizationUuid": ORG, "cwd": "/home/someone/project",
                       "message": {"id": msg_id, "role": "assistant", "content": [{"type": "text", "text": TEXT + " " + KEY}],
                                   "usage": {"input_tokens": i, "output_tokens": o, "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr}, **(extra or {})}})


def user(text=TEXT):
    return json.dumps({"type": "user", "accountUuid": ACCOUNT, "organizationUuid": ORG, "message": {"role": "user", "content": text + " " + KEY}})


def write(path, *lines, end="\n"):
    path.write_text("\n".join(lines) + end)
    return path


def test_each_message_id_is_counted_once_by_its_last_line(tmp_path):
    t = write(tmp_path / "t.jsonl", user(), assistant("m1", 3, 10, 100, 1000), assistant("m1", 3, 40, 100, 1000), user(), assistant("m2", 5, 7, 0, 2000))
    u = read_usage(t)
    assert (u.known, u.input, u.output, u.cache_write, u.cache_read, u.messages) == (True, 8, 47, 100, 3000, 2), f"TOK-once: one id counted once, by its last line: {u}"
    assert u.total == 8 + 47 + 100, "TOK-once: the plain total leaves the cache reads out"


def test_only_numbers_leave_the_reader_the_state_the_mark_and_the_hooks_output(tmp_path, capsys):
    ws = make_harness(tmp_path)[0].ws
    t = write(tmp_path / "t.jsonl", user(), assistant(MSG, 3, 10, 100, 1000), user())
    state = tmp_path / "state.json"
    u = read_usage(t, state)
    seen = {"usage repr": repr(u), "usage dict": json.dumps(u.to_dict()), "state file": state.read_text()}
    mark = record_mark({"tool_name": "mcp__x__close_review", "tool_input": {"item_id": "P-001", "goal": TEXT}, "tool_response": TEXT, "session_id": "s-1", "transcript_path": str(t)}, ws)
    seen["mark"] = json.dumps(mark)
    seen["marks file"] = (ws / ".locarness" / "token_marks.jsonl").read_text()
    seen["state dir"] = "".join(p.read_text() for p in (ws / ".locarness" / "token_state").iterdir())
    for where, text in seen.items():
        for secret in (TEXT, ACCOUNT, ORG, KEY, MSG, "/home/someone", str(t)):
            assert secret not in text, f"TOK-numbers-only: {secret!r} is in the {where}: {text[:200]}"
    assert u.known and re.fullmatch(r"[0-9a-f]{16}", next(iter(json.loads(state.read_text())["ids"]))), "TOK-numbers-only: a message id is kept as a hash"


def test_what_the_reader_cannot_find_is_unknown_with_its_reason_and_never_a_number(tmp_path):
    cases = {
        "a missing file": (tmp_path / "none.jsonl", "not found"),
        "an empty file": (write(tmp_path / "e.jsonl", end=""), "empty"),
        "no assistant line": (write(tmp_path / "n.jsonl", user(), user()), "no assistant message"),
        "an assistant line without usage": (write(tmp_path / "u.jsonl", assistant("m1", 1, 1, 1, 1), json.dumps({"type": "assistant", "message": {"id": "m2"}})), "no usage"),
        "a usage with a field missing": (write(tmp_path / "f.jsonl", json.dumps({"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 1, "output_tokens": 2}}})), "lacks cache_creation_input_tokens"),
        "a changed shape (usage elsewhere)": (write(tmp_path / "s.jsonl", json.dumps({"type": "assistant", "message": {"id": "m1"}, "usage": {"input_tokens": 1}})), "no usage"),
        "no message id": (write(tmp_path / "i.jsonl", json.dumps({"type": "assistant", "message": {"usage": {}}})), "no message id"),
    }
    for name, (path, reason) in cases.items():
        u = read_usage(path)
        assert not u.known and reason in u.reason and (u.input, u.output, u.cache_write, u.cache_read, u.messages) == (0, 0, 0, 0, 0), f"TOK-unknown: {name}: {u}"
    stuck = write(tmp_path / "k.jsonl", assistant("m1", 1, 1, 1, 1), json.dumps({"type": "assistant", "message": {"id": "m2"}}), assistant("m3", 1, 1, 1, 1))
    assert not read_usage(stuck).known, "TOK-unknown: one message without numbers makes the sum unknown (a sum that skipped it would be a guess)"
    a, b = Usage(True, 1, 1, 1, 1, 1), Usage(False, reason="x")
    assert not a.minus(b).known and not a.minus(Usage(True, 5, 5, 5, 5, 5)).known, "TOK-unknown: a span with an unknown or a larger earlier reading is unknown"


def test_a_later_read_reads_only_what_is_new_and_waits_for_a_half_written_line(tmp_path):
    t = tmp_path / "t.jsonl"
    state = tmp_path / "state.json"
    write(t, assistant("m1", 1, 2, 3, 4))
    assert read_usage(t, state).messages == 1
    full = assistant("m2", 10, 20, 30, 40)
    with open(t, "a") as f:
        f.write(full[: len(full) // 2])  # the client is in the middle of a line
    assert (read_usage(t, state).messages, json.loads(state.read_text())["offset"]) == (1, len(assistant("m1", 1, 2, 3, 4)) + 1), "TOK-incremental: a half-written last line is not read and not skipped"
    with open(t, "a") as f:
        f.write(full[len(full) // 2:] + "\n")
    u = read_usage(t, state)
    assert (u.messages, u.input, u.output) == (2, 11, 22), f"TOK-incremental: the line is counted once it is complete: {u}"
    assert read_usage(t, None) == u, "TOK-incremental: the same sums as a read from the start"
    write(t, assistant("other", 7, 7, 7, 7))  # a different file under the same name
    assert read_usage(t, state).messages == 1 and read_usage(t, state).input == 7, "TOK-incremental: a transcript that was replaced is read from its start"


def test_the_hook_exits_zero_and_prints_nothing_whatever_it_is_given(tmp_path, monkeypatch, capsys):
    ws = make_harness(tmp_path)[0].ws
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(ws))
    bad_inputs = ["", "not json", "[]", json.dumps({"tool_name": "mcp__x__add_item"}), json.dumps({"tool_name": "mcp__x__get_diff", "tool_input": {"run_id": "no"}, "transcript_path": "/nonexistent"}),
                  json.dumps({"tool_name": "mcp__x__close_review", "tool_input": {"item_id": "P-001"}, "transcript_path": str(tmp_path)}), json.dumps({"tool_name": 7, "tool_input": 3})]
    for text in bad_inputs:
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(text))
        try:
            code = cli_door.cmd_hook(type("A", (), {"event": "post-tool-use"})())
        except Exception as e:
            pytest.fail(f"TOK-hook-exit0: the hook raised {e!r} on {text[:40]!r}")
        out = capsys.readouterr()
        assert code == 0 and out.out == "" and out.err == "", f"TOK-hook-exit0: exit 0 and nothing printed on {text[:40]!r}: {out}"
    (ws / ".locarness" / "project.db").unlink()
    monkeypatch.setattr("sys.stdin", __import__("io").StringIO(json.dumps({"tool_name": "mcp__x__close_review", "tool_input": {"item_id": "P-001"}})))
    assert cli_door.cmd_hook(type("A", (), {"event": "post-tool-use"})()) == 0, "TOK-hook-exit0: and with no store at all"


def test_marks_of_two_sessions_on_one_item_are_shown_apart_and_never_subtracted(tmp_path):
    ws = make_harness(tmp_path)[0].ws
    mark = lambda session, tool, out, ended=None: {"v": 1, "time": "t", "session": session, "tool": tool, "item": "P-001", "run": 1, "ended": ended,  # noqa: E731
                                                  "usage": Usage(True, 1, out, 0, 0, 1).to_dict()}
    (ws / ".locarness").mkdir(exist_ok=True)
    marks = [mark("A", "add_item", 100), mark("B", "get_diff", 5000, True), mark("B", "close_review", 5600), mark("A", "run_status", 400, False)]
    (ws / ".locarness" / "token_marks.jsonl").write_text("\n".join(json.dumps(m) for m in marks) + "\n")
    t = tokens_of(ws, "P-001")
    by = {s["session"]: s for s in t["sessions"]}
    assert set(by) == {"A", "B"}, f"TOK-sessions: two sessions: {t}"
    assert by["A"]["hand_in_to_first_look"] is None and by["B"]["hand_in_to_first_look"] is None and by["A"]["to_hand_in"]["output"] == 100, f"TOK-sessions: no span across sessions: {t}"
    assert by["B"]["first_look_to_review"]["output"] == 600 and "never subtracted" in t["note"], f"TOK-sessions: a span inside one session is its own: {by['B']}"


def test_a_call_that_names_nothing_of_this_projects_store_writes_a_mark_with_no_item_and_no_span_uses_it(tmp_path):
    h, item, _ = make_harness(tmp_path)
    t = write(tmp_path / "t.jsonl", assistant("m1", 1, 2, 3, 4))
    base = {"session_id": "s", "transcript_path": str(t)}
    other_title = record_mark({**base, "tool_name": "mcp__other__add_item", "tool_input": {"title": "A different title"}, "tool_response": "P-001"}, h.ws)
    other_item = record_mark({**base, "tool_name": "mcp__other__start_run", "tool_input": {"item_id": "P-777"}, "tool_response": "5"}, h.ws)
    other_run = record_mark({**base, "tool_name": "mcp__other__get_diff", "tool_input": {"run_id": 99}, "tool_response": "x"}, h.ws)
    for name, m in (("a title that is not the item's", other_title), ("an item that is not this project's", other_item), ("a run that is not this project's", other_run)):
        assert m["item"] is None and m.get("why"), f"TOK-collision: {name}: a mark with no item and its reason: {m}"
    real = record_mark({**base, "tool_name": "mcp__lc__add_item", "tool_input": {"title": "An item"}, "tool_response": [{"type": "text", "text": "P-001"}]}, h.ws)
    assert real["item"] == "P-001" and real["tool"] == "add_item", f"TOK-collision: the item the response names, with the call's own title: {real}"
    assert len(tokens_of(h.ws, "P-001")["sessions"]) == 1 and tokens_of(h.ws, "P-777")["note"] == NO_MARKS, "TOK-collision: only the real mark counts for an item"


def test_the_matcher_and_the_tool_name_do_not_depend_on_the_servers_name():
    for name in ("mcp__locarness__add_item", "mcp__my-locarness__close_review", "mcp__x__get_diff"):
        assert tool_of(name) and re.fullmatch(MATCHER, name), f"TOK-matcher: any server name: {name}"
    for name in ("mcp__locarness__approve_item", "Bash", "add_item", "mcp__x__list_items", None):
        assert tool_of(name) is None and not (isinstance(name, str) and re.fullmatch(MATCHER, name)), f"TOK-matcher: not Locarness's marked tools: {name}"


def state(settings):
    return door_state.install_state(door.installed_events(settings), set(door.hooks_block("lc")))


OWN = {"hooks": {"PostToolUse": [{"matcher": "Write", "hooks": [{"type": "command", "command": "echo mine"}]}], "Stop": [{"hooks": [{"type": "command", "command": "echo stop"}]}]}}


def test_install_adds_the_token_hook_beside_the_existing_ones_an_older_install_is_said_and_updated_and_uninstall_removes_exactly_the_doors(tmp_path):
    new = door.with_hooks(OWN, "/x/lc")
    post = new["hooks"]["PostToolUse"]
    assert len(post) == 2 and post[0]["hooks"][0]["command"] == "echo mine" and post[1]["matcher"] == MATCHER and "lc hook post-tool-use" in post[1]["hooks"][0]["command"], f"TOK-install: beside the project's own: {post}"
    old = door.with_hooks(OWN, "/x/lc")
    del old["hooks"]["PostToolUse"][1]
    assert state(old) == ("older", ["PostToolUse"]), f"TOK-older: an install from before the token marks is recognised: {state(old)}"
    assert "installed, older: the token marks are missing" in door_state.older_line(["PostToolUse"]) and "lc hooks install --write" in door_state.older_line(["PostToolUse"]), "TOK-older: it says the one command"
    assert state(new) == ("current", []) and state(OWN)[0] == "none", "TOK-older: current and none"
    updated = door.with_hooks(old, "/x/lc")
    assert state(updated)[0] == "current" and updated["hooks"]["Stop"] == OWN["hooks"]["Stop"], "TOK-older: the update adds the hook and keeps the rest"


def test_uninstall_removes_exactly_the_doors_hooks_and_nothing_the_project_has(tmp_path):
    block = door.hooks_block("/x/lc")
    settings = {"permissions": {"allow": ["Bash(ls)"]}, "hooks": {**{ev: [*OWN["hooks"].get(ev, []), *entries] for ev, entries in block.items()}, "Stop": OWN["hooks"]["Stop"]}}
    gone = door.without_hooks(settings)
    assert gone == {"permissions": {"allow": ["Bash(ls)"]}, "hooks": OWN["hooks"]}, f"TOK-uninstall: uninstall leaves exactly the project's own hooks, nothing else touched: {gone}"
    assert door.without_hooks({"hooks": block}) == {}, "TOK-uninstall: and nothing when only the door's were there"


def test_the_report_names_the_spans_with_a_total_without_cache_reads_and_a_review_closed_by_lc_as_closed_outside_a_session(tmp_path):
    h, item, _ = make_harness(tmp_path)
    marks = [("add_item", 100, None), ("start_run", 100, None), ("run_status", 150, False), ("get_diff", 260, True), ("close_review", 400, None)]
    (h.ws / ".locarness").mkdir(exist_ok=True)
    (h.ws / ".locarness" / "token_marks.jsonl").write_text("\n".join(json.dumps({"v": 1, "time": "t", "session": "S", "tool": tool, "item": item, "run": 1, "ended": ended,
                                                                              "usage": Usage(True, 1, out, 10, 5000 + out, 1).to_dict()}) for tool, out, ended in marks) + "\n")
    s = tokens_of(h.ws, item)["sessions"][0]
    assert s["hand_in_to_first_look"]["output"] == 160 and s["first_look_to_review"]["output"] == 140, f"TOK-spans: the first look is the first get_diff or run_status after the run ended, not the mid-run poll: {s}"
    assert s["hand_in_to_first_look"]["total"] == 160 and s["hand_in_to_first_look"]["cache_read"] == 160, f"TOK-total: the plain total leaves cache reads out: {s['hand_in_to_first_look']}"
    h.close_review(item)
    e = h.delegated_items()[0]
    assert e["tokens"]["sessions"][0]["session"] == "S" and e["review"]["closed_outside_session"] is False, f"TOK-outside: a close_review mark means the review was closed in a session: {e['review']}"
    (h.ws / ".locarness" / "token_marks.jsonl").write_text("")
    assert h.delegated_items()[0]["review"]["closed_outside_session"] is True and h.delegated_items()[0]["tokens"]["note"] == NO_MARKS, "TOK-outside: a closing with no mark was made outside a session"
