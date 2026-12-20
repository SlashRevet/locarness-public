"""Tests for `lc headless --local-exec` (container-native headless evaluation mode)."""
from __future__ import annotations

import json
from pathlib import Path

from locarness.cli_headless import cmd_headless
from locarness.cli_parsers import lc_parser
from locarness.fake import ScriptedModel
from locarness.sandbox import run_in_sandbox


def test_run_in_sandbox_local_exec_without_docker(tmp_path: Path):
    res = run_in_sandbox("echo hello_local", tmp_path, local_exec=True)
    assert res.exit_code == 0
    assert "hello_local" in res.output


def test_lc_headless_end_to_end_with_local_exec(tmp_path: Path, capsys):
    parser = lc_parser()
    args = parser.parse_args([
        "headless",
        "--prompt", "Create hello.txt with 'hi'",
        "--workspace", str(tmp_path),
        "--base-url", "http://127.0.0.1:9999/v1",
        "--api-key", "test-key",
        "--model", "test-model",
        "--context", "32768",
        "--max-output", "8192",
        "--accept", "test -s hello.txt && grep -q hi hello.txt",
        "--local-exec",
        "--json",
    ])
    fake = ScriptedModel([
        {"note": "write hello.txt", "call": {"action": "write_file", "args": {"path": "hello.txt", "content": "hi\n"}}},
        {"note": "verify and finish", "call": {"action": "done", "args": {"summary": "created hello.txt"}}},
    ])
    code = cmd_headless(args, model_override=fake)
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["end_reason"] == "accepted"
    assert (tmp_path / "hello.txt").read_text(encoding="utf-8") == "hi\n"
