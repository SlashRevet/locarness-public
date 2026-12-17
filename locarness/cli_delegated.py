"""D-220 part 1: `lc review-done` and `lc delegated`, goal 2's measure on the command line. Thin: parse, call the harness, print.

    lc review-done ITEM [--note TEXT]    close the item's review at the workspace's head: the lines of its accepted change gone or altered since (code's count from git), recorded
    lc delegated [--json]                every item with a run: goals, runs, the accepted change, the review (closed, or provisional at the current head), the engine; tokens are not built
"""
from __future__ import annotations

import argparse
import json


def add_parsers(sub) -> None:
    rd = sub.add_parser("review-done", help="close an item's review and record the lines changed after acceptance (D-220)")
    rd.add_argument("item")
    rd.add_argument("--note", default="")
    tk = sub.add_parser("take", help="bring an item's accepted result from its checkout into the project's branch (D-221)")
    tk.add_argument("item")
    sub.add_parser("checkouts", help="the checkouts that exist for this project (D-221)")
    dl = sub.add_parser("delegated", help="every delegated item with its goals, runs, accepted change and review (D-220)")
    dl.add_argument("--json", action="store_true")


def review_text(answer: dict) -> str:
    m = answer["measure"]
    lines = [f"{answer['item']}: review closed at {answer['head'][:10]} ({answer['record']}), accepted change {answer['commit'][:10]}",
             f"  lines added by the change {m['added']}, still its {m['kept']}, changed after acceptance {m['changed']}, later lines in the same files {m['later']}",
             "  used as is" if answer["used_as_is"] else f"  not used as is: {m['changed']} line(s) gone or altered"]
    lines += [f"  {f['path']}: added {f['added']}, kept {f['kept']}, changed {f['changed']}" + (f" ({f['note']})" if f.get("note") else "") for f in m["files"] if f["changed"] or f.get("note")]
    return "\n".join(lines)


def _row(e: dict) -> list[str]:
    r, a, rv, g = e["runs"], e["accepted"], e["review"], e["goals"]
    change = f"+{a['added']} -{a['removed']} in {len(a['files'])} file(s)" if a and "added" in a else "-"
    if e.get("result"):  # D-221: the accepted result is still in its checkout
        review, changed, later, asis = "result not taken", "-", "-", "-"
    elif rv is None:
        review, changed, later, asis = "-", "-", "-", "-"
    else:
        review = f"closed at {rv['head'][:10]}" if rv["closed"] else "open (provisional)"
        changed, later, asis = str(rv.get("changed", "?")), str(rv.get("later", "?")), ("yes" if rv.get("used_as_is") else "no") if "used_as_is" in rv else "?"
    engine = f"{e['engine']['version']}" if e.get("engine") and e["engine"].get("known") else "-"
    return [e["id"], e["title"][:28], f"{g['count']} ({g['source']})", f"{r['attempts']}/{r['steps']}/{r['model_seconds']}s {r['last_ending']}", change, review, changed, later, asis, tokens_cell(e["tokens"]), engine]


def _k(span: dict | None) -> str:
    return "?" if span is None else f"{span['total']:,}" if span.get("known") else "unknown"


def tokens_cell(t: dict) -> str:
    """The tokens column: per session `hand-in to look / look to review` (input, output and cache-written, no cache reads); several sessions are shown apart in --json."""
    if not t["sessions"]:
        return "no marks"
    s = t["sessions"]
    if len(s) > 1:
        return f"{len(s)} sessions (see --json)"
    return f"{_k(s[0]['hand_in_to_first_look'])} / {_k(s[0]['first_look_to_review'])}"


def table_text(items: list[dict]) -> str:
    head = ["item", "title", "goals", "runs (n/steps/s) ending", "accepted change", "review", "changed", "later", "as is", "tokens hand-in>look / look>review", "engine"]
    rows = [head, *(_row(e) for e in items)]
    widths = [max(len(r[i]) for r in rows) for i in range(len(head))]
    out = ["  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows]
    return "\n".join(out + ["", "changed: lines of the accepted change gone or altered at the review's head (provisional at the current head until a review is closed); later: lines later commits added to the same files.",
                            "tokens: the delegating session's own usage between the door's marks (input + output + cache-written, no cache reads); 'no marks' = hooks not installed, or handed in by lc."])


def cmd_review_done(a: argparse.Namespace, h) -> None:
    print(review_text(h.close_review(a.item, a.note)))


def cmd_take(a: argparse.Namespace, h) -> None:
    done = h.take_item(a.item)
    print(f"{a.item}: taken by {done['merge']} at {done['head'][:10]} ({done['record']}); files {', '.join(done['files']) or 'none'}; the checkout is removed")
    if done["line_endings_restored"]:
        print("  line endings of " + ", ".join(done["line_endings_restored"]) + " are the working tree's own (Windows) again")


def cmd_checkouts(a: argparse.Namespace, h) -> None:
    rows = h.checkouts()
    print("\n".join(f"{c['item']:8} {c['branch']:24} {c['ahead']} commit(s) not in the project  {c['path']}" for c in rows) if rows else "no checkouts")


def cmd_delegated(a: argparse.Namespace, h) -> None:
    items = h.delegated_items()
    print(json.dumps(items, indent=1) if a.json else table_text(items) if items else "no item has run yet")
