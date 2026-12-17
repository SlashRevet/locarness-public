"""ROLE-1 (D-055): a role changes only the system prompt's opening; R0 is today's prompt byte for byte."""
import tomllib
from pathlib import Path

from bench.runner import role_opening
from locarness.run_prompt import OPENING, SYSTEM, system_text
from locarness.run_types import ACTIONS

ROLES = tomllib.loads((Path(__file__).resolve().parents[1] / "bench" / "roles.toml").read_text())


def test_r0_is_todays_prompt():
    assert ROLES["R0"]["opening"] == OPENING and system_text(ACTIONS, "", role_opening("R0")) == SYSTEM


def test_a_role_changes_only_the_opening():
    rest = SYSTEM[len(OPENING):]
    for key in ("R1", "R2", "R3"):
        text = system_text(ACTIONS, "", role_opening(key))
        assert text == ROLES[key]["opening"] + rest and text != SYSTEM
