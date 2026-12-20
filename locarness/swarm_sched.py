"""Disjoint `write_roots` parallel swarm scheduler.

Batches slices into parallel waves ONLY when their `write_roots` are mutually disjoint and all
dependencies are satisfied. Slices sharing a file (or ancestor directory) are automatically
serialized into consecutive waves, with an optional wave-level integration gate after each wave.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, Callable, Sequence


@dataclass(frozen=True)
class SwarmSlice:
    id: str
    title: str
    write_roots: tuple[str, ...]
    depends_on: tuple[str, ...] = ()
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SliceOutcome:
    slice_id: str
    wave: int
    ok: bool
    detail: str = ""
    data: Any = None


@dataclass(frozen=True)
class SwarmReport:
    ok: bool
    waves: list[list[str]]
    outcomes: list[SliceOutcome]
    gate_failures: list[tuple[int, str]]


def _norm_root(root: str) -> str:
    p = PurePosixPath(root.replace("\\", "/").strip()).as_posix().rstrip("/")
    return "." if p in ("", ".") else p


def _paths_overlap(a: str, b: str) -> bool:
    na, nb = _norm_root(a), _norm_root(b)
    if na == "." or nb == "." or na == nb:
        return True
    return na.startswith(nb + "/") or nb.startswith(na + "/")


def roots_conflict(roots_a: Sequence[str], roots_b: Sequence[str]) -> bool:
    """Return True if any write root in `roots_a` overlaps any write root in `roots_b`."""
    return any(_paths_overlap(a, b) for a in roots_a for b in roots_b)


def plan_waves(slices: Sequence[SwarmSlice]) -> list[list[SwarmSlice]]:
    """Group slices into dependency-respecting, conflict-free parallel waves."""
    by_id = {s.id: s for s in slices}
    for s in slices:
        missing = [d for d in s.depends_on if d not in by_id]
        if missing:
            raise ValueError(f"slice {s.id!r} depends on unknown slice(s): {missing}")

    remaining = list(slices)
    done: set[str] = set()
    waves: list[list[SwarmSlice]] = []
    while remaining:
        ready = [s for s in remaining if all(d in done for d in s.depends_on)]
        if not ready:
            raise ValueError(f"cyclic dependency among slices: {[s.id for s in remaining]}")
        wave: list[SwarmSlice] = []
        for cand in ready:
            if not any(roots_conflict(cand.write_roots, picked.write_roots) for picked in wave):
                wave.append(cand)
        waves.append(wave)
        picked_ids = {s.id for s in wave}
        done.update(picked_ids)
        remaining = [s for s in remaining if s.id not in picked_ids]
    return waves


def run_swarm_waves(
    slices: Sequence[SwarmSlice],
    worker_fn: Callable[[SwarmSlice], tuple[bool, str, Any]],
    *,
    gate_fn: Callable[[int, list[SliceOutcome]], tuple[bool, str]] | None = None,
    max_workers: int = 4,
) -> SwarmReport:
    """Execute planned waves in parallel (disjoint roots only) and run `gate_fn` after each wave."""
    waves = plan_waves(slices)
    wave_ids = [[s.id for s in w] for w in waves]
    outcomes: list[SliceOutcome] = []
    gate_failures: list[tuple[int, str]] = []

    for w_idx, wave in enumerate(waves, 1):
        wave_out: list[SliceOutcome] = []
        if len(wave) == 1 or max_workers <= 1:
            for s in wave:
                ok, detail, data = worker_fn(s)
                wave_out.append(SliceOutcome(s.id, w_idx, ok, detail, data))
        else:
            with ThreadPoolExecutor(max_workers=min(max_workers, len(wave))) as pool:
                futs = [(s, pool.submit(worker_fn, s)) for s in wave]
                for s, fut in futs:
                    ok, detail, data = fut.result()
                    wave_out.append(SliceOutcome(s.id, w_idx, ok, detail, data))
        outcomes.extend(wave_out)
        if not all(o.ok for o in wave_out):
            return SwarmReport(False, wave_ids, outcomes, gate_failures)
        if gate_fn is not None:
            g_ok, g_msg = gate_fn(w_idx, wave_out)
            if not g_ok:
                gate_failures.append((w_idx, g_msg))
                return SwarmReport(False, wave_ids, outcomes, gate_failures)
    return SwarmReport(True, wave_ids, outcomes, gate_failures)
