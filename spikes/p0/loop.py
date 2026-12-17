"""P0 spike: a minimal code-mode run on one benchmark item (PLAN.md §18 P0, §10.6).

No store and no feeder yet. Every step gets a fresh prompt (D-012), built in this order so that
consecutive steps share their prefix and the server can reuse its KV cache (FEED-5):

    system rules + actions      frozen
    project spec + task         frozen
    steps so far                append-only (results clipped once, when recorded)
    current files               rebuilt every step
    instruction                 fixed

The model returns exactly one schema-constrained action per step (D-013).
"""
from __future__ import annotations

import difflib
import re
import shlex
import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from bench.kit import TEST_CMD, Item, Project
from locarness import review as rv
from locarness.actions import Action, action_schema, describe, validate
from locarness.llm import ChatModel
from locarness.sandbox import clip, run_in_sandbox

ACTIONS = [
    Action("read_file", "show a file of the workspace", {"path": "string"}),
    Action("write_file", "create or overwrite a file under sheet/ with its full content", {"path": "string", "content": "string"}),
    Action("replace", "replace the exact text `old` (must occur exactly once) with `new` in a file under sheet/", {"path": "string", "old": "string", "new": "string"}),
    Action("run_tests", "run all tests and show the result", {}),
    Action("done", "finish the task; the acceptance tests run, and if they fail you continue", {"summary": "string"}),
    Action("give_up", "stop because the task cannot be done; explain why", {"reason": "string"}),
]
SCHEMA = action_schema(ACTIONS)

SYSTEM = f"""You are a careful software engineer working in a Python repository, one action at a time.

Reply with exactly ONE JSON object: {{"note": "<what you do and why, one or two sentences>", "call": {{"action": "<name>", "args": {{...}}}}}}

Actions:
{describe(ACTIONS)}

Rules:
- Change only files under sheet/. Never modify tests.
- The current content of every file is shown below on each step; you do not need read_file for those.
- Prefer `replace` for small changes to existing files; use `write_file` for new files or rewrites.
- Run the tests before you call `done`.
"""

# TEST-1 (D-044 a): rule tests first, written by the model into its own folder, run by code.
MODEL_TESTS = "tests_model"
MODEL_TEST_CMD = f"python3 -m unittest discover -s {MODEL_TESTS} -t ."
ACTIONS_T1 = [
    ACTIONS[0],
    Action("write_file", "create or overwrite a file under sheet/ or tests_model/ with its full content", {"path": "string", "content": "string"}),
    Action("replace", "replace the exact text `old` (must occur exactly once) with `new` in a file under sheet/ or tests_model/", {"path": "string", "old": "string", "new": "string"}),
    Action("run_tests", "run all tests (tests/ and tests_model/) and show the result", {}),
    Action("tests_ready", "finish your rule tests in tests_model/; code checks they compile, run, and fail on the current code, then you may change sheet/", {}),
    ACTIONS[4],
    ACTIONS[5],
]
SCHEMA_T1 = action_schema(ACTIONS_T1)
_T1_RULES = """- Change only files under sheet/ and tests_model/. Never modify tests/.
- Tests first: before any change under sheet/, write unittest tests for the rules the task states into
  tests_model/ (file names start with test_, import from sheet), then call tests_ready. Code checks that
  they compile, run, and FAIL on the current code; only then may you change sheet/.
- After tests_ready, tests_model/ is frozen. `done` needs both tests/ and tests_model/ to pass.
"""
SYSTEM_T1 = SYSTEM.replace(describe(ACTIONS), describe(ACTIONS_T1)).replace("- Change only files under sheet/. Never modify tests.\n", _T1_RULES)

FILES_LINE = "- The current content of every file is shown below on each step; you do not need read_file for those.\n"
# NAIVE-1 (D-045 b): the same rules without the files section, so the model reads files itself.
NAIVE_SYSTEM = SYSTEM.replace(FILES_LINE, "")

RESULT_CLIP = 1500
CHARS_PER_TOKEN = 3.64  # measured over the 30 ab-noframe item runs (prompt_chars / prompt_tokens)
NAIVE_PROMPT_TOKENS = 12288  # naive arm: 16k window minus NAIVE_MAX_TOKENS
NAIVE_MAX_TOKENS = 4096  # 2.5x the largest step output seen (1582)
EDITS_BEFORE_TEST = 3  # LOOP-2: edits in a row without running the tests
EDIT_ACTIONS = {"write_file", "replace"}


def _state_hash(ws: Path) -> str:
    """Hash of everything the model can change; equal hashes mean the files are back to a known state."""
    h = hashlib.sha256()
    for path in sorted((ws / "sheet").rglob("*.py")):
        h.update(str(path.relative_to(ws)).encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()


class LoopGuard:
    """Code-side guards against going in circles (PLAN.md LOOP-1, LOOP-2; PRIN-2).

    Small models lose track of state: they re-apply the same edit, undo it, re-apply it, or keep
    editing on a stale test result. The guard notices it from the workspace and the action history
    and appends a short notice to the action's result. It never blocks an action.
    """

    def __init__(self, ws: Path, enabled: bool = True):
        self.enabled = enabled
        self.seen = {_state_hash(ws): 0}
        self.edits_since_test = 0

    def after(self, n: int, name: str, ws: Path, *, tested: bool = False) -> str:
        """Notices for the result of step `n`. `tested`: the harness already ran the tests (LOOP-3)."""
        if not self.enabled:
            return ""
        notes = []
        if name in EDIT_ACTIONS:
            self.edits_since_test = 0 if tested else self.edits_since_test + 1
            state = _state_hash(ws)
            if state in self.seen:
                notes.append(
                    f"LOOP: the files are now exactly as they were after step {self.seen[state]}. "
                    "You are going in circles. Run the tests and read the actual error before editing again."
                )
            else:
                self.seen[state] = n
            if self.edits_since_test >= EDITS_BEFORE_TEST:
                notes.append(f"You have edited {self.edits_since_test} times without running the tests; run_tests now.")
        elif name in ("run_tests", "done"):
            self.edits_since_test = 0
        return ("\n" + "\n".join(notes)) if notes else ""


class TestFirst:
    """TEST-1 phases, enforced by code: "tests" (only tests_model/ may change) until `tests_ready` has
    checked the tests compile, run, and fail on the start state; then "implement" (tests_model/ frozen,
    `done` needs both suites green). The checks are ACCEPT-0's idea applied to the model's own tests."""

    def __init__(self, ws: Path):
        self.phase = "tests"
        (ws / MODEL_TESTS).mkdir(exist_ok=True)
        (ws / MODEL_TESTS / "__init__.py").write_text("")
        self.stats = {"t1_ready_step": None, "t1_ready_refused": 0, "t1_edits_refused": 0, "t1_tests": 0, "t1_done_failed_own": 0}

    def refuse_write(self, p: Path, ws: Path) -> str | None:
        in_tests = p.is_relative_to((ws / MODEL_TESTS).resolve())
        if self.phase == "tests" and not in_tests:
            self.stats["t1_edits_refused"] += 1
            return "TEST-1: tests first. Write your rule tests under tests_model/, then call tests_ready; sheet/ stays closed until then."
        if self.phase == "implement" and in_tests:
            self.stats["t1_edits_refused"] += 1
            return "TEST-1: tests_model/ is frozen after tests_ready; change sheet/ until your tests pass."
        return None

    def ready(self, n: int, ws: Path) -> str:
        if self.phase != "tests":
            return "TEST-1: tests_ready was already accepted; tests_model/ is frozen."
        files = sorted((ws / MODEL_TESTS).glob("test_*.py"))
        problem = None
        if not files:
            problem = "no test files: write tests_model/test_<something>.py first"
        else:
            # compile() writes nothing; py_compile would need a writable __pycache__ in the sandbox mount
            check = "import sys\nfor f in sys.argv[1:]: compile(open(f).read(), f, 'exec')"
            comp = run_in_sandbox(f"python3 -c {shlex.quote(check)} " + " ".join(str(f.relative_to(ws)) for f in files), ws, timeout=60)
            if comp.exit_code != 0:
                problem = f"your tests do not compile:\n{clip(comp.output, 6000)}"
        if problem is None:
            r = run_in_sandbox(MODEL_TEST_CMD, ws, timeout=60)
            m = re.search(r"Ran (\d+) tests?", r.output)
            ran = int(m.group(1)) if m else 0
            if ran == 0:
                problem = f"no test ran:\n{clip(r.output, 6000)}"
            elif r.exit_code == 0:
                problem = f"your {ran} tests already PASS on the current code, so they check nothing new; test the rules the task adds."
        if problem:
            self.stats["t1_ready_refused"] += 1
            return f"TEST-1: tests_ready refused: {problem}"
        # unittest counts a module that fails to import as 1 test, so count the methods in the source
        methods = sum(len(re.findall(r"^\s+def test\w*\(", f.read_text(), re.M)) for f in files)
        self.phase, self.stats["t1_ready_step"], self.stats["t1_tests"] = "implement", n, methods
        return f"TEST-1: accepted, {ran} tests fail on the current code as they should. tests_model/ is now frozen; implement under sheet/.\n{clip(r.output, 800)}"


@dataclass
class StepLog:
    n: int
    note: str
    action: str
    args: dict
    result: str
    valid: bool
    seconds: float
    prompt_tokens: int
    completion_tokens: int
    reasoning_chars: int
    finish_reason: str


@dataclass
class RunResult:
    item: str
    model: str
    end_reason: str  # accepted | budget | give_up | error
    steps: int
    invalid_steps: int
    seconds: float
    hidden_passed: int
    hidden_total: int
    regressions: list[str]
    step_seconds: list[float] = field(default_factory=list)
    reviews: int = 0  # REVIEW-1 (experiment C): review steps run
    reviews_sent_back: int = 0
    reviews_invalid: int = 0  # unusable answer or failed call; counted as accept
    review_seconds: float = 0.0
    t1_ready_step: int | None = None  # TEST-1: step on which tests_ready was accepted
    t1_ready_refused: int = 0
    t1_edits_refused: int = 0
    t1_tests: int = 0  # tests the model wrote (ran at tests_ready)
    t1_done_failed_own: int = 0  # done attempts that failed only on the model's own tests


def _files_section(ws: Path, item: Item) -> str:
    """Current content of the package plus the item's acceptance test; other tests by name only."""
    parts = []
    for path in sorted((ws / "sheet").rglob("*.py")):
        rel = path.relative_to(ws)
        parts.append(f"## {rel}\n```python\n{path.read_text()}```")
    for path in sorted((ws / MODEL_TESTS).glob("test_*.py")):  # TEST-1 only; absent otherwise
        parts.append(f"## {path.relative_to(ws)} (your rule tests)\n```python\n{path.read_text()}```")
    visible = ws / "tests" / item.visible
    parts.append(f"## {visible.relative_to(ws)} (acceptance test, read-only)\n```python\n{visible.read_text()}```")
    others = sorted(p.name for p in (ws / "tests").glob("test_*.py") if p.name != item.visible)
    if others:
        parts.append("Other tests (read-only, must keep passing): " + ", ".join(others))
    return "\n\n".join(parts)


def _sheet_files(ws: Path) -> dict[str, str]:
    return {str(p.relative_to(ws)): p.read_text() for p in sorted((ws / "sheet").rglob("*.py"))}


def _sheet_diff(ws: Path, start: dict[str, str]) -> str:
    """Unified diff of sheet/ against the start state (the workspaces are not git repos)."""
    now = _sheet_files(ws)
    out = []
    for rel in sorted(start.keys() | now.keys()):
        a, b = start.get(rel, ""), now.get(rel, "")
        if a != b:
            out.extend(difflib.unified_diff(
                a.splitlines(keepends=True), b.splitlines(keepends=True),
                f"a/{rel}" if rel in start else "/dev/null", f"b/{rel}" if rel in now else "/dev/null",
            ))
    return "".join(out)


def _review(model: ChatModel, item: Item, ws: Path, start: dict[str, str], max_tokens: int) -> tuple[dict | None, str, dict, object]:
    """One REVIEW-1 call. Returns (review or None if unusable, error, log info, completion or None)."""
    messages = rv.prompt(item.request, _sheet_diff(ws, start), _files_section(ws, item))
    info = {"prompt_chars": sum(len(m["content"]) for m in messages)}
    try:
        c = model.complete(messages, rv.SCHEMA, schema_name="review", max_tokens=max_tokens, temperature=0.3)
    except Exception as e:
        return None, f"model call failed: {e}", info, None
    checked = rv.validate(c.data) if c.data is not None else f"invalid JSON: {c.parse_error} (finish {c.finish_reason})"
    if isinstance(checked, str):
        info["raw"] = c.text  # in full: a cut-off review must stay readable
        return None, checked, info, c
    return checked, "", info, c


def task_text(project: Project, item: Item, handover: str = "", frame: str = "") -> str:
    """The task as every solver sees it: the local model here, an outside agent in spikes/ceiling.py."""
    return (
        f"# Project conventions\n{project.spec}\n"
        + (f"# Handover from the previous steps of this work\n{handover.strip()}\n\n" if handover else "")
        + f"# Task {item.id}: {item.title}\n"
        + (f"Frame: {frame.strip()}\n\n" if frame else "")  # PLAN-5 / D-037 (a), same place as locarness/run.py
        + f"{item.request.strip()}\n\n"
        f"Acceptance: `{TEST_CMD}` must pass, including tests/{item.visible}."
    )


def _prompt(project: Project, item: Item, ws: Path, steps: list[StepLog], handover: str = "", frame: str = "", tf: TestFirst | None = None) -> list[dict]:
    task = task_text(project, item, handover, frame)
    if steps:
        history = "\n\n".join(
            f"[{s.n}] note: {s.note}\n    action: {s.action} {json.dumps(_short_args(s.args))}\n    result: {s.result}"
            for s in steps
        )
    else:
        history = "(none yet)"
    user = (
        f"{task}\n\n# Steps so far\n{history}\n\n# Current files\n{_files_section(ws, item)}\n\n"
        + (_phase_line(tf) if tf else "")
        + "Return the next action as one JSON object."
    )
    return [{"role": "system", "content": SYSTEM_T1 if tf else SYSTEM}, {"role": "user", "content": user}]


def _phase_line(tf: TestFirst) -> str:
    if tf.phase == "tests":
        return "Phase: TESTS FIRST. Write rule tests under tests_model/, then call tests_ready. sheet/ is closed.\n"
    return "Phase: IMPLEMENT. tests_model/ is frozen; make tests/ and tests_model/ pass, then call done.\n"


def _naive_start(project: Project, item: Item, ws: Path, handover: str = "", frame: str = "") -> str:
    """The naive arm's first message: the task and the file names only, as a plain agent loop gets them."""
    names = sorted(str(p.relative_to(ws)) for d in ("sheet", "tests") for p in (ws / d).rglob("*.py") if "__pycache__" not in p.parts)
    return (
        f"{task_text(project, item, handover, frame)}\n\n# Files in the workspace\n" + "\n".join(names)
        + "\n\nReturn the next action as one JSON object."
    )


def _naive_messages(start: str, turns: list[tuple[str, str]], limit_tokens: int) -> tuple[list[dict], int]:
    """System + task + as many recent (action, result) turns as fit; the oldest whole turns are dropped.
    Returns (messages, turns dropped). The system message and the task always stay."""
    fixed = len(NAIVE_SYSTEM) + len(start)
    kept = list(turns)
    while kept and (fixed + sum(len(a) + len(r) for a, r in kept)) / CHARS_PER_TOKEN > limit_tokens:
        kept.pop(0)
    messages = [{"role": "system", "content": NAIVE_SYSTEM}, {"role": "user", "content": start}]
    for action, result in kept:
        messages += [{"role": "assistant", "content": action}, {"role": "user", "content": result}]
    return messages, len(turns) - len(kept)


def _short_args(args: dict) -> dict:
    """File contents are visible in the files section; the history only names them."""
    return {k: (f"<{len(v)} chars>" if k in ("content", "old", "new") and isinstance(v, str) and len(v) > 120 else v) for k, v in args.items()}


def _safe_path(ws: Path, rel: str, *, write: bool, tf: TestFirst | None = None) -> Path | str:
    p = (ws / rel).resolve()
    if not p.is_relative_to(ws.resolve()):
        return f"path {rel!r} is outside the workspace"
    if write:
        writable = ["sheet"] + ([MODEL_TESTS] if tf else [])
        if not any(p.is_relative_to((ws / d).resolve()) for d in writable):
            return f"only files under {' or '.join(d + '/' for d in writable)} may be changed, not {rel!r}"
        if tf and (refused := tf.refuse_write(p, ws)):
            return refused
    return p


def _execute(name: str, args: dict, ws: Path, tf: TestFirst | None = None, n: int = 0) -> tuple[str, str | None]:
    """Run one action. Returns (result text, end reason or None)."""
    if name == "read_file":
        p = _safe_path(ws, args["path"], write=False)
        if isinstance(p, str):
            return p, None
        return (p.read_text() if p.is_file() else f"no such file: {args['path']}"), None
    if name == "write_file":
        p = _safe_path(ws, args["path"], write=True, tf=tf)
        if isinstance(p, str):
            return p, None
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(args["content"])
        return f"wrote {args['path']} ({len(args['content'].splitlines())} lines)", None
    if name == "replace":
        p = _safe_path(ws, args["path"], write=True, tf=tf)
        if isinstance(p, str):
            return p, None
        if not p.is_file():
            return f"no such file: {args['path']}", None
        text = p.read_text()
        count = text.count(args["old"])
        if count != 1:
            return f"`old` occurs {count} times in {args['path']}; it must occur exactly once", None
        p.write_text(text.replace(args["old"], args["new"]))
        return f"replaced in {args['path']}", None
    if name == "run_tests":
        r = run_in_sandbox(TEST_CMD, ws, timeout=60)
        if tf:
            o = run_in_sandbox(MODEL_TEST_CMD, ws, timeout=60)
            return f"tests/: exit {r.exit_code}\n{clip(r.output, 6000)}\n\ntests_model/: exit {o.exit_code}\n{clip(o.output, 6000)}", None
        return f"exit {r.exit_code}\n{clip(r.output, 6000)}", None
    if name == "tests_ready" and tf:
        return tf.ready(n, ws), None
    if name == "done":
        if tf and tf.phase == "tests":
            return "TEST-1: call tests_ready before done; your rule tests come first.", None
        r = run_in_sandbox(TEST_CMD, ws, timeout=60)
        if tf and r.exit_code == 0:
            o = run_in_sandbox(MODEL_TEST_CMD, ws, timeout=60)
            if o.exit_code != 0:
                tf.stats["t1_done_failed_own"] += 1
                return f"acceptance tests pass, but YOUR rule tests in tests_model/ FAIL, keep working:\nexit {o.exit_code}\n{clip(o.output, 6000)}", None
        if r.exit_code == 0:
            return "acceptance tests pass", "accepted"
        return f"acceptance tests FAIL, keep working:\nexit {r.exit_code}\n{clip(r.output, 6000)}", None
    if name == "give_up":
        return "stopped", "give_up"
    return f"unknown action {name}", None


def run_item(
    model: ChatModel,
    project: Project,
    item: Item,
    work: Path,
    *,
    max_steps: int = 20,
    max_tokens: int = 8192,
    log_path: Path | None = None,
    guards: bool = True,
    auto_test: bool = False,
    workspace: Path | None = None,
    handover: str = "",
    score: bool = True,
    frame: str = "",
    review: bool = False,
    review_tokens: int = 4096,
    naive: bool = False,
    naive_limit: int = NAIVE_PROMPT_TOKENS,
    test_first: bool = False,
) -> RunResult:
    """Run one item. `workspace`: continue in an existing workspace instead of a fresh one
    (used to chain the sub-items of a split, MOD-7); `handover`: what earlier sub-items did.
    `review`: the first `done` whose acceptance passes is followed by one REVIEW-1 step, which may
    send the run back (experiment C); the next passing `done` is accepted directly.
    `naive`: NAIVE-1 (D-045 b), a plain agent loop for the ablation: the history is appended as chat
    turns and the oldest are dropped at `naive_limit` tokens, no files section, no guards.
    `test_first`: TEST-1 (D-044 a), rule tests in tests_model/ before any sheet/ edit (see TestFirst)."""
    if test_first and naive:
        raise ValueError("test_first and naive are separate experiments")
    ws = workspace or work / "ws"
    if workspace is None:
        project.make_workspace(item, ws)
    guard = LoopGuard(ws, enabled=guards and not naive)
    tf = TestFirst(ws) if test_first else None
    if naive:
        max_tokens = NAIVE_MAX_TOKENS
        naive_first, turns = _naive_start(project, item, ws, handover, frame), []
    start = _sheet_files(ws)
    reviewed = False
    rstats = {"reviews": 0, "reviews_sent_back": 0, "reviews_invalid": 0, "review_seconds": 0.0}
    steps: list[StepLog] = []
    end_reason = "budget"
    t0 = time.monotonic()
    log = log_path.open("w") if log_path else None
    n = 0
    try:
        while n < max_steps:
            n += 1
            dropped = 0
            if naive:
                messages, dropped = _naive_messages(naive_first, turns, naive_limit)
            else:
                messages = _prompt(project, item, ws, steps, handover, frame, tf)
            try:
                c = model.complete(messages, SCHEMA_T1 if tf else SCHEMA, max_tokens=max_tokens, temperature=0.3)
            except Exception as e:  # server error: record and stop this item
                steps.append(StepLog(n, "", "", {}, f"model call failed: {e}", False, 0, 0, 0, 0, "error"))
                end_reason = "error"
                break
            checked = validate(c.data, ACTIONS_T1 if tf else ACTIONS) if c.data is not None else f"invalid JSON: {c.parse_error}"
            if isinstance(checked, str):
                result, valid, name, args, note, end = f"invalid action: {checked}", False, "", {}, "", None
            else:
                name, args, note = checked
                result, end = _execute(name, args, ws, tf, n)
                tested = False
                if auto_test and name in EDIT_ACTIONS and not result.startswith(("only files", "path ", "no such", "`old`")):
                    # LOOP-3: code runs the tests after every edit, so the model never edits on a stale result
                    t = run_in_sandbox(TEST_CMD, ws, timeout=60)
                    result += f"\n\nTests after this edit (run by the harness): exit {t.exit_code}\n{clip(t.output, 1200)}"
                    tested = True
                result += guard.after(n, name, ws, tested=tested)
                valid = True
            step = StepLog(
                n, note, name, args, clip(result, RESULT_CLIP), valid, round(c.seconds, 2),
                c.prompt_tokens, c.completion_tokens, len(c.reasoning), c.finish_reason,
            )
            steps.append(step)
            if naive:  # read_file stays whole: it is the naive arm's only view of the files (Q2 a)
                shown = result if name == "read_file" else clip(result, RESULT_CLIP)
                turns.append((c.text, f"Result:\n{shown}\n\nReturn the next action as one JSON object."))
            if log:
                record = asdict(step) | {"prompt_chars": sum(len(m["content"]) for m in messages)}
                if naive:
                    record["history_dropped"] = dropped
                if tf:
                    record["phase"] = tf.phase
                if not valid:
                    record["raw"] = c.text[:2000]
                log.write(json.dumps(record) + "\n")
                log.flush()
            if end == "accepted" and review and not reviewed:
                reviewed = True
                if n >= max_steps:  # no step left for the review: accept unreviewed, but say so
                    if log:
                        log.write(json.dumps({"n": n, "action": "review", "review": {"skipped": "budget"}}) + "\n")
                        log.flush()
                else:
                    n += 1
                    data, error, info, rc = _review(model, item, ws, start, review_tokens)
                    sent_back = data is not None and rv.sends_back(data)
                    if data is None:
                        result = f"review unusable ({error}); accepted"
                    elif sent_back:
                        result = rv.feedback(data)
                    else:
                        result = "review: accept"
                    secs = round(rc.seconds, 2) if rc else 0.0
                    rstep = StepLog(
                        n, "harness review of the change (REVIEW-1)", "review", {}, clip(result, RESULT_CLIP), data is not None,
                        secs, rc.prompt_tokens if rc else 0, rc.completion_tokens if rc else 0,
                        len(rc.reasoning) if rc else 0, rc.finish_reason if rc else "error",
                    )
                    steps.append(rstep)
                    rstats["reviews"] += 1
                    rstats["reviews_sent_back"] += sent_back
                    rstats["reviews_invalid"] += data is None
                    rstats["review_seconds"] += secs
                    if log:
                        by_sev = {sev: sum(1 for f in data["findings"] if f["severity"] == sev) for sev in rv.SEVERITIES} if data else {}
                        info |= {"verdict": data["verdict"] if data else None, "findings_by_severity": by_sev,
                                 "sent_back": sent_back, "error": error, "data": data}
                        log.write(json.dumps(asdict(rstep) | {"review": info}) + "\n")
                        log.flush()
                    if sent_back:
                        end = None
            if end:
                end_reason = end
                break
    finally:
        if log:
            log.close()
    score = project.score(item, ws, work / "score") if score else {"hidden_passed": 0, "hidden_total": 0, "regressions": []}
    return RunResult(
        item=item.id,
        model=model.label,
        end_reason=end_reason,
        steps=len(steps),
        invalid_steps=sum(1 for s in steps if not s.valid and s.action != "review"),
        seconds=round(time.monotonic() - t0, 1),
        hidden_passed=score["hidden_passed"],
        hidden_total=score["hidden_total"],
        regressions=score["regressions"],
        step_seconds=[s.seconds for s in steps],
        **(rstats | {"review_seconds": round(rstats["review_seconds"], 2)}),
        **(tf.stats if tf else {}),
    )
