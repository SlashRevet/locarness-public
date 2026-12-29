"""Item #29: Auto-Anchored Refbook Patterns (`[PAT-XX]`), Cumulative Regression Ratchet, & Stage Sanity Reviewer.

100% general-purpose, zero-overhead/opt-in core mechanisms:
1. `parse_pattern_anchors` + `bind_stage_anchors`: parse `[PAT-XX]` / `[PAT-XX.Y]` invariants & anti-patterns
   from any refbook Markdown under `ref_roots` and auto-bind them to execution stages.
2. `RegressionRatchet`: append-only cumulative check runner so Stage k verifies Checks 1..k and pinpoints
   exact regressions from earlier stages (never weakening or deleting prior assertions).
3. `review_stage`: stateless 1-shot or 2-step hybrid Stage Sanity Reviewer checking code + ratchet output
   against the bound `[PAT-XX.Y]` invariant & anti-patterns, supporting A/B modes:
   `nothink` | `think` | `fast_then_think` | `think_then_json`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any, Callable

from .refbook import _parse_sections, _ref_files

_PAT_HEAD_RE = re.compile(r"^\[(PAT-\d+)\]\s+(.+?)\s*$")
_INV_RE = re.compile(r"^\s*[-*]\s*`\[(PAT-\d+\.\d+)\]`\s*(.+?)\s*$")
_PAT_REF_RE = re.compile(r"\b(PAT-\d+)\b")
_WORD_RE = re.compile(r"[a-z0-9_]{3,}")

SANITY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["advance", "revise"]},
        "matches_idea": {"type": "boolean"},
        "confidence": {"type": "string", "enum": ["high", "low"]},
        "violated_anchors": {"type": "array", "items": {"type": "string"}},
        "drift_or_gap": {"type": "string"},
        "next_target": {"type": "string"},
    },
    "required": ["verdict", "matches_idea", "confidence", "violated_anchors", "drift_or_gap", "next_target"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class PatternAnchor:
    id: str
    title: str
    applies_when: str
    invariants: tuple[tuple[str, str], ...]
    anti_patterns: tuple[str, ...]


@dataclass(frozen=True)
class StageBinding:
    stage: int
    pattern_id: str
    pattern_title: str
    invariant_id: str
    invariant_text: str
    anti_patterns: tuple[str, ...]


@dataclass(frozen=True)
class SanityVerdict:
    verdict: str  # "advance" | "revise"
    matches_idea: bool
    confidence: str
    violated_anchors: tuple[str, ...]
    drift_or_gap: str
    next_target: str
    mode_used: str
    calls: int


def parse_pattern_anchors(ws: Path, ref_roots: list[str]) -> dict[str, PatternAnchor]:
    """Parse `[PAT-XX]` sections (invariants + anti-patterns) from refbook Markdown files."""
    out: dict[str, PatternAnchor] = {}
    for p in _ref_files(ws, ref_roots):
        for _rel, heading, body in _parse_sections(p, ws):
            m = _PAT_HEAD_RE.match(heading)
            if not m:
                continue
            pid, title = m.group(1), m.group(2)
            applies, invs, antis = "", [], []
            for ln in body.splitlines():
                s = ln.strip()
                if s.startswith("- **Applies when:**"):
                    applies = s.split(":**", 1)[1].strip()
                elif im := _INV_RE.match(ln):
                    invs.append((im.group(1), im.group(2)))
                elif s.startswith("- **Anti-patterns:**"):
                    raw = s.split(":**", 1)[1].strip()
                    antis = [x.strip().rstrip(".") for x in raw.split(";") if x.strip()]
            out[pid] = PatternAnchor(pid, title, applies, tuple(invs), tuple(antis))
    return out


def select_pattern_ids(text: str, anchors: dict[str, PatternAnchor], max_patterns: int = 2, *, has_existing_code: bool = True) -> list[str]:
    """Extract explicitly cited `PAT-XX` IDs, or rank top matching patterns by keyword overlap."""
    avail = anchors if has_existing_code else {k: v for k, v in anchors.items() if k != "PAT-06"}
    explicit = [pid for pid in dict.fromkeys(_PAT_REF_RE.findall(text or "")) if pid in avail]
    if explicit:
        return explicit[:max_patterns]
    q_words = set(_WORD_RE.findall((text or "").lower()))
    if not q_words:
        return []
    scored: list[tuple[int, str]] = []
    for pid, pat in avail.items():
        bag = set(_WORD_RE.findall(f"{pat.title} {pat.applies_when} {' '.join(t for _, t in pat.invariants)}".lower()))
        overlap = len(q_words & bag)
        if overlap >= 2:
            scored.append((overlap, pid))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [pid for _, pid in scored[:max_patterns]]


def bind_stage_anchors(
    plan_text: str,
    anchors: dict[str, PatternAnchor],
    *,
    stage_count: int = 3,
    pattern_ids: list[str] | None = None,
    has_existing_code: bool = True,
) -> list[StageBinding]:
    """Auto-bind Stages 1..N to exact `[PAT-XX.Y]` sub-invariants from the adopted refbook pattern(s)."""
    chosen = [pid for pid in (pattern_ids or select_pattern_ids(plan_text, anchors, has_existing_code=has_existing_code)) if pid in anchors]
    if not chosen:
        return []
    primary = anchors[chosen[0]]
    pool: list[tuple[PatternAnchor, str, str]] = [(primary, iid, itxt) for iid, itxt in primary.invariants]
    for extra_id in chosen[1:]:
        ep = anchors[extra_id]
        pool.extend((ep, iid, itxt) for iid, itxt in ep.invariants)
    if not pool:
        return []
    bindings: list[StageBinding] = []
    for idx in range(max(1, stage_count)):
        pat, iid, itxt = pool[min(idx, len(pool) - 1)]
        bindings.append(StageBinding(idx + 1, pat.id, pat.title, iid, itxt, pat.anti_patterns))
    return bindings


def format_stage_anchor_brief(binding: StageBinding | None) -> str:
    """Compact 2-3 line prompt anchor block for one stage (zero prompt bloat)."""
    if binding is None:
        return ""
    anti = "; ".join(binding.anti_patterns) if binding.anti_patterns else "none"
    return (
        f"Anchored Pattern: `[{binding.pattern_id}]` {binding.pattern_title}\n"
        f"- Stage {binding.stage} Invariant `[{binding.invariant_id}]`: {binding.invariant_text}\n"
        f"- Avoid Anti-Patterns: {anti}"
    )


@dataclass
class RatchetCheck:
    stage: int
    label: str
    cmd: str


@dataclass
class RatchetResult:
    passed: bool
    passed_count: int
    total_count: int
    failed_stage: int | None = None
    failed_label: str = ""
    is_regression: bool = False
    output: str = ""


@dataclass
class RegressionRatchet:
    """Append-only cumulative check ratchet: Stage k must pass Checks 1..k without regressing earlier stages."""

    checks: list[RatchetCheck] = field(default_factory=list)

    def add_check(self, stage: int, label: str, cmd: str) -> None:
        clean = (cmd or "").strip()
        if not clean:
            return
        if any(c.cmd == clean for c in self.checks):
            return
        self.checks.append(RatchetCheck(stage=stage, label=label.strip() or f"stage-{stage}", cmd=clean))

    def render_script(self) -> str:
        lines = ["#!/usr/bin/env bash", "set -e"]
        for i, c in enumerate(self.checks, 1):
            lines.append(f"echo '--- RATCHET [{i}/{len(self.checks)}] Stage {c.stage}: {c.label} ---'")
            lines.append(c.cmd)
        lines.append("echo 'RATCHET ALL PASS'")
        return "\n".join(lines) + "\n"

    def evaluate(self, run_fn: Callable[[str], tuple[int, str]], *, current_stage: int | None = None) -> RatchetResult:
        """Run all locked checks in order; distinguish earlier-stage regressions from current-stage failures."""
        if not self.checks:
            return RatchetResult(True, 0, 0, output="(no ratchet checks yet)")
        cur = current_stage if current_stage is not None else max(c.stage for c in self.checks)
        logs: list[str] = []
        for idx, chk in enumerate(self.checks):
            code, out = run_fn(chk.cmd)
            logs.append(f"[Stage {chk.stage}: {chk.label}] exit {code}: {(out or '').strip()[:240]}")
            if code != 0:
                reg = chk.stage < cur
                tag = "REGRESSION" if reg else "STAGE-FAIL"
                return RatchetResult(
                    passed=False,
                    passed_count=idx,
                    total_count=len(self.checks),
                    failed_stage=chk.stage,
                    failed_label=chk.label,
                    is_regression=reg,
                    output=f"{tag} on Stage {chk.stage} ({chk.label}):\n" + "\n".join(logs),
                )
        return RatchetResult(True, len(self.checks), len(self.checks), output="\n".join(logs))


def _review_messages(stage_title: str, plan_brief: str, binding: StageBinding | None, code_summary: str, ratchet_output: str) -> list[dict]:
    anchor_txt = format_stage_anchor_brief(binding) or "(no bound pattern anchor)"
    user = (
        f"## Stage Under Review: {stage_title}\n"
        f"## Bound Refbook Anchor\n{anchor_txt}\n\n"
        f"## Original Plan / Idea\n{(plan_brief or '')[:1400]}\n\n"
        f"## Current Implementation (Summary / Code)\n{(code_summary or '')[:4000]}\n\n"
        f"## Cumulative Regression Ratchet Output (Observed Facts)\n{(ratchet_output or '(none)')[:1200]}\n\n"
        "Judge strictly from Observed Facts: does the implementation faithfully match the plan and bound invariant "
        "without shortcuts, hardcoded fixtures, or anti-patterns? Return verdict `advance` or `revise`."
    )
    return [
        {"role": "system", "content": "You are a strict, concise engineering stage reviewer. Output ONLY valid JSON matching the schema."},
        {"role": "user", "content": user},
    ]


def _parse_verdict(raw_text: str, mode_used: str, calls: int) -> SanityVerdict:
    try:
        data = json.loads((raw_text or "").strip())
        return SanityVerdict(
            verdict="revise" if data.get("verdict") == "revise" else "advance",
            matches_idea=bool(data.get("matches_idea", True)),
            confidence="low" if data.get("confidence") == "low" else "high",
            violated_anchors=tuple(str(x) for x in (data.get("violated_anchors") or []) if str(x).strip()),
            drift_or_gap=str(data.get("drift_or_gap") or "").strip()[:400],
            next_target=str(data.get("next_target") or "").strip()[:300],
            mode_used=mode_used,
            calls=calls,
        )
    except Exception:
        return SanityVerdict("advance", True, "low", (), "reviewer JSON parse error; defaulting to advance", "", mode_used, calls)


def _call_profile(model: Any, thinking: bool, name: str, messages: list[dict], *, schema: dict | None, max_tokens: int) -> str:
    m = model.with_profile(thinking, None, name) if hasattr(model, "with_profile") else model
    comp = m.complete(messages, schema=schema, max_tokens=max_tokens, temperature=0.1)
    return str(getattr(comp, "text", "") or "")


def review_stage(
    model: Any,
    *,
    stage_title: str,
    plan_brief: str,
    binding: StageBinding | None,
    code_summary: str,
    ratchet_output: str,
    mode: str = "fast_then_think",
) -> SanityVerdict:
    """Stateless Stage Sanity Reviewer supporting 4 A/B modes: `nothink`, `think`, `fast_then_think`, `think_then_json`."""
    msgs = _review_messages(stage_title, plan_brief, binding, code_summary, ratchet_output)
    if mode == "nothink":
        return _parse_verdict(_call_profile(model, False, "stage_review_nt", msgs, schema=SANITY_SCHEMA, max_tokens=768), "nothink", 1)
    if mode == "think":
        return _parse_verdict(_call_profile(model, True, "stage_review_th", msgs, schema=SANITY_SCHEMA, max_tokens=4096), "think", 1)
    if mode == "think_then_json":
        prose_msgs = [
            {"role": "system", "content": "You are a strict engineering stage reviewer. Reason concisely (<=250 words) on whether the code matches the idea and bound invariant, listing any anti-patterns or gaps."},
            msgs[1],
        ]
        critique = _call_profile(model, True, "stage_review_prose", prose_msgs, schema=None, max_tokens=3072)
        ext_msgs = [
            {"role": "system", "content": "Convert the review below into ONLY valid JSON matching the schema."},
            {"role": "user", "content": critique[:3000]},
        ]
        return _parse_verdict(_call_profile(model, False, "stage_review_json", ext_msgs, schema=SANITY_SCHEMA, max_tokens=512), "think_then_json", 2)
    # Default: `fast_then_think` — 1s No-Think screen first, Think-ON confirmation only if flagged or low confidence
    first = _parse_verdict(_call_profile(model, False, "stage_review_fast", msgs, schema=SANITY_SCHEMA, max_tokens=768), "fast_then_think", 1)
    if first.verdict == "advance" and first.confidence == "high":
        return first
    confirm_msgs = [
        msgs[0],
        {"role": "user", "content": msgs[1]["content"] + f"\n\n### Fast-Screen Flag\nverdict={first.verdict}, confidence={first.confidence}, gap={first.drift_or_gap}"},
    ]
    return _parse_verdict(_call_profile(model, True, "stage_review_confirm", confirm_msgs, schema=SANITY_SCHEMA, max_tokens=3072), "fast_then_think", 2)


def review_done(
    model: Any,
    *,
    instruction: str,
    plan_brief: str = "",
    binding: StageBinding | None = None,
    code_summary: str = "",
    recent_outputs: str = "",
    self_check_output: str = "",
    mode: str = "fast_then_think",
) -> SanityVerdict:
    """Item #30: `fast_then_think` Done-Gate Sanity Check before accepting `done`.

    Clears genuinely verified completions in ~0.6s (No-Think fast screen) and escalates to Think-ON
    only when it spots an unverified threshold, failing output, crash, or budget-exhausted give-up.
    """
    evidence = "\n".join(
        part
        for part in (
            f"### Automated Self-Check\n{self_check_output}" if self_check_output else "### Automated Self-Check\n(none installed)",
            f"### Recent Tool Outputs (Observed Facts)\n{(recent_outputs or '(none)')[:2200]}",
        )
        if part
    )
    brief = (
        f"Verify EVERY explicit public requirement in the AUTHORITATIVE Task Prompt below before accepting `done` "
        f"(check every exact signature, `async`/`def`/`class` keyword, parameter name, file path, and numeric/size limit verbatim). "
        f"Return `revise` if recent outputs show failing tests, crashes/segfaults, missing runtime verification of runnable code, "
        f"unverified numeric/size thresholds, signature mismatches (e.g. sync `def` when `async` was requested), or a budget-exhausted give-up; "
        f"return `advance` (confidence=`high`) if the deliverable matches the verbatim prompt and was clearly verified.\n\n"
        f"Authoritative Public Task Prompt:\n{(instruction or '')[:1800]}"
    )
    return review_stage(
        model,
        stage_title="Final `done` Acceptance Gate",
        plan_brief=brief,
        binding=binding,
        code_summary=code_summary,
        ratchet_output=evidence,
        mode=mode,
    )


__all__ = [
    "PatternAnchor",
    "RatchetCheck",
    "RatchetResult",
    "RegressionRatchet",
    "SANITY_SCHEMA",
    "SanityVerdict",
    "StageBinding",
    "bind_stage_anchors",
    "format_stage_anchor_brief",
    "parse_pattern_anchors",
    "review_done",
    "review_stage",
    "select_pattern_ids",
]
