"""Composable opt-in 4-stage pipeline (`build` -> `clean_build` -> `self_plan` -> `run_heal`).

Strictly opt-in: default `stages=("build",)` runs only the single requested stage with zero extra
overhead. Additional stages run only when explicitly requested by the caller.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

STAGE_ORDER: tuple[str, ...] = ("build", "clean_build", "self_plan", "run_heal")


@dataclass(frozen=True)
class PipelineConfig:
    stages: tuple[str, ...] = ("build",)
    stop_on_fail: bool = True

    def validated_stages(self) -> tuple[str, ...]:
        unknown = [s for s in self.stages if s not in STAGE_ORDER]
        if unknown:
            raise ValueError(f"unknown pipeline stage(s): {unknown}; valid: {list(STAGE_ORDER)}")
        seen: list[str] = []
        for s in STAGE_ORDER:
            if s in self.stages and s not in seen:
                seen.append(s)
        return tuple(seen)


@dataclass(frozen=True)
class StageResult:
    stage: str
    ok: bool
    summary: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PipelineReport:
    ok: bool
    executed_stages: tuple[str, ...]
    results: list[StageResult]


StageHandler = Callable[[dict[str, Any]], StageResult]


def run_pipeline(
    config: PipelineConfig,
    handlers: dict[str, StageHandler],
    context: dict[str, Any] | None = None,
) -> PipelineReport:
    """Run only the opted-in stages in canonical order, sharing `context` across stages."""
    stages = config.validated_stages()
    ctx: dict[str, Any] = dict(context or {})
    results: list[StageResult] = []
    executed: list[str] = []

    for stage in stages:
        fn = handlers.get(stage)
        if fn is None:
            results.append(StageResult(stage, False, f"no handler registered for stage {stage!r}"))
            executed.append(stage)
            if config.stop_on_fail:
                return PipelineReport(False, tuple(executed), results)
            continue
        res = fn(ctx)
        results.append(res)
        executed.append(stage)
        if not res.ok and config.stop_on_fail:
            return PipelineReport(False, tuple(executed), results)

    all_ok = all(r.ok for r in results)
    return PipelineReport(all_ok, tuple(executed), results)
