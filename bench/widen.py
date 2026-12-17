"""D-212 (R-791, R-792): widening a slice's write roots on a refused write, the pure part.

A slice that is not handed on, and whose attempt was refused a write to a file that an EARLIER, handed-on slice of the same split owns
(E13: the first slice owns `sheet/tokens.py`, the second needed one line in it), is attempted once more with that file added to its
write roots. A file no earlier handed-on slice owns widens nothing (E15's `sheet/refs.py` is no slice's); a protected path widens
nothing. `bench/slices.py::run_slice` carries the attempt; the functions here decide what to widen and how to say it.
"""
from __future__ import annotations

from collections.abc import Iterable

from locarness.run_actions import outside_roots_refusal
from locarness.run_types import EDITS
from locarness.store_types import stored_step

WIDEN = "widen"  # not an ending: the cause of a restart that D-212 adds to the escalation's own for one slice


def refused_writes(rows: Iterable, write_roots: list[str]) -> list[str]:
    """The files an attempt was refused a write to BY ITS WRITE ROOTS, in order, each once. The loop keeps no structured record of a
    refusal: a refused edit is a stored step whose `call` is an edit action and whose `result` is the loop's own write-roots refusal
    of that call's `path`. The path comes from the call's arguments and the result is compared with `outside_roots_refusal`, the
    function that makes the message, for that path and these roots: no path is parsed out of message text."""
    out = []
    for row in rows:
        call = (stored_step(row) or {}).get("call") or {}
        path = (call.get("args") or {}).get("path")
        if row["valid"] and call.get("action") in EDITS and isinstance(path, str) and row["result"] == outside_roots_refusal(write_roots, path):
            out.append(path)
    return list(dict.fromkeys(out))


def widening(refused: Iterable[str], owners: dict[str, str], write_roots: Iterable[str], protected: Iterable[str]) -> dict[str, str]:
    """file -> the earlier handed-on slice that owns it, for the refused files that widen the slice: owned by such a slice, not in the
    slice's roots already, and not under a protected path."""
    roots, guarded = set(write_roots), list(protected)
    return {f: owners[f] for f in refused
            if f in owners and f not in roots and not any(f == p or f.startswith(p.rstrip("/") + "/") for p in guarded)}


def widening_owners(slices: list, entries: dict[str, dict]) -> dict[str, str]:
    """file -> id of the first slice in `slices` that owns it among those whose entry was handed on: the files a later slice may be
    widened to. A slice not handed on owns nothing for this purpose."""
    owners: dict[str, str] = {}
    for s in slices:
        if entries.get(s.id, {}).get("handed_on"):
            for f in s.write_roots:
                owners.setdefault(f, s.id)
    return owners


def widened_record(widened: dict[str, str]) -> list[dict[str, str]]:
    """What a slice's entry says about its widening: the file and the slice that owned it, in order."""
    return [{"file": f, "owner": owner} for f, owner in widened.items()]
