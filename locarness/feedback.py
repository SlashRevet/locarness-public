"""Arm A + Option 1 (Backlog #34.1 / Audits): universal check digests with raise-site locals, post-edit hunk echo,
jargon-free notices, and dynamic Rules.

Activated by `RunConfig.clean_feedback = True` (default False until proven). Works across all repos
(SWE-bench, unknown repos, Rust/Python, and proof-driven tasks) using Step-0 + per-label check diffs.
"""
from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from .actions import Action
from .sandbox import clip
from .testhistory import newly_passing_for, newly_red, newly_red_for
from .testreport import FALLBACK_CHARS, MAX_LISTED, _END, _HEAD, _RAN, _id, _line, failures

_TITLES = {
    None: "Test suite",
    "tests": "Test suite",
    "proofs": "Task goals",
    "regression proofs": "Earlier feature checks",
}
_UNITTEST_CMD = re.compile(r"(?:^|(?<=[;&|(\n]))(\s*python3?\s+-m\s+unittest(?:\s+discover)?)(?=\s|$|[;&|)\n])")
_FRAME_HDR = re.compile(r'^[ \t]*File "[^"]+", line \d+[^\n]*$', re.M)
_LOCAL_LINE = re.compile(r"^ {4}([A-Za-z_]\w*)\s*=\s*(.+)$")
_SKIP_LOCAL_VALS = ("<module ", "<function ", "<class ", "<built-in ", " object at 0x")


def clean_actions(actions: list[Action]) -> list[Action]:
    """Align `read_file` description with Rule 2 so it never contradicts Current files."""
    return [
        replace(a, description="open a workspace file NOT already shown under Current files") if a.name == "read_file" else a
        for a in actions
    ]


def clean_rules(actions: list[Action], extra_rules: str = "") -> str:
    """Build system-prompt Rules strictly from active actions (works with canonical or descriptive names)."""
    names = {a.name for a in actions}
    pick = lambda a, b: a if a in names else (b if b in names else "")
    lines = ["- Edit only files under writable roots (leave test files unchanged)."]
    if rd := pick("read_unshown_file", "read_file"):
        lines.append(f"- Current files are shown below on every step; call `{rd}` only for files not shown above.")
    edit_parts = [
        f"`{n}` {desc}" for n, desc in (
            (pick("edit_file_replace", "replace"), "for targeted edits"),
            (pick("write_full_file", "write_file"), "to create brand-new files"),
            (pick("append_to_file", "append_file"), "to write a long file in parts"),
            (pick("edit_file_line_range", "replace_lines"), "to edit by line range"),
        ) if n
    ]
    if edit_parts:
        lines.append("- Use " + "; ".join(edit_parts) + ".")
    if (rt := pick("run_test_suite", "run_tests")) and (dn := pick("submit_solution", "done")):
        lines.append(f"- Run `{rt}` to verify your changes before calling `{dn}`.")
    tp = pick("escalate_to_planner", "to_plan")
    plan_tail = f" If required inputs are missing, call `{tp}` and explain." if tp else ""
    lines.append(
        "- Implement the real logic in writable source files so tests and goals pass genuinely "
        f"(avoid hardcoded or stubbed outputs).{plan_tail}"
    )
    conflict = f"; if the task conflicts with one, call `{tp}` and explain." if tp else "."
    lines.append(f"- Decisions and steers listed below are binding{conflict}")
    tail = f"\n{extra_rules.lstrip()}" if extra_rules.strip() else ""
    return "\n".join(lines) + tail


def with_python_locals(cmd: str) -> str:
    """Insert `--locals` right after `python3 -m unittest [discover]` (safe with subshells, redirections, and quotes)."""
    if "--locals" in cmd:
        return cmd
    return _UNITTEST_CMD.sub(r"\1 --locals", cmd)


def is_failed_check_output(res: str) -> bool:
    """True when a test/check result (legacy or clean_feedback) indicates any failing test, goal, or non-zero exit."""
    s = (res or "").lstrip()
    if not s:
        return False
    if re.search(r"(?:^|:\s)exit\s+[1-9]\d*", s, re.M):
        return True
    return any(m in s for m in ("- FAIL ", "- ERROR ", "NEWLY BROKEN", "REGRESSION", " still failing", " remaining (", " remaining:", "FAILED (", "AssertionError"))


def post_edit_hunk(before: str | None, after: str, path: str, ctx: int = 6) -> str:
    """Echo compact un-guttered post-edit lines around a `replace` hunk so the model sees live state immediately."""
    if before is None or before == after:
        return ""
    bl, al = before.splitlines(), after.splitlines()
    lo = 0
    while lo < len(bl) and lo < len(al) and bl[lo] == al[lo]:
        lo += 1
    bi, ai = len(bl) - 1, len(al) - 1
    while bi >= lo and ai >= lo and bl[bi] == al[ai]:
        bi -= 1
        ai -= 1
    start = max(0, lo - ctx)
    end = min(len(al), max(lo + 1, ai + 1) + ctx)
    if end - start > 24:
        end = start + 24
    snippet = "\n".join(al[start:end])
    if len(snippet) > 1200:
        snippet = snippet[:1200] + "\n..."
    return f"\nUpdated lines {start + 1}–{end} of {path} (now {len(al)} lines):\n```\n{snippet}\n```"


def _extract_locals_map(output: str) -> dict[str, str]:
    """Extract compact raise-site local bindings (`<=120` chars) per failure block from `unittest --locals` output."""
    heads = list(_HEAD.finditer(output))
    end = _END.search(output)
    stop = end.start() if end else len(output)
    out: dict[str, str] = {}
    for i, h in enumerate(heads):
        body = output[h.end(): (heads[i + 1].start() if i + 1 < len(heads) else stop)]
        frames = list(_FRAME_HDR.finditer(body))
        if not frames:
            continue
        tail = body[frames[-1].end():].splitlines()
        pairs: list[str] = []
        total_len = 0
        for ln in tail[1:]:  # skip source line under File "..."
            m = _LOCAL_LINE.match(ln)
            if not m:
                if pairs or (ln.strip() and not ln.startswith(" ")):
                    break
                continue
            k, v = m.group(1), m.group(2).strip()
            if k in ("self", "cls") or k.startswith("__") or any(s in v for s in _SKIP_LOCAL_VALS):
                continue
            if len(v) > 44:
                v = v[:43] + "…"
            item = f"{k}={v}"
            if pairs and total_len + len(item) + 2 > 120:
                break
            pairs.append(item)
            total_len += len(item) + 2
            if len(pairs) >= 4:
                break
        if pairs:
            name = h.group(2) + (h.group("sub") or "")
            full = h.group(3)
            where = full[: -len(h.group(2)) - 1] if full.endswith("." + h.group(2)) else full
            out[f"{where}.{name}"] = " · locals: " + ", ".join(pairs)
    return out


def format_check_digest(
    lang,
    code: int,
    output: str,
    label: str | None,
    cmd: str | None,
    prev: tuple[int, frozenset[str]] | None,
) -> str:
    """Universal factual check digest: separates passing progress, remaining failures, regressions, and raise locals."""
    title = _TITLES.get(label, label or "Test suite")
    if lang.name != "python":
        return lang.digest(code, output, label, cmd)
    ran = _RAN.search(output)
    if ran is None:
        if cmd and any(tok in cmd for tok in ("compileall", "py_compile")) and title == "Test suite":
            title = "Syntax check"
        text = output.strip()
        return f"{title} (exit {code}):\n{clip(text, FALLBACK_CHARS)}" if text else f"{title} (exit {code})"
    total, found = int(ran.group(1)), failures(output)
    ids = [_id(f) for f in found]
    prev_step, prev_failing = prev if prev is not None else (None, None)
    fresh, fixed = newly_red_for(ids, prev_failing), newly_passing_for(ids, prev_failing)
    since = f"since step {prev_step}" if prev_step is not None else ""
    fixed_note = f" (+{len(fixed)} fixed {since})" if fixed else ""
    if not found:
        return (
            f"{title}: {total}/{total} passed{fixed_note} (0 regressions)" if code == 0
            else f"{title}: {total} tests ran, exit {code} without a failing test"
        )
    passed = max(0, total - len(found))
    if label == "regression proofs":
        head = f"{title}: {passed}/{total} passed — {len(found)} {'REGRESSION' if len(found) == 1 else 'REGRESSIONS'}:"
    elif fresh:
        head = f"{title}: {passed}/{total} passed{fixed_note}, {len(found)} failing — {len(fresh)} NEWLY BROKEN {since}:"
    else:
        head = f"{title}: {passed}/{total} passed{fixed_note}, {len(found)} {'remaining' if label == 'proofs' else 'still failing'} (0 regressions):"
    locals_map = _extract_locals_map(output)
    ordered = [f for f in found if _id(f) in fresh] + [f for f in found if _id(f) not in fresh]
    lines = [head] + [
        _line(f) + locals_map.get(_id(f), "") + (" (NEWLY BROKEN)" if _id(f) in fresh else "")
        for f in ordered[:MAX_LISTED]
    ]
    if len(ordered) > MAX_LISTED:
        lines.append(f"- … and {len(ordered) - MAX_LISTED} more failing tests")
    return "\n".join(lines)


def check_block(lang, history, step_n: int, code: int, out: str, label: str | None,
                cmd: str | None, previous, since: str, clean: bool) -> tuple[str, list[str]]:
    """Format one check digest (clean or legacy) and record its per-label failing ids."""
    ids = lang.failure_ids(out)
    key = label or "tests"
    if clean:
        text = format_check_digest(lang, code, out, label, cmd, history.previous_label(key))
    elif label is None:
        text = lang.digest(code, out, newly=newly_red(ids, previous), since=since)
    else:
        text = lang.digest(code, out, label, cmd, newly_red(ids, previous), since)
    history.record_label(key, step_n, ids)
    return text, ids


def auto_test_header(n: int, clean: bool) -> str:
    return f"Automatic test check after {n} edits:" if clean else f"LOOP-2: {n} edits without a test run; the harness ran them:"


def noop_check_header(clean: bool, step: int | None = None, name: str = "") -> str:
    if step is not None:
        return (
            f"\nAutomatic test check (no tests ran since step {step}):\n"
            if clean else f"\nNOOP-1: no test had run since step {step}; the harness ran them:\n"
        )
    hint = "use surgical `replace` on the failing function instead of rewriting the whole file" if name == "write_file" else "change a DIFFERENT line, do not resend"
    return f"\nCurrent test status ({hint}):\n" if clean else f"\nNOOP-1: current test output ({hint}):\n"


def returned_header(earlier: int, clean: bool, kind: str) -> str:
    if kind == "untested":
        return (
            f"Files returned to the exact state from step {earlier} (untested); automatic test check:\n"
            if clean else f"LOOP-1: the files are as after step {earlier}, never tested before; the harness ran the checks:\n"
        )
    if kind == "green":
        return (
            f"Files returned to the exact state from step {earlier}, where all checks passed; call `done`."
            if clean else f"LOOP-1: the files are as after step {earlier}, which passed every check; call done."
        )
    return (
        f"Files returned to the exact state from step {earlier}. Check the failing test output before editing again."
        if clean else f"LOOP: the files are now exactly as they were after step {earlier}. Run the tests and read the actual error before editing again."
    )


_DIGEST_MARKERS = ("Automatic test check", "Test suite:", "Task goals:", "Earlier feature checks:", "Current test status")
_WHOLE_ACTIONS = frozenset({"read_file", "read_part", "run_tests", "done", "read_ref", "find_symbol", "grep"})


def keep_result(action: str, result: str, base_clip: int) -> str:
    """Keep read/test/search results whole; preserve auto-tested edit digests up to 4800 chars so locals aren't cut."""
    if action in _WHOLE_ACTIONS:
        return result
    if action in ("replace", "write_file", "append_file", "replace_lines") and any(m in result for m in _DIGEST_MARKERS):
        return clip(result, max(base_clip, 4800))
    return clip(result, max(base_clip, 8000) if action.startswith(("c_", "run_")) else base_clip)


def _grep_priority(rel: str) -> tuple[int, str]:
    low = rel.lower()
    parts = set(Path(low).parts)
    if parts & {"docs", "doc", "examples", "benchmarks"}:
        return (2, rel)
    if parts & {"tests", "test", "tests_proof", "tests_regress"} or Path(low).name.startswith("test_"):
        return (1, rel)
    return (0, rel)


def grep_workspace(ws: Path, base: Path, pattern: str, path_label: str = "", limit: int = 25) -> str:
    """Regex/literal cross-file search ranked so package source precedes tests/docs (max 3 hits/file first pass)."""
    pat = (pattern or "").strip()
    if not pat:
        return "grep: empty pattern"
    try:
        rx = re.compile(pat)
    except re.error:
        rx = re.compile(re.escape(pat))
    skip = {".git", ".locarness", "build", "__pycache__", "node_modules", ".venv"}
    files = [base] if base.is_file() else sorted(
        (f for f in base.rglob("*") if f.is_file() and not any(part in skip for part in f.relative_to(ws).parts)),
        key=lambda f: _grep_priority(f.relative_to(ws).as_posix()),
    )
    primary: list[str] = []
    overflow: list[str] = []
    total = 0
    for f in files:
        try:
            raw = f.read_bytes()
            if b"\x00" in raw[:1024]:
                continue
            rel = f.relative_to(ws).as_posix()
            per_file = 0
            for idx, line in enumerate(raw.decode("utf-8", errors="replace").splitlines(), 1):
                if rx.search(line):
                    total += 1
                    hit = f"{rel}:{idx}: {line.strip()[:120]}"
                    if per_file < 3 and len(primary) < limit:
                        primary.append(hit)
                        per_file += 1
                    elif len(overflow) < limit:
                        overflow.append(hit)
        except OSError:
            continue
    hits = (primary + overflow)[:limit]
    if not hits:
        return f"grep: 0 matches for {pat!r} under {path_label or '.'}"
    tail = f"\n... ({total} total matches; showing first {len(hits)})" if total > len(hits) else ""
    return "\n".join(hits) + tail
