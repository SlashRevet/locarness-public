"""D-219: `lc goals check` and `lc item add --record`, a goal record on the command line. Thin: parse, call `Harness.check_goals` / `Harness.add_item`, print.

    lc goals check --record FILE (--goal TEXT | --goal-file FILE) --accept CMD --goals PATH     the record checked on the workspace's head; exit 0 good (the sentences), 1 not (the stage and the problems)
    lc item add TITLE --goal TEXT --primary TAG --accept CMD --hooks prove --record FILE --goals PATH     the same check; a good record is written to PATH, committed alone, and the item added on it

Nothing is written for a record that is not good (the workspace's `git status` and head are as they were). Both refuse while a run is active.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def add_parsers(sub) -> None:
    g = sub.add_parser("goals", help="goal records (D-219)")
    gsub = g.add_subparsers(dest="gcmd", required=True)
    c = gsub.add_parser("check", help="check a goal record on the workspace's head; writes nothing")
    c.add_argument("--record", type=Path, required=True, help="the record file (TOML, the question-file format)")
    text = c.add_mutually_exclusive_group(required=True)
    text.add_argument("--goal", help="the item's request: what the change must do")
    text.add_argument("--goal-file", type=Path, help="the request in a file")
    c.add_argument("--accept", required=True, help="the item's acceptance command (its language comes from it)")
    c.add_argument("--goals", required=True, help="where the goals file would go, workspace-relative (Rust tests/goals_NAME.rs, Python tests_proof/test_NAME.py)")


def request_of(a: argparse.Namespace) -> str:
    return a.goal if a.goal is not None else a.goal_file.read_text(encoding="utf-8").strip()


def print_answer(answer: dict) -> int:
    """What a check says, for a person: the sentences, or the stage and the problems the way a repair message carries them; the exit code."""
    if answer["good"]:
        print(f"The record is good ({len(answer['goals'])} goals). Its sentences:")
        print("\n".join(f"- {gid}: {sentence}" for gid, sentence in answer["goals"].items()))
        return 0
    print(f"The record cannot be used ({answer['stage']}):\n" + "\n".join(answer["problems"]))
    return 1


def cmd_goals(a: argparse.Namespace, h) -> None:
    code = print_answer(h.check_goals(a.record.read_text(encoding="utf-8"), request_of(a), a.accept, a.goals))
    if code:
        sys.exit(code)


def add_with_record(a: argparse.Namespace, h) -> None:
    """`lc item add ... --record FILE --goals PATH`: prints the item's id first, as `item add` does, then the sentences; or the problems, exit 1, nothing added."""
    hooks = [x for x in a.hooks.split(",") if x]
    out = h.add_item(a.title, a.goal, a.primary, a.accept, a.touches, a.budget, a.frame, hooks, a.goals, a.record.read_text(encoding="utf-8"))
    if out["added"]:
        print(out["id"])
        print_answer(out)
        return
    print_answer(out)
    sys.exit(1)
