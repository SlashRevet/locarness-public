"""Tests for Item #29: Auto-Anchored Refbook `[PAT-XX]`, Cumulative Regression Ratchet, & Stage Sanity Reviewer."""
from __future__ import annotations

from pathlib import Path

from locarness.fake import ScriptedModel
from locarness.llm import Completion
from locarness.refbook import read_ref, ref_toc
from locarness.stage_gate import (
    RegressionRatchet,
    bind_stage_anchors,
    format_stage_anchor_brief,
    parse_pattern_anchors,
    review_done,
    review_stage,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_parse_and_auto_bind_engineering_patterns_refbook() -> None:
    anchors = parse_pattern_anchors(REPO_ROOT, ["docs/refs"])
    assert {"PAT-01", "PAT-02", "PAT-03", "PAT-04", "PAT-05", "PAT-06"}.issubset(anchors.keys())
    assert len(anchors["PAT-01"].invariants) == 3
    assert anchors["PAT-01"].anti_patterns

    # Existing refbook TOC & read_ref surface `[PAT-XX]` anchors cleanly
    toc = ref_toc(REPO_ROOT, ["docs/refs"])
    assert "[PAT-01]" in toc and "[PAT-02]" in toc
    hit = read_ref(REPO_ROOT, ["docs/refs"], "PAT-01")
    assert "[PAT-01.1]" in hit

    # Auto-binding from explicit citation OR keyword overlap
    b_explicit = bind_stage_anchors("Adopt PAT-02 for clocked state machine.", anchors, stage_count=3)
    assert [b.invariant_id for b in b_explicit] == ["PAT-02.1", "PAT-02.2", "PAT-02.3"]
    brief = format_stage_anchor_brief(b_explicit[1])
    assert "[PAT-02.2]" in brief and "Avoid Anti-Patterns:" in brief

    b_kw = bind_stage_anchors("Build a multi-pass rewrite transducer pipeline with sentinel borders.", anchors, stage_count=2)
    assert b_kw[0].pattern_id == "PAT-01" and b_kw[1].invariant_id == "PAT-01.2"

    # Greenfield tasks (has_existing_code=False) must NEVER adopt refactoring anchor PAT-06
    b_green = bind_stage_anchors("Create a new async run_tasks helper matching PAT-06.", anchors, stage_count=2, has_existing_code=False)
    assert all(b.pattern_id != "PAT-06" for b in b_green)


def test_regression_ratchet_distinguishes_regression_from_current_stage_failure() -> None:
    ratchet = RegressionRatchet()
    ratchet.add_check(1, "normalize", "test_norm")
    ratchet.add_check(2, "core_op", "test_core")
    ratchet.add_check(3, "extra_op", "test_extra")
    assert "RATCHET ALL PASS" in ratchet.render_script()

    # All green
    res_ok = ratchet.evaluate(lambda cmd: (0, "ok"), current_stage=3)
    assert res_ok.passed is True and res_ok.passed_count == 3

    # Stage 1 broke while working on Stage 3 -> marked REGRESSION
    res_reg = ratchet.evaluate(lambda cmd: (1, "boom") if cmd == "test_norm" else (0, "ok"), current_stage=3)
    assert res_reg.passed is False and res_reg.is_regression is True and res_reg.failed_stage == 1
    assert "REGRESSION" in res_reg.output

    # Stage 3 fails while Stages 1-2 pass -> NOT a regression
    res_cur = ratchet.evaluate(lambda cmd: (1, "todo") if cmd == "test_extra" else (0, "ok"), current_stage=3)
    assert res_cur.passed is False and res_cur.is_regression is False and res_cur.failed_stage == 3
    assert "STAGE-FAIL" in res_cur.output


def test_stage_sanity_reviewer_all_four_ab_modes() -> None:
    anchors = parse_pattern_anchors(REPO_ROOT, ["docs/refs"])
    binding = bind_stage_anchors("PAT-01", anchors, stage_count=2)[1]

    # 1. nothink
    m_nt = ScriptedModel([{"verdict": "revise", "matches_idea": False, "confidence": "high", "violated_anchors": ["PAT-01.2"], "drift_or_gap": "hardcoded single fixture", "next_target": "generate rules programmatically"}])
    v_nt = review_stage(m_nt, stage_title="Stage 2", plan_brief="transducer", binding=binding, code_summary="rules=[['a','b']]", ratchet_output="ok", mode="nothink")
    assert v_nt.verdict == "revise" and v_nt.calls == 1 and "PAT-01.2" in v_nt.violated_anchors

    # 2. fast_then_think short-circuits on clean high-confidence advance (1 call only!)
    m_fast = ScriptedModel([{"verdict": "advance", "matches_idea": True, "confidence": "high", "violated_anchors": [], "drift_or_gap": "", "next_target": "Stage 3"}])
    v_fast = review_stage(m_fast, stage_title="Stage 2", plan_brief="transducer", binding=binding, code_summary="def build(): ...", ratchet_output="ok", mode="fast_then_think")
    assert v_fast.verdict == "advance" and v_fast.calls == 1 and m_fast.profiles == ["stage_review_fast"]

    # 3. fast_then_think escalates to Think-ON confirmation when fast screen flags revise/low
    m_esc = ScriptedModel([
        {"verdict": "revise", "matches_idea": False, "confidence": "low", "violated_anchors": ["PAT-01.2"], "drift_or_gap": "maybe hardcoded", "next_target": "check"},
        {"verdict": "revise", "matches_idea": False, "confidence": "high", "violated_anchors": ["PAT-01.2"], "drift_or_gap": "confirmed hardcoded fixture", "next_target": "loop over pieces"},
    ])
    v_esc = review_stage(m_esc, stage_title="Stage 2", plan_brief="transducer", binding=binding, code_summary="x", ratchet_output="ok", mode="fast_then_think")
    assert v_esc.verdict == "revise" and v_esc.calls == 2 and m_esc.profiles == ["stage_review_fast", "stage_review_confirm"]

    # 4. think_then_json separates free Think-ON prose from No-Think strict JSON
    m_tj = ScriptedModel([
        Completion(text="Code hardcodes one input, violating PAT-01.2.", data=None, reasoning="deep check", prompt_tokens=10, completion_tokens=20, seconds=0.1, finish_reason="stop"),
        {"verdict": "revise", "matches_idea": False, "confidence": "high", "violated_anchors": ["PAT-01.2"], "drift_or_gap": "hardcoded input", "next_target": "parameterize"},
    ])
    v_tj = review_stage(m_tj, stage_title="Stage 2", plan_brief="transducer", binding=binding, code_summary="x", ratchet_output="ok", mode="think_then_json")
    assert v_tj.verdict == "revise" and v_tj.calls == 2 and m_tj.profiles == ["stage_review_prose", "stage_review_json"]


def test_review_done_fast_clears_verified_and_vetoes_premature_giveup() -> None:
    anchors = parse_pattern_anchors(REPO_ROOT, ["docs/refs"])
    b_pat4 = bind_stage_anchors("PAT-04", anchors, stage_count=3)[2]

    # Clean verified task clears in 1 fast No-Think call
    m_ok = ScriptedModel([{"verdict": "advance", "matches_idea": True, "confidence": "high", "violated_anchors": [], "drift_or_gap": "", "next_target": ""}])
    v_ok = review_done(m_ok, instruction="Build server", recent_outputs="exit 0 | All tests passed", mode="fast_then_think")
    assert v_ok.verdict == "advance" and v_ok.calls == 1

    # Premature give-up with L2=0.756 < 0.99 escalates and vetoes done
    m_bad = ScriptedModel([
        {"verdict": "revise", "matches_idea": False, "confidence": "high", "violated_anchors": ["PAT-04.3"], "drift_or_gap": "L2=0.756 below 0.99", "next_target": "improve sky model"},
        {"verdict": "revise", "matches_idea": False, "confidence": "high", "violated_anchors": ["PAT-04.3"], "drift_or_gap": "Confirmed L2=0.756 < 0.99", "next_target": "refine polynomial fit"},
    ])
    v_bad = review_done(m_bad, instruction="Match image.ppm with L2 >= 0.99", binding=b_pat4, recent_outputs="baseline L2=0.756; budget exhausted", mode="fast_then_think")
    assert v_bad.verdict == "revise" and v_bad.calls == 2 and "PAT-04.3" in v_bad.violated_anchors
