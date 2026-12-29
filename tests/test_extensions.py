"""Tests for Item #11 (extension loader) and Item #27 (parameterized command templates)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import pytest

from locarness.actions import Action
from locarness.cli_headless import cmd_headless
from locarness.cmd_templates import CommandTemplate, load_templates, render_command, validate_slot
from locarness.extensions import load_extensions
from locarness.fake import ScriptedModel
from locarness.hooks import Hook, HookContext
from locarness.run import run_item
from locarness.run_types import RunConfig
from locarness.store import Store


def _ctx(ws: Path) -> HookContext:
    return HookContext(ws=ws, run_check=lambda c, l: (0, ""), step=lambda: 1, project=ws)


def test_extensions_zero_overhead_by_default(tmp_path: Path) -> None:
    assert load_extensions(_ctx(tmp_path), RunConfig()) == []


def test_external_python_plugin_loaded_from_workspace(tmp_path: Path) -> None:
    plugin = tmp_path / ".locarness" / "plugins" / "ping_ext.py"
    plugin.parent.mkdir(parents=True)
    plugin.write_text(
        "from locarness.actions import Action\n"
        "from locarness.hooks import Hook\n"
        "class PingHook(Hook):\n"
        "    name = 'ping_ext'\n"
        "    def actions(self):\n"
        "        return [Action('ping_tool', 'Return pong for tag', {'tag': 'string'})]\n"
        "    def execute(self, name, args):\n"
        "        return f'pong:{args[\"tag\"]}' if name == 'ping_tool' else None\n"
        "def make_hook(ctx, cfg):\n"
        "    return PingHook()\n",
        encoding="utf-8",
    )
    (tmp_path / ".locarness").mkdir(exist_ok=True)
    store = Store(tmp_path / ".locarness" / "project.db")
    try:
        store.add_domain("headless", "Headless", kind="code")
        iid = store.add_item("Plugin test", "Call ping_tool", primary="headless", accept="true", budget=3, author="user")
        store.set_status(iid, "approved", note="ok")
        fake = ScriptedModel([
            {"note": "ping", "call": {"action": "ping_tool", "args": {"tag": "v1"}}},
            {"note": "finish", "call": {"action": "done", "args": {"summary": "done"}}},
        ])
        rc = RunConfig(git=False, accept_must_fail=False, sandbox_local_exec=True, extensions=["ping_ext"])
        out = run_item(store, fake, iid, tmp_path, rc, project=tmp_path)
        assert out.end_reason == "accepted"
        steps = list(store.run_steps(out.run_id))
        assert steps[0]["action"] == "ping_tool" and steps[0]["result"] == "pong:v1"
    finally:
        store.close()


def test_unknown_extension_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown extension"):
        load_extensions(_ctx(tmp_path), RunConfig(extensions=["does_not_exist_xyz"]))


def test_slot_validation_blocks_injection_and_traversal(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")

    assert validate_slot(tmp_path, "path", "src/app.py") == ("src/app.py", None)
    assert validate_slot(tmp_path, "path", "../etc/passwd")[1] is not None
    assert validate_slot(tmp_path, "path", "/etc/passwd")[1] is not None
    assert validate_slot(tmp_path, "path", "src/app.py; rm -rf /")[1] is not None

    assert validate_slot(tmp_path, "ident", "test_foo_1.py::TestA")[1] is None
    assert validate_slot(tmp_path, "ident", "foo; whoami")[1] is not None
    assert validate_slot(tmp_path, "ident", "$(id)")[1] is not None

    assert validate_slot(tmp_path, "int", 5) == ("5", None)
    assert validate_slot(tmp_path, "int", True)[1] is not None
    assert validate_slot(tmp_path, "int", "5")[1] is not None

    assert validate_slot(tmp_path, "enum:short|long", "short") == ("short", None)
    assert validate_slot(tmp_path, "enum:short|long", "evil")[1] is not None

    assert validate_slot(tmp_path, "text", "hello world") == ("hello world", None)
    assert validate_slot(tmp_path, "text", "line1\nline2")[1] is not None

    tpl = CommandTemplate("grep_text", "search", "echo {q} {n}", {"q": "text", "n": "int"})
    cmd, err = render_command(tmp_path, tpl, {"q": "$(whoami); rm -rf /", "n": 3})
    assert err is None and cmd == "echo '$(whoami); rm -rf /' 3"


def test_load_templates_rejects_reserved_and_mismatched_slots(tmp_path: Path) -> None:
    bad1 = tmp_path / "bad1.toml"
    bad1.write_text('[[command]]\nname = "read_file"\ntemplate = "cat {p}"\n[command.args]\np = "path"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="reserved"):
        load_templates(tmp_path, str(bad1))

    bad2 = tmp_path / "bad2.toml"
    bad2.write_text('[[command]]\nname = "my_cmd"\ntemplate = "echo {a} {b}"\n[command.args]\na = "ident"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="slots"):
        load_templates(tmp_path, str(bad2))


def test_headless_commands_end_to_end(tmp_path: Path, capsys) -> None:
    (tmp_path / "app.py").write_text("VALUE = 42\n", encoding="utf-8")
    cmd_toml = tmp_path / ".locarness" / "commands.toml"
    cmd_toml.parent.mkdir(parents=True)
    cmd_toml.write_text(
        '[[command]]\n'
        'name = "inspect_lines"\n'
        'description = "Show first N lines of a workspace file"\n'
        'template = "head -n {count} {target}"\n'
        'timeout = 10\n'
        'max_output = 500\n'
        '[command.args]\n'
        'count = "int"\n'
        'target = "path"\n',
        encoding="utf-8",
    )
    fake = ScriptedModel([
        {"note": "try traversal first", "call": {"action": "inspect_lines", "args": {"count": 1, "target": "../secret"}}},
        {"note": "inspect app.py safely", "call": {"action": "inspect_lines", "args": {"count": 1, "target": "app.py"}}},
        {"note": "done", "call": {"action": "done", "args": {"summary": "checked"}}},
    ])
    args = argparse.Namespace(
        prompt="Inspect app.py using inspect_lines",
        workspace=str(tmp_path), base_url="http://127.0.0.1:1234/v1", api_key="k", model="m",
        context=16384, max_output=2048, accept="true", budget=5, write_roots=".",
        protected="", ref_roots="", no_ref_roots=True, local_exec=True, keep_dirty=False,
        no_find_symbol=True, no_minimap=True, no_auto_split=True, split_first=False,
        pre_walk=False, pre_walk_thinking=False, restarts=0, no_repair=True, edge_audit=False,
        micro_cot=False, hints="", extensions="", commands=str(cmd_toml),
        no_escalate=True, auto_split_depth=1, thinking=False, auto_think=False, as_json=True,
    )
    rc = cmd_headless(args, model_override=fake)
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 0 and payload["ok"] is True
    # Verify Step 1 was rejected (traversal) and Step 2 executed safely and saw VALUE = 42
    prompt_step2 = fake.seen[1][-1]["content"]
    prompt_step3 = fake.seen[2][-1]["content"]
    assert "command rejected" in prompt_step2 and "path escapes workspace" in prompt_step2
    assert "VALUE = 42" in prompt_step3
