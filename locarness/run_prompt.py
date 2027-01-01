"""The code-mode run's prompt (split out of run.py, D-047 a).

Prompt order, stable to volatile, so consecutive steps share their prefix (FEED-5):
    system rules + actions           frozen
    project spec, domain decisions   frozen for the run
    the item                         frozen
    steps so far                     append-only
    current files                    rebuilt every step
D-106 (`files_first`, on by default since R-262): the current files before the steps so far, the notices last, so a step that changed no file
reuses the server's cached prefix through the files (the server re-read 96 % of every prompt otherwise, R-242).
OUT-1: the prompt is estimated before sending and trimmed until the output room fits.
"""
from __future__ import annotations

import json
from pathlib import Path

from .actions import Action, describe
from .blocks import one_liner
from .feedback import clean_actions, clean_rules
from .tool_labels import to_display_call
from .fileview import LAST_RESORT_FILES, FileView
from .refbook import ref_toc
from .reply_forms import JSON_CLOSING, JSON_RULE
from .run_types import ACTIONS, RunConfig, StepView
from .triage import micro_cot_notice
from .sandbox import clip
from .store import Store

CHARS_PER_TOKEN = 3.0  # conservative; P0 measured ~3.6 for code-heavy prompts


OPENING = "You are a careful software engineer working in a repository, one action at a time."


def system_text(actions: list[Action], extra_rules: str = "", opening: str | None = None,
                reply_rule: str = JSON_RULE, clean_feedback: bool = False) -> str:
    """The system message: an opening (ROLE-1 varies only this), the reply form's rule (D-201: JSON by default), actions,
    and rules. Hooks add actions and rule lines (frozen for the run)."""
    if clean_feedback:
        return f"""{opening or OPENING}

{reply_rule}

Actions:
{describe(clean_actions(actions))}

Rules:
{clean_rules(actions, extra_rules)}"""
    return f"""{opening or OPENING}

{reply_rule}

Actions:
{describe(actions)}

Rules:
- Change only writable files. Never modify tests.
- The current content of the files is shown below on each step; read_file is for other files.
- Prefer `replace` for small changes; `write_file` for new files or rewrites; `append_file` to write a long file in several parts.
- Run the tests before you call `done`.
- Never satisfy a test or goal with hardcoded/synthetic fallback data, stubbed return values, or skipped checks; the real implementation must produce the result (if something is missing, use `to_plan` and explain).
- Decisions listed below are binding. If the task conflicts with one, use `to_plan` and explain.
{extra_rules}"""


SYSTEM = system_text(ACTIONS)


class PromptBuilder:
    """Builds every step's prompt for one run. `fed` is the run's list of record ids fed to the model:
    the frozen prefix appends the binding records it shows, so the step log can cite them."""

    def __init__(self, store: Store, item_id: str, item, plan, cfg: RunConfig, ws: Path, fed: list[str],
                 system: str = SYSTEM, view: FileView | None = None, closing: str = JSON_CLOSING):
        self.store, self.item_id, self.item, self.plan, self.cfg, self.ws, self.fed = store, item_id, item, plan, cfg, ws, fed
        self.system, self.view, self.closing = system, view, closing  # R-668: the closing line is the reply form's
        self.chars_per_token: float = CHARS_PER_TOKEN
        self.frozen = self._frozen_prefix()

    def calibrate(self, messages: list[dict], actual_prompt_tokens: int) -> None:
        """Tighten chars_per_token from real server prompt_tokens so dense code/hex doesn't overflow context."""
        if actual_prompt_tokens <= 0:
            return
        total_chars = sum(len(m["content"]) for m in messages)
        if total_chars <= 0:
            return
        measured = (total_chars / actual_prompt_tokens) * 0.95
        self.chars_per_token = max(1.6, min(self.chars_per_token, measured))

    def _frozen_prefix(self) -> str:
        """Spec, binding records of the item's domains, and the item: identical for every step."""
        parts = []
        if self.cfg.spec:
            parts.append(f"# Project conventions\n{self.cfg.spec.strip()}")
        bind = []
        for tag in self.item.domains:
            for kind, label in (("D", "decision"), ("S", "steer")):
                for rec in self.store.records(kind=kind, domain=tag, status="active"):
                    if rec.id not in self.fed:
                        self.fed.append(rec.id)
                        bind.append(f"- {rec.id} ({label}, {tag}): {rec.title}" + (f" — {rec.body}" if rec.body else ""))
        if bind:
            parts.append("# Decisions and steers for this work (binding)\n" + "\n".join(bind))
        frame = self.plan["frame"]
        parts.append(
            f"# Task {self.item_id}: {self.item.title}\n"
            + (f"Frame: {frame}\n\n" if frame else "")  # PLAN-5: names the task type before the details
            + f"{self.item.body.strip()}\n\n"
            f"Domain: {self.plan['primary_tag']}. Acceptance: `{self.plan['accept_cmd']}` must pass."
        )
        if toc := ref_toc(self.ws, self.cfg.ref_roots):
            parts.append(toc)
        return "\n\n".join(parts)

    def history(self, steps: list[StepView], collapse_before: int = 0, latest_clip: int | None = None) -> str:
        if not steps:
            return "(none yet)"
        out = []
        shown_above = self.view.shown_above() if latest_clip is not None else set()
        for s in steps:
            if (line := self.view.collapse(s, s is steps[-1])) is not None:  # VIEW-1: an older read of a file shown whole
                out.append(line)
                continue
            d_act, d_args = to_display_call(s.action, s.args, getattr(getattr(self, "cfg", None), "descriptive_tools", False))
            args = {k: (f"<{len(v)} chars>" if isinstance(v, str) and len(v) > 120 else v) for k, v in d_args.items()}
            if s.n <= collapse_before and s is not steps[-1]:  # OUT-1: older steps shrink to one line; FEED-1-latest: never the latest (its answer is what the model asked for, READ-2, D-056; L3 on RustProject, 2026-10-12)
                out.append(f"[{s.n}] {d_act or 'INVALID'} {json.dumps(args)[:100]} -> {one_liner(s.result) if s.result else ''}")
            else:
                res = s.result
                if latest_clip is not None and s is steps[-1]:
                    if s.action == "read_file" and str(s.args.get("path", "")) in shown_above:
                        res = "(already shown in Current files above; use read_part for specific lines)"
                    else:
                        res = clip(res, latest_clip)
                out.append(f"[{s.n}] note: {s.note}\n    action: {d_act or 'INVALID'} {json.dumps(args)}\n    result: {res}")
        return "\n\n".join(out)

    def files(self, clip_chars: int, max_files: int | None = None) -> str:
        """The "Current files" section: the file view's (VIEW-1, D-072), then the inventory of listed roots (INV-1, D-084)."""
        shown = self.view.shown(clip_chars, max_files)
        inventory = self.view.inventory()
        return f"{shown}\n\n{inventory}" if inventory else shown

    def build(self, steps: list[StepView], notices: list[str], tail: str = "") -> tuple[list[dict], int]:
        """Messages for the next step and their estimated size; trimmed until the output room fits (OUT-1)."""
        limit = self.cfg.context_tokens - self.cfg.output_reserve
        attempts = [  # FEED-1 (D-116): the files are cut before the history is collapsed; the history is what the model did and saw
            (0, self.cfg.file_clip, None, None),
            (0, self.cfg.file_clip // 3, 8, None),  # FEED-1-files-first: eight ranked files whole, every step still whole (L3 on RustProject)
            (len(steps) - 3, self.cfg.file_clip, None, None),
            (len(steps) - 3, self.cfg.file_clip // 3, 8, None),
            (len(steps), self.cfg.file_clip // 3, 8, None),
            (len(steps), 1500, LAST_RESORT_FILES, None),  # the last resort: D-096 cuts own edits back only here (R-558)
            (len(steps), 800, 1, None),  # emergency trim for tight 16K contexts on dense code
            (len(steps), 800, 1, 1200),  # final overflow guard: dedupe/clip latest huge read_file instead of aborting
        ]
        if self.cfg.micro_cot and (mc := micro_cot_notice(steps)):
            notices = [*notices, mc]
        notice_text = ("# Notices from the harness\n" + "\n".join(f"- {n}" for n in notices) + "\n\n") if notices else ""
        for collapse, file_clip, max_files, latest_clip in attempts:
            history = f"# Steps so far\n{self.history(steps, collapse, latest_clip=latest_clip)}\n\n"
            files = f"# Current files\n{self.files(file_clip, max_files)}\n\n"
            body = files + history + notice_text if self.cfg.files_first else history + notice_text + files  # D-106
            user = f"{self.frozen}\n\n{body}{tail}{self.closing}"  # CLOSING-form: R-668
            messages = [{"role": "system", "content": self.system}, {"role": "user", "content": user}]
            est = int(sum(len(m["content"]) for m in messages) / self.chars_per_token)
            if est <= limit:
                return messages, est
        return messages, est
