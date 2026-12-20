"""The `lc` argument parser: one builder per command (split out of `cli.main`, D-047 a).

Part of the CLI (the script side): `cli.main` calls `lc_parser()`, then dispatches the parsed command to its
handler in `cli.py`. The builders run in `_PARSER_BUILDERS` order, which is the order `lc --help` lists the commands.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import config as config_mod
from .cli_candidates import add_parsers as add_candidates_parsers
from .cli_door import add_parsers as add_door_parsers
from .cli_delegated import add_parsers as add_delegated_parsers
from .cli_escalate import add_parsers as add_escalate_parsers
from .cli_goals import add_parsers as add_goals_parsers
from .cli_headless import add_parsers as add_headless_parsers


def lc_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="lc", description="Locarness store CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for build in _PARSER_BUILDERS:
        build(sub)
    return ap


def _init_parser(sub) -> None:
    sub.add_parser("init")


def _start_parser(sub) -> None:
    st0 = sub.add_parser("start")
    st0.add_argument("--initial", action="store_true", help="ONBOARD-1: the first, read-only run on this project")


def _domain_parser(sub) -> None:
    d = sub.add_parser("domain")
    dsub = d.add_subparsers(dest="dcmd", required=True)
    da = dsub.add_parser("add")
    da.add_argument("tag")
    da.add_argument("title")
    da.add_argument("--code", action="store_true")
    da.add_argument("--desc", default="")
    dsub.add_parser("list")


def _say_parser(sub) -> None:
    say = sub.add_parser("say")
    say.add_argument("tag")
    say.add_argument("text")
    say.add_argument("--user", action="store_true", help="author is the user (default: model)")
    say.add_argument("--important", action="store_true")


def _resolve_parser(sub) -> None:
    r = sub.add_parser("resolve")
    r.add_argument("anchor")


def _record_parser(sub) -> None:
    rec = sub.add_parser("record")
    rsub = rec.add_subparsers(dest="rcmd", required=True)
    ra = rsub.add_parser("add")
    ra.add_argument("kind")
    ra.add_argument("title")
    ra.add_argument("--body", default="")
    ra.add_argument("--domain", action="append", required=True)
    ra.add_argument("--from", dest="from_", action="append", default=[], help="anchor it was worked out in")
    ra.add_argument("--status")
    ra.add_argument("--author", default="user")


def _supersede_parser(sub) -> None:
    sup = sub.add_parser("supersede")
    sup.add_argument("id")
    sup.add_argument("title")
    sup.add_argument("--body", default="")
    sup.add_argument("--from", dest="from_", action="append", default=[])


def _show_parser(sub) -> None:
    show = sub.add_parser("show")
    show.add_argument("id")


def _item_parser(sub) -> None:
    it = sub.add_parser("item")
    isub = it.add_subparsers(dest="icmd", required=True)
    ia = isub.add_parser("add")
    ia.add_argument("title")
    ia.add_argument("--goal", required=True)
    ia.add_argument("--primary", required=True)
    ia.add_argument("--accept", required=True)
    ia.add_argument("--touches", action="append", default=[])
    ia.add_argument("--budget", type=int, default=30)
    ia.add_argument("--frame", default="", help="one line: task type + what to watch (PLAN-5)")
    ia.add_argument("--from", dest="from_", action="append", default=[])
    ia.add_argument("--hooks", default="", help="opt-in moment hooks by name, comma-separated, e.g. prove,minimap (D-049, D-050)")
    ia.add_argument("--goals", default="", help="the item's own goals file, workspace-relative, e.g. tests/goals_L9a.rs; with --hooks "
                                                "prove its goals are the item's goals and the budget gets 2 steps per goal (D-124, D-125)")
    ia.add_argument("--record", type=Path, default=None, help="a goal record (TOML) in place of a goals file: checked on the workspace's head, rendered to --goals, "
                                                              "committed alone, and the item added on it (D-219); needs --hooks prove and --goals")


def _status_parser(sub) -> None:
    st = sub.add_parser("status")
    st.add_argument("id")
    st.add_argument("status")
    st.add_argument("--note", default="")


def _search_parser(sub) -> None:
    se = sub.add_parser("search")
    se.add_argument("text")
    se.add_argument("--domain")


def _chat_parser(sub) -> None:
    ch = sub.add_parser("chat")
    ch.add_argument("--after", type=int, default=0)


def _approve_parser(sub) -> None:
    ap_ = sub.add_parser("approve")
    ap_.add_argument("id")


def _model_parser(sub) -> None:
    mo = sub.add_parser("model")
    mo.add_argument("action", choices=["up", "status"])
    mo.add_argument("profile", nargs="?", choices=list(config_mod.PROFILES))


def _run_parser(sub) -> None:
    ru = sub.add_parser("run")
    ru.add_argument("id", nargs="?")
    ru.add_argument("--resume", type=int)


def _runs_parser(sub) -> None:
    rs = sub.add_parser("runs")
    rs.add_argument("id", nargs="?")


def _link_parser(sub) -> None:
    li = sub.add_parser("link")
    li.add_argument("from_id")
    li.add_argument("to_id")
    li.add_argument("type")


def _review_parser(sub) -> None:
    sub.add_parser("review")


def _reviewed_parser(sub) -> None:
    rv = sub.add_parser("reviewed")
    rv.add_argument("id")
    rv.add_argument("--note", default="")


def _stats_parser(sub) -> None:
    st = sub.add_parser("stats")
    st.add_argument("--json", action="store_true", dest="as_json")


_PARSER_BUILDERS = (
    _init_parser, _start_parser, _domain_parser, _say_parser, _resolve_parser, _record_parser, _supersede_parser,
    _show_parser, _item_parser, _status_parser, _search_parser, _chat_parser, _approve_parser, _model_parser,
    _run_parser, _runs_parser, _link_parser, _review_parser, _reviewed_parser, _stats_parser, add_door_parsers, add_candidates_parsers, add_goals_parsers, add_delegated_parsers, add_escalate_parsers, add_headless_parsers,
)
