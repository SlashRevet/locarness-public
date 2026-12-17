"""The no-hook prompt is pinned byte for byte (LOOP-STAGES, D-055 b): today's behaviour is the reference
configuration with no routines on. A change that moves this prompt must regenerate the fixture on purpose:
    LOCARNESS_UPDATE_SNAPSHOTS=1 uv run pytest tests/test_prompt_snapshot.py
"""
import json
import os
from pathlib import Path

from bench.kit import TEST_CMD, Project
from locarness.fake import ScriptedModel
from locarness.run import RunConfig, run_item
from locarness.store import Store

FIXTURE = Path(__file__).parent / "fixtures" / "prompt_e01_step1.json"
CFG = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False)


def first_prompt(tmp_path) -> list[dict]:
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", Project().by_id["E01"].request, primary="expr", accept=TEST_CMD, budget=10)
    store.set_status(item, "approved")
    ws = tmp_path / "ws"
    Project().make_workspace(Project().by_id["E01"], ws)
    out = run_item(store, ScriptedModel([{"note": "", "call": {"action": "to_plan", "args": {"reason": "snapshot"}}}]), item, ws, CFG)
    return json.loads(store.run_steps(out.run_id)[0]["prompt"])


def test_no_hook_step1_prompt_is_byte_identical_to_the_fixture(tmp_path):
    messages = first_prompt(tmp_path)
    if os.environ.get("LOCARNESS_UPDATE_SNAPSHOTS"):
        FIXTURE.write_text(json.dumps(messages, indent=1) + "\n")
    assert messages == json.loads(FIXTURE.read_text()), (
        "the no-hook prompt changed; if intended, regenerate with LOCARNESS_UPDATE_SNAPSHOTS=1"
    )
