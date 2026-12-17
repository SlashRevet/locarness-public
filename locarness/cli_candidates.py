"""D-216 part 3: `lc candidates`, onboarding's candidates in a form a person can get through. Thin: parse, call `onboard.candidates`, print.

    lc candidates [list] [--status open|active|rejected] [--source S] [--path P] [--limit N]    the review list by group
    lc candidates confirm|reject|reopen (--source S | --path P | --id D-### ...) [--write] [--note TEXT]

confirm, reject and reopen print what they would change and write only with `--write` (the shape of `lc hooks`); each change is one
record event with a note, as `lc status` writes one. `lc status D-### active|rejected|open` stays for one record.
"""
from __future__ import annotations

import argparse

from .onboard import candidates as cands


def cmd_candidates(a: argparse.Namespace, store) -> int:
    found = cands.candidates(store, None if a.action != "list" else a.status)
    if a.action == "list":
        chosen = cands.select(found, source=a.source, path=a.path, ids=tuple(a.id)) if (a.source or a.path or a.id) else found
        print("\n".join(cands.review_text(chosen, a.limit)))
        return 0
    try:
        chosen = cands.select(found, source=a.source, path=a.path, ids=tuple(a.id))
    except ValueError as e:
        print(f"refused: {e}")
        return 2
    changing = cands.plan(a.action, chosen)
    to = cands.TARGETS[a.action][1]
    what = f"{len(changing)} candidates -> {to}" + (f" (of {len(chosen)} selected; the others are not {cands.TARGETS[a.action][0]})" if len(changing) != len(chosen) else "")
    if not a.write:
        print(f"would change {what}:")
        print("\n".join(cands.review_text(changing, a.limit)))
        print("add --write to write it" if changing else "nothing to change")
        return 0
    note = f"lc candidates {a.action}" + (f": {a.note}" if a.note else "") + (f" (source {a.source})" if a.source else "") + (f" (path {a.path})" if a.path else "")
    print(f"{a.action}: {cands.apply(store, a.action, changing, note)} candidates -> {to}")
    return 0


def add_parsers(sub) -> None:
    p = sub.add_parser("candidates", help="onboarding's candidates by group: list them, confirm or reject a group (D-216); writes only with --write")
    p.add_argument("action", nargs="?", default="list", choices=["list", "confirm", "reject", "reopen"])
    p.add_argument("--status", default="open", choices=["open", "active", "rejected"], help="list: which candidates (default open)")
    p.add_argument("--source", choices=list(cands.SOURCES))
    p.add_argument("--path", help="a file, or a folder and what is under it")
    p.add_argument("--id", action="append", default=[], metavar="D-###", help="repeatable")
    p.add_argument("--limit", type=int, default=cands.PER_SOURCE, help="candidates shown per source")
    p.add_argument("--note", default="")
    p.add_argument("--write", action="store_true", help="write the change (otherwise only print it)")


__all__ = ["add_parsers", "cmd_candidates"]
