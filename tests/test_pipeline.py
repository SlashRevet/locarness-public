"""Tests for composable opt-in 4-stage pipeline (`locarness/pipeline.py`)."""
from __future__ import annotations

import pytest

from locarness.pipeline import STAGE_ORDER, PipelineConfig, StageResult, run_pipeline


def test_default_pipeline_runs_only_build_stage():
    called: list[str] = []
    handlers = {
        s: (lambda ctx, st=s: (called.append(st) or StageResult(st, True, f"{st} ok")))
        for s in STAGE_ORDER
    }
    rep = run_pipeline(PipelineConfig(), handlers)
    assert rep.ok
    assert rep.executed_stages == ("build",)
    assert called == ["build"]  # zero unasked-for stages


def test_full_opt_in_pipeline_runs_in_canonical_order():
    called: list[str] = []

    def make_h(st: str):
        def _h(ctx):
            called.append(st)
            ctx["last"] = st
            return StageResult(st, True, f"{st} ok")
        return _h

    cfg = PipelineConfig(stages=("run_heal", "build", "self_plan", "clean_build"))
    rep = run_pipeline(cfg, {s: make_h(s) for s in STAGE_ORDER})
    assert rep.ok
    assert called == ["build", "clean_build", "self_plan", "run_heal"]


def test_pipeline_stops_on_first_failure_and_rejects_unknown():
    with pytest.raises(ValueError, match="unknown pipeline stage"):
        PipelineConfig(stages=("build", "magic")).validated_stages()

    called: list[str] = []
    handlers = {
        "build": lambda ctx: (called.append("build") or StageResult("build", True)),
        "clean_build": lambda ctx: (called.append("clean_build") or StageResult("clean_build", False, "gcc err")),
        "self_plan": lambda ctx: (called.append("self_plan") or StageResult("self_plan", True)),
    }
    rep = run_pipeline(PipelineConfig(stages=("build", "clean_build", "self_plan")), handlers)
    assert not rep.ok
    assert called == ["build", "clean_build"]
