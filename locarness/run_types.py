"""The code-mode run's data types and its action set (split out of run.py, D-047 a)."""
from __future__ import annotations

from dataclasses import dataclass, field

from .actions import Action, action_schema
from .llm import Sampling
from .sandbox import SANDBOX_IMAGE
from .store import StoreError

ACTIONS = [
    Action("read_file", "show a file of the workspace", {"path": "string"}),
    Action("write_file", "create or overwrite a writable file with its full content", {"path": "string", "content": "string"}),
    Action("append_file", "append text to the end of a writable file (creates it); use it to write a long file in parts", {"path": "string", "content": "string"}),
    Action("replace", "replace the exact text `old` (must occur exactly once) with `new` in a writable file", {"path": "string", "old": "string", "new": "string"}),
    Action("run_tests", "run the acceptance command and show the result", {}),
    Action("done", "finish; the acceptance command runs, and if it fails you continue", {"summary": "string"}),
    Action("to_plan", "stop and hand the item back to planning: blocked, unsure, or a conflict with a decision", {"reason": "string"}),
]
SCHEMA = action_schema(ACTIONS)
GREP_ACTION = Action(
    "grep",
    "search text files in the workspace for a substring (returns up to 15 `file:line: snippet` hits)",
    {"pattern": "string", "path": "string"},
)
REPLACE_LINES_ACTION = Action(
    "replace_lines",
    "replace lines start_line..end_line (1-based, inclusive) in a writable file with `new` (use line numbers shown in Current files / read_part; no need to copy old text)",
    {"path": "string", "start_line": "integer", "end_line": "integer", "new": "string"},
)
EDITS = {"write_file", "append_file", "replace", "replace_lines"}


@dataclass
class RunConfig:
    write_roots: list[str] = field(default_factory=lambda: ["."])  # where the model may write
    protected: list[str] = field(default_factory=lambda: ["tests", "tests_proof", ".git", ".locarness"])  # never writable
    show_roots: list[str] | None = None  # files shown in the prompt (default: write_roots)
    spec: str = ""  # project conventions, shown on every step
    context_tokens: int = 16384  # D-034 fast-16k
    output_reserve: int = 2048  # OUT-1
    max_output_tokens: int = 4096  # STEP-1 cap per step
    sampling: Sampling | None = None  # D-200: sent whole; None = temperature only (dark)
    reply_form: str = "json"  # D-201: reply_forms.FORMS; json = D-013's constrained step, template for FreeToken (dark)
    repair_turns: int = 0  # D-201: a reply that does not read goes back this often inside the step (dark: 0)
    step_turns: str = "single"  # D-215: step_turns.STEP_TURNS; single = one call a step, continue = a reply cut at the cap with only reasoning is continued once (dark)
    result_clip: int = 1500
    file_clip: int = 12000  # chars per file in the prompt
    edits_before_test: int = 3  # LOOP-2
    auto_tests: bool = True  # LOOP-3 (D-090): at the LOOP-2 threshold code runs the tests and shows the digest; default on since 2026-10-08 (owner, on E14's no-harm screening); False = the notice
    circles_to_escalate: int = 2  # LOOP-4
    test_timeout: int = 120
    sandbox_image: str = SANDBOX_IMAGE
    sandbox_memory: str = "2g"  # D-108: the container's memory cap; a Rust project's config raises it (cargo builds crates)
    sandbox_cpus: int = 2  # D-108: the container's CPU cap
    sandbox_mounts: tuple = ()  # D-221: [sandbox] mounts (sandbox.Mount): host folders read-only and at most one cache folder writable, for every sandbox call of the project; off: ()
    sandbox_env: dict[str, str] = field(default_factory=dict)  # D-221: [sandbox] env; off: {}
    sandbox_local_exec: bool = False  # opt-in for headless execution inside a benchmark task container (no nested Docker)
    git: bool | None = None  # None: use git when the workspace is a repository
    accept_must_fail: bool = True  # ACCEPT-0: refuse a run whose acceptance already passes
    gates: list[str] = field(default_factory=list)  # GATE-1: commands run in order before the acceptance
    scripts: dict[str, list[str]] = field(default_factory=dict)  # HOOK-1 (D-040): moment -> shell commands
    test_first_dir: str = "tests_model"  # TEST-1 (opt-in hook): where the model writes its rule tests
    test_first_cmd: str = "python3 -m unittest discover -s tests_model"
    role: str | None = None  # ROLE-1: the system prompt's opening; None = run_prompt.OPENING
    cutoffs_per_run: int | None = None  # STEP-2: cutoffs per run (consecutive or not) that end it; None = off
    stall_repeats: int | None = 3  # LOOP-5: this many steps in a row repeating earlier ones exactly block the run; None = off (default on since D-076)
    list_dir_on_miss: bool = False  # a read of a missing file lists its parent directory's files
    list_roots: list[str] = field(default_factory=list)  # INV-1 (D-084): directories whose files are named under "Current files", never shown
    inventory_marks_read: bool = True  # D-101: the inventory line also marks the files a read pinned ("(shown above)"); default on since 2026-10-10 (R-214: E10 x 10, no harm); False = INV-1 as built
    edit_places: bool = True  # D-119: an edit that did not land is answered with where the note's names are, or the closest place of a missed `old`; default on since 2026-10-13 (R-501: E15 7/10 against 7/10, the answers at the right place); False = the answer without the place
    numbered_parts: bool = False  # D-121: `read_part` answers each line with its number in a gutter (`168│ code`), so a place a digest names can be found; dark until screened (R-511)
    noop_runs_checks: bool = False  # D-104: a re-send of the run's own last edit with no check since runs the checks before D-100 answers; dark until screened
    files_first: bool = True  # D-106: the current files before the steps so far in the prompt (the server reuses the prefix); default on since 2026-10-11 (R-262: E15 7/15 no harm, 5.4 s per step against 6.7); False = the order before
    minimap_sources: list[str] = field(default_factory=lambda: ["request"])  # MAP-9 (D-092): "edited" adds the edited files' names to the prompt tail every step; dark until screened
    final_check: bool = True  # D-218: a run that used its last step is checked once by what a `done` runs; a state that passes ends as accepted, marked (guards.budget_done); off = `budget` as before
    green_repeat_done: bool = True  # GREEN-1 (D-086): an identical, fully green run_tests repeat counts as done (vetoes apply); default on since 2026-10-08 (adopted after pl-inv2)
    file_view: str = "whole"  # VIEW-1 (D-072): which FileView shows files and answers reads; "whole" since D-076, "clipped" = before; "edited" = D-096 (dark until screened: an own-edited file whole up to twice file_clip)
    forbid_large_rewrite_lines: int = 0  # opt-in guard: refuse full `write_file` overwrite on existing files >= N lines; forces surgical `replace`
    enable_grep: bool = False  # opt-in bounded cross-file `grep` action (max 15 hits, never blows context)
    enable_find_symbol: bool = False  # opt-in AST-first `find_symbol` action with scoped grep fallback
    ref_roots: list[str] = field(default_factory=list)  # opt-in read-only reference manuals (`read_ref` + compact TOC)
    micro_cot: bool = False  # Item #19: selective bounded inline reasoning in `note` on high-leverage steps (No-Think + Micro-CoT)
    auto_think: bool = False  # Item #26: deterministic on-the-fly Think-ON flip on edit-thrash over the same failing test
    extensions: list[str] = field(default_factory=list)  # Item #11: opt-in extension specs (built-in add-ons, entry points, .py plugins)
    commands_file: str = ""  # Item #27: optional path to commands.toml (auto-enables `cmd_templates` extension)
    enable_replace_lines: bool = False  # opt-in line-range edit action (`replace_lines`) + numbered lines (avoids copying `old`)
    max_consecutive_timeouts: int = 3  # consecutive test timeouts (exit 124/137) before tripping a blocked circuit breaker (0 = off)
    max_consecutive_noops: int = 0  # consecutive nothing-changed no-op edits before tripping a blocked circuit breaker (0 = off)
    clean_feedback: bool = False  # Backlog #34.1 Arm A: universal Step-0/progress/regression check digests, live goal tail, dynamic Rules, jargon-free notices
    auto_think_max_tokens: int = 0  # cap max_tokens on dynamic auto_think steps (0 = use max_output_tokens; e.g. 3072 kills 35k-char cutoffs)
    note_max_length: int = 350  # JSON schema maxLength for `note` (350 kills 9B No-Think rambles; ~700 gives 27B room for inline traces)
    descriptive_tools: bool = False  # Backlog #34.1 Arm B: self-evident "Labeled Showcase" tool & arg names (reversibly aliased)

    @property
    def sandbox(self) -> dict:
        """The sandbox's settings for one call (D-221): the keywords `run_in_sandbox` takes, from one place, so no call of the project forgets the mounts or the variables."""
        return {"image": self.sandbox_image, "memory": self.sandbox_memory, "cpus": self.sandbox_cpus, "mounts": tuple(self.sandbox_mounts), "env": dict(self.sandbox_env), "local_exec": self.sandbox_local_exec}


class RunRefused(StoreError):
    """The run can't start, e.g. because the working tree has uncommitted changes (D-035)."""


@dataclass
class StepView:
    """What the prompt shows of an earlier step."""

    n: int
    note: str
    action: str
    args: dict
    result: str


@dataclass
class RunOutcome:
    run_id: int
    item_id: str
    end_reason: str
    steps: int
    files_changed: list[str]
    last_test: str
    summary_anchor: str
    commit_sha: str | None = None
    branch: str | None = None
    report: dict = field(default_factory=dict)  # SUM-1 fields
