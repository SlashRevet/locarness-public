"""Code mode: one run works on one approved plan item (PLAN.md §10.6), backed by the store.

Every step gets a fresh prompt (D-012) and returns exactly one schema-constrained action (D-013).
Everything is recorded: each step as a T record with its prompt, output, and provenance (ANC-9);
each test run as an EV record; the end of the run as a summary block in the chat (FEED-6).

Split by job (D-047 a): data types and actions in `run_types.py`, the prompt (FEED-5 order, OUT-1
trimming) in `run_prompt.py`, the end of a run (git, SUM-1, summary block) in `run_finish.py`.

Guards, all in code (PRIN-2):
    OUT-1   the prompt is estimated before sending and trimmed until the output room fits (run_prompt.py)
    STEP-1  a step cut off at the token limit without an action is kept and retried once;
            the second one in a row ends the run as `error` (D-027)
    STEP-2  opt-in (`cutoffs_per_run`): separated cutoffs count against a per-run cap; reaching it ends the run as `error`
    LOOP-1  the result says so when the files return to an earlier state
    LOOP-2  after 3 edits without a test run, the result asks for one
    LOOP-4  the second LOOP-1 in a run ends it as `blocked` (D-029)
    LOOP-5  opt-in (`stall_repeats`): steps repeating earlier steps exactly, n in a row, end the run as `blocked`

Git (when the workspace is a repository):
    - a run refuses to start on a dirty working tree (D-035): commit your own changes first
    - accepted: one commit `P-012: <title>` with a `Locarness-Run:` trailer; sha linked to the item
    - any other end: the changes go to branch `locarness/<item>-try-<n>`, the tree returns to HEAD (D-031)
    - files changed that the harness didn't write become an EV record and a notice (D-024)
    - after a commit, active decisions linked to the changed files are flagged for review (ANC-10)

Resume (D-024): `resume_run()` continues an unfinished run from its last stored step.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable

from . import contract  # noqa: F401  registers the opt-in contract hook (CONTRACT-1)
from . import gitops
from . import minimap  # noqa: F401  registers the opt-in minimap hook (MAP-9)
from . import snippet  # noqa: F401  registers the opt-in snippet hook (EXEC-1, D-091)
from . import find  # noqa: F401  registers the opt-in find hook (D-126)
from . import prove  # noqa: F401  registers the opt-in prove hook (PROVE-1)
from . import testfirst  # noqa: F401  registers the opt-in test_first hook
from .actions import validate
from .fileview import make_view
from .gates import Gates
from .hooks import HookContext, HookSet
from dataclasses import replace
from .filerank import make_ranking
from .lang import language_for
from .hooks import build as build_hooks
from .llm import ChatModel, Completion
from .run_finish import budget_end, finish_run
from .run_actions import RunActions
from .reply_forms import reply_form
from .step_turns import Asked, ask_step, step_turns
from .run_prompt import PromptBuilder, system_text
from .find_symbol import FIND_SYMBOL_ACTION
from .refbook import REF_ACTION
from .run_types import ACTIONS, EDITS, GREP_ACTION, REPLACE_LINES_ACTION, RunConfig, RunOutcome, RunRefused, StepView
from .sandbox import clip
from .scripts import Scripts
from .store import Store, StoreError, stored_step
from .testhistory import CheckHistory
from .tool_labels import apply_tool_labels, to_canonical_step
from .triage import post_error_tail, select_step_model
from .workspace import files_under


class Run(RunActions):
    """One code-mode run. Use `run_item()` unless you need the pieces."""

    def __init__(
        self,
        store: Store,
        model: ChatModel,
        item_id: str,
        workspace: Path,
        cfg: RunConfig,
        exchange_id: int | None,
        resume_run_id: int | None = None,
        project: Path | None = None,
    ):
        self.store, self.model, self.item_id, self.ws, self.cfg = store, model, item_id, Path(workspace).resolve(), cfg
        self.project = Path(project).resolve() if project else self.ws  # D-221: the project's own folder (its vocabulary, its door's files); the run's folder `ws` is a checkout of its own or the same
        self.form = reply_form(cfg.reply_form)  # D-201: how a step is asked for and read; an unknown form fails here
        self.turns = step_turns(cfg.step_turns)  # D-215: how many calls a step may take; an unknown unit fails here
        self.item = store.record(item_id)
        self.plan = store.item(item_id)
        self.primary = self.plan["primary_tag"]
        self.accept = self.plan["accept_cmd"]
        self.lang = language_for(self.accept)  # D-108: one language per run, from the acceptance command
        self.cfg = cfg = self._with_limits(cfg)
        self.budget = self.plan["budget_steps"]
        self.git = gitops.is_repo(self.ws) if cfg.git is None else cfg.git
        self.own_writes: set[str] = set()
        self.seen_refs: set[str] = set()
        self.known_external: set[str] = set()
        self.notices: list[str] = []
        self.steps: list[StepView] = []
        self.history = CheckHistory()  # D-095: seeded at Step 0 by _accept0 when clean_feedback is on
        self.run_id = self._start_or_resume(resume_run_id, exchange_id)
        self.exchange_id = exchange_id
        self.current_sid: str | None = None
        self.hooks = self._build_hooks()
        shown = (cfg.write_roots if cfg.show_roots is None else cfg.show_roots) + self.hooks.write_roots() + self.hooks.show_roots()
        self.view = make_view(cfg.file_view, self.ws, shown, cfg)
        self._rank_view(cfg)
        extra = self.hooks.actions() + self.view.actions() + ([GREP_ACTION] if cfg.enable_grep else []) + ([FIND_SYMBOL_ACTION] if cfg.enable_find_symbol else []) + ([REF_ACTION] if cfg.ref_roots else []) + ([REPLACE_LINES_ACTION] if cfg.enable_replace_lines else [])
        self._canon_actions = [a for a in ACTIONS + extra if a.name not in self.hooks.hide_actions()]
        self.actions = apply_tool_labels(self._canon_actions, cfg.descriptive_tools)
        self.schema = self.form.schema(self.actions, note_max_length=cfg.note_max_length)  # REPLY-run: D-013's action schema for json, None for template
        self.write_roots = cfg.write_roots + self.hooks.write_roots()
        self._reset_guards()
        self.last_ev = self.last_test = self.done_summary = ""
        self.start_files = self.file_hashes()
        if resume_run_id is not None:
            self._load_steps()
            self.hooks.on_resume(self.steps)
            self.view.on_resume(self.steps)
        elif notice := self.hooks.before_steps():  # LOOP-STAGES: the routine before, new runs only
            self.notices.append(notice)
        self.seen_states = {self._state(): len(self.steps)}
        self.fed = [item_id]
        self.prompt = PromptBuilder(store, item_id, self.item, self.plan, cfg, self.ws, self.fed, system_text(
            self.actions, self.hooks.rules(), cfg.role, self.form.rule(), cfg.clean_feedback), self.view, self.form.closing())

    def _start_or_resume(self, resume_run_id: int | None, exchange_id: int | None) -> int:
        """A new run starts on a clean tree (D-035) after ACCEPT-0; a resumed one keeps its id."""
        if resume_run_id is not None:
            return resume_run_id
        if self.git and not gitops.is_clean(self.ws):
            raise RunRefused(
                "the working tree has uncommitted changes: commit them first (D-035): "
                + ", ".join(gitops.changed_files(self.ws)[:10])
            )
        if self.cfg.accept_must_fail:
            self._accept0()
        return self.store.start_run(self.item_id, exchange_id)

    def _reset_guards(self) -> None:
        """The guards' counters and flags at the start of a run (SUM-1 reports them)."""
        self.edits_since_test = 0  # LOOP-2
        self.circles = 0  # LOOP-1 / LOOP-4
        self.length_cutoffs = 0  # STEP-1
        self.cutoffs_total = 0  # STEP-2
        self.stalled = False  # LOOP-5 ended the run
        self.green_done = False  # GREEN-1 (D-086) took a green repeat as done
        self.budget_done = False  # D-218: the final check at the budget's end took the state as done
        self.auto_tests = self.think_cooldown = 0  # LOOP-2b + auto_think continue_turn cooldown

    def _with_limits(self, cfg: RunConfig) -> RunConfig:
        """D-108 unit 5: language limits + context-scaled default file_clip (24 KB at >=32K ctx)."""
        return replace(cfg, spec=self.lang.spec(cfg.spec) if self.lang.limits_line else cfg.spec, file_clip=24000 if cfg.file_clip == 12000 and cfg.context_tokens >= 32768 else cfg.file_clip)

    def _rank_view(self, cfg: RunConfig) -> None:
        """D-116 (FEED-1): the view's ranking, the item's named files and goals files, once per run; a view without one
        (the clipped view) keeps its path order."""
        if hasattr(self.view, "ranking"):
            goals = [r for r in self.hooks.show_roots() if (self.ws / r).is_file()]
            self.view.ranking = make_ranking(self.ws, self.item.body, cfg.write_roots if cfg.show_roots is None else cfg.show_roots, goals,
                                             self.lang.source_suffixes, self.lang.contracts_live)

    def _build_hooks(self) -> HookSet:
        """GATE-1 and HOOK-1 (D-040) from the project config, then the item's opt-in hooks (D-047 b, D-049)."""
        ctx = HookContext(self.ws, lambda cmd, label: self._run_cmd(cmd, label, self.current_sid), lambda: len(self.steps), self.item.body,
                          lambda: sorted(self.own_writes), lang=self.lang, goals=self.plan["goals"], project=self.project)
        gates = [Gates(ctx, self.cfg)] if self.cfg.gates else []
        scripts = [Scripts(ctx, self.cfg)] if any(self.cfg.scripts.values()) else []
        return HookSet(gates + scripts + build_hooks(json.loads(self.plan["hooks"]), ctx, self.cfg))

    def _load_steps(self) -> None:
        """Rebuild the run's history from the store (resume)."""
        for row in self.store.run_steps(self.run_id):
            note, action, args = "", "", {}
            if row["valid"] and row["action"] and (data := stored_step(row)) is not None:
                checked = validate(data, self._canon_actions)
                if isinstance(checked, str) and self.cfg.descriptive_tools: checked = to_canonical_step(validate(data, self.actions), True)
                if not isinstance(checked, str): action, args, note = checked
            result = row["result"] or "(no result recorded: the harness stopped during this action)"
            self.steps.append(StepView(len(self.steps) + 1, note, action, args, self.view.keep(action, result)))
            if action in EDITS:
                self.own_writes.add(str(Path(args["path"])))
        self.circles = sum(1 for s in self.steps if "LOOP: the files" in s.result or "Files returned to the exact state" in s.result)
        if self.git: self.known_external = set(gitops.changed_files(self.ws)) - self.own_writes
        self.notices.append(f"The harness restarted; this run resumes after step {len(self.steps)}. Check the current files before continuing.")

    # -- state -----------------------------------------------------------------------------------
    def _writable_files(self) -> list[Path]:
        out = files_under(self.ws, self.write_roots)
        return [p for p in out if not any(p.resolve().is_relative_to((self.ws / d).resolve()) for d in self.cfg.protected)]

    def file_hashes(self) -> dict[str, str]:
        return {p.relative_to(self.ws).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in self._writable_files()}

    def _state(self) -> str:
        return hashlib.sha256(json.dumps(self.file_hashes(), sort_keys=True).encode()).hexdigest()

    # -- the loop --------------------------------------------------------------------------------
    def _check_external(self) -> None:
        """D-024: files changed that the harness didn't write → EV record + notice for the model."""
        if not self.git:
            return
        external = [p for p in gitops.changed_files(self.ws) if p not in self.own_writes and p not in self.known_external]
        if external:
            self.known_external |= set(external)
            ev = self.store.add_record(
                "EV", f"external edit during {self.item_id}: {', '.join(external[:5])}", "\n".join(external),
                domains=[self.primary], author="code",
            )
            self.store.link(ev, self.item_id, "evidence_for")
            self.notices.append(f"Files changed outside this run ({ev}): {', '.join(external)}. Take the current content into account.")

    def step(self, n: int) -> str | None:
        self._check_external()
        messages, est = self.prompt.build(self.steps, self.notices, self.hooks.tail() + post_error_tail(self.steps))
        self.notices = []
        if est > self.cfg.context_tokens - self.cfg.output_reserve:
            self._record(messages, None, "", {}, f"prompt does not fit: ~{est} tokens", False)
            return "error"
        max_out = max(256, min(self.cfg.max_output_tokens, self.cfg.context_tokens - est))
        try:
            asked = ask_step(self.turns, self._complete, messages, self.cfg.context_tokens - est, max_out, self.form.continue_line())  # TURNS-ask: D-215
        except Exception as e:
            if any(tok in str(e).lower() for tok in ("400", "context", "token")):
                self.prompt.chars_per_token = max(1.6, self.prompt.chars_per_token * 0.78)
                messages, est = self.prompt.build(self.steps, [], self.hooks.tail())
                max_out = max(256, min(self.cfg.max_output_tokens, self.cfg.context_tokens - est))
                try:
                    asked = ask_step(self.turns, self._complete, messages, self.cfg.context_tokens - est, max_out, self.form.continue_line())
                except Exception as e2:
                    self._record(messages, None, "", {}, f"model call failed: {e2}", False)
                    return "error"
            else:
                self._record(messages, None, "", {}, f"model call failed: {e}", False)
                return "error"
        self.prompt.calibrate(messages, getattr(asked.c, "prompt_tokens", 0))
        self.think_cooldown = 2 if asked.first is not None else max(0, self.think_cooldown - 1)
        messages, c, data, err = asked.sent, asked.c, asked.data, asked.err  # the conversation the step ended on (a continued step's follow-up)
        if c.finish_reason == "length" and data is None:  # STEP-1
            from .rewrite_split import cutoff_result_message
            self.length_cutoffs, self.cutoffs_total = self.length_cutoffs + 1, self.cutoffs_total + 1
            capped = self._cutoff_cap()  # STEP-2
            result, is_wcut = cutoff_result_message(c.text, capped)
            sid = self._record(messages, c, "", {}, result, False)
            for m in (("length_cutoff", "large_write_cutoff") if is_wcut else ("length_cutoff",)):
                self.store.add_metric(sid, m, 1)
            self._mark_turns(sid, asked)
            if capped:
                return "error"
            return "error" if self.length_cutoffs >= 2 else None
        self.length_cutoffs = 0
        checked, repaired = self._checked(data, err), False  # the repair turn comes after the continue turn (D-215): `messages` is the follow-up's when there was one
        if isinstance(checked, str) and self.cfg.repair_turns:  # REPAIR-turn: D-201, dark unless the config names it
            c, checked, repaired = self._repair(messages, c, checked, est, max_out)
        if isinstance(checked, str):
            sid = self._record(messages, c, "", {}, f"invalid action: {checked}", False)
            self._mark_repair(sid, repaired)
            self._mark_turns(sid, asked)
            return None
        name, args, note = checked
        sid = self.current_sid = self._record(messages, c, name, args, "", True, note=note)
        self._mark_repair(sid, repaired)
        self._mark_turns(sid, asked)
        result, end = self._loop5(*self.execute(name, args, sid), sid)
        self.steps[-1].result = self.view.keep(name, result)
        self.store.set_step_result(sid, result)
        return end

    def _complete(self, messages: list[dict], max_tokens: int) -> tuple[Completion, object, str | None]:
        """One step call, read by the run's reply form (D-201)."""
        is_cont = bool(messages) and messages[-1].get("content") == self.form.continue_line()
        m = select_step_model(self.model, length_cutoffs=self.length_cutoffs, auto_think=self.cfg.auto_think, steps=self.steps, history=self.history, is_continue=is_cont, think_cooldown=self.think_cooldown)
        cap = min(max_tokens, self.cfg.auto_think_max_tokens) if (self.cfg.auto_think_max_tokens and m is not self.model and not is_cont and self.length_cutoffs == 0) else max_tokens
        return (c := m.complete(messages, self.schema, max_tokens=cap, temperature=0.3, sampling=self.cfg.sampling)), *self.form.read(c.text, self.actions)

    def _checked(self, data: object, err: str | None) -> tuple[str, dict, str] | str:
        return to_canonical_step(validate(data, self.actions) if data is not None else f"{self.form.unreadable}: {err}", self.cfg.descriptive_tools)

    def _repair(self, messages: list[dict], first: Completion, error: str, est: int, max_out: int):
        """D-201: a reply that does not read goes back once inside the step, with the form's repair message; the first
        reply is kept as an EV record. Skipped, and said so, when the conversation would not fit the context."""
        ev = self.store.add_record("EV", f"repair turn in {self.item_id}: {clip(error, 80)}", first.text,
                                   domains=[self.primary], author="code")
        self.store.link(ev, self.item_id, "evidence_for")
        room = self.cfg.context_tokens - est - first.completion_tokens - 100
        if room < 256:
            return first, f"{error}; no repair turn: it would not fit the context", False
        sent = [*messages, {"role": "assistant", "content": first.text}, {"role": "user", "content": self.form.repair(error)}]
        try:
            c, data, err = self._complete(sent, min(max_out, room))
        except Exception as e:  # the step stays invalid; the next step calls again
            return first, f"{error}; the repair call failed: {e}", True
        if c.finish_reason == "length" and data is None:
            return c, "cut off at the token limit in the repair turn", True
        return c, self._checked(data, err), True

    def _mark_repair(self, sid: str, repaired: bool) -> None:
        if repaired: self.store.add_metric(sid, "repair_turn", 1)

    def _mark_turns(self, sid: str, asked: Asked) -> None:
        """D-215: a continued step says so and keeps the first call's own numbers (the merged completion carries the sums); a
        follow-up wanted and not made leaves an EV record with why (the step itself is today's)."""
        if asked.first:
            for name, value in (("continue_turn", 1), ("first_call_prompt_tokens", asked.first.prompt_tokens),
                                ("first_call_completion_tokens", asked.first.completion_tokens), ("first_call_seconds", asked.first.seconds)):
                self.store.add_metric(sid, name, value)
        if asked.note:
            ev = self.store.add_record("EV", f"continue turn in {self.item_id}: {clip(asked.note, 80)}", asked.note, domains=[self.primary], author="code")
            self.store.link(ev, self.item_id, "evidence_for")

    def _cutoff_cap(self) -> str:
        """STEP-2: separated cutoffs count against a per-run cap (two of them once cost 56% of a run); "" below it."""
        cap = self.cfg.cutoffs_per_run
        if cap is not None and self.cutoffs_total >= cap:
            return f"cut off at the token limit without an action; {self.cutoffs_total} cutoffs in this run, the cap is {cap}"
        return ""

    def _record(self, messages, c: Completion | None, action: str, args: dict, result: str, valid: bool, note: str = "") -> str:
        sid = self.store.add_step(
            mode="code",
            prompt=json.dumps(messages),
            output=c.text if c else "",
            exchange_id=self.exchange_id,
            run_id=self.run_id,
            reasoning=c.reasoning if c else "",
            action=action,
            valid=valid,
            prompt_tokens=c.prompt_tokens if c else 0,
            completion_tokens=c.completion_tokens if c else 0,
            seconds=c.seconds if c else 0.0,
            fed=self.fed,
            call=json.dumps({"note": note, "call": {"action": action, "args": args}}) if valid else "",  # CALL-stored: D-201
        )
        self.steps.append(StepView(len(self.steps) + 1, note, action, args, self.view.keep(action, result)))
        if result:
            self.store.set_step_result(sid, result)
        if c and c.prompt_tokens:  # calibrates the OUT-1 estimate over time
            self.store.add_metric(sid, "chars_per_token", sum(len(m["content"]) for m in messages) / c.prompt_tokens)
        return sid

    def finish(self, reason: str) -> RunOutcome:
        return finish_run(self, reason)


def run_item(
    store: Store,
    model: ChatModel,
    item_id: str,
    workspace: Path,
    cfg: RunConfig | None = None,
    *,
    exchange_id: int | None = None,
    on_start: Callable[[int], None] | None = None,
    on_step: Callable[[StepView], None] | None = None,
    project: Path | None = None,
) -> RunOutcome:
    """Run an approved plan item in `workspace` until it is accepted, handed back, blocked, or out of budget.

    `on_start(run_id)` is called once the run exists; `on_step(step)` after every step. `project` (D-221) is the project's own folder when `workspace` is a checkout of its own.
    """
    run = Run(store, model, item_id, workspace, cfg or RunConfig(), exchange_id, project=project)
    return _drive(run, on_start, on_step)


def resume_run(
    store: Store,
    model: ChatModel,
    run_id: int,
    workspace: Path,
    cfg: RunConfig | None = None,
    *,
    on_start: Callable[[int], None] | None = None,
    on_step: Callable[[StepView], None] | None = None,
    project: Path | None = None,
) -> RunOutcome:
    """Continue a run that never ended (the harness stopped mid-run), from its last stored step (D-024)."""
    row = store.run(run_id)
    if row["ended"] is not None:
        raise RunRefused(f"run {run_id} already ended ({row['end_reason']})")
    run = Run(store, model, row["item_id"], workspace, cfg or RunConfig(), row["exchange_id"], resume_run_id=run_id, project=project)
    return _drive(run, on_start, on_step)


def _drive(run: Run, on_start=None, on_step=None) -> RunOutcome:
    from .triage import progress_budget_extension
    if on_start: on_start(run.run_id)
    reason, limit, extended, n = None, run.budget, False, len(run.steps) + 1
    while n <= limit:
        end = run.step(n)
        if on_step: on_step(run.steps[-1])
        if end:
            reason = end
            break
        n += 1
        if n > limit and not extended and (ext := progress_budget_extension(run)) > 0:
            limit, extended = limit + ext, True
    return run.finish(reason or budget_end(run))  # D-218: the steps are used up; a resumed run already at its budget comes here too


__all__ = ["ACTIONS", "RunConfig", "RunOutcome", "RunRefused", "StepView", "resume_run", "run_item", "StoreError"]
