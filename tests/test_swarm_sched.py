"""Tests for disjoint `write_roots` parallel swarm scheduler (`locarness/swarm_sched.py`)."""
from __future__ import annotations

import pytest

from locarness.swarm_sched import SwarmSlice, plan_waves, roots_conflict, run_swarm_waves


def test_roots_conflict_detects_same_and_ancestor():
    assert roots_conflict(["src/a.c"], ["src/a.c"])
    assert roots_conflict(["src"], ["src/a.c"])
    assert roots_conflict(["."], ["tests/t.py"])
    assert not roots_conflict(["src/bus.c"], ["src/ppu.c"])


def test_plan_waves_parallelizes_disjoint_and_serializes_shared():
    slices = [
        SwarmSlice("bus", "Bus", ("src/bus.c", "src/bus.h")),
        SwarmSlice("ppu", "PPU", ("src/ppu.c", "src/ppu.h")),
        SwarmSlice("bus_ext", "Bus Ext", ("src/bus.c",)),  # shares src/bus.c -> wave 2
        SwarmSlice("boot", "Boot", ("src/boot.c",), depends_on=("bus", "ppu")),
    ]
    waves = plan_waves(slices)
    ids = [[s.id for s in w] for w in waves]
    assert ids[0] == ["bus", "ppu"]
    assert set(ids[1]) == {"bus_ext", "boot"}


def test_plan_waves_rejects_cycles():
    bad = [
        SwarmSlice("a", "A", ("a.py",), depends_on=("b",)),
        SwarmSlice("b", "B", ("b.py",), depends_on=("a",)),
    ]
    with pytest.raises(ValueError, match="cyclic"):
        plan_waves(bad)


def test_run_swarm_waves_runs_gate_and_stops_on_gate_fail():
    slices = [
        SwarmSlice("a", "A", ("a.py",)),
        SwarmSlice("b", "B", ("b.py",)),
        SwarmSlice("c", "C", ("a.py",)),
    ]
    ran: list[str] = []

    def worker(s: SwarmSlice):
        ran.append(s.id)
        return True, "ok", None

    rep = run_swarm_waves(slices, worker, gate_fn=lambda w, _: (w < 1, "integration failed on wave 1"))
    assert not rep.ok
    assert set(ran) == {"a", "b"}  # wave 2 ("c") never ran after wave 1 gate failed
    assert rep.gate_failures == [(1, "integration failed on wave 1")]
