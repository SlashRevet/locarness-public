"""D-208 (R-752): `spikes/plan_brief.py` with `--name-files`, `--thinking` and `--max-tokens`; without them it behaves as before."""
import hashlib
import shutil
import sys

import pytest

from bench.kit import Project
from bench.slices import load_slices
from locarness.llm import Completion
from locarness.slice_files import SYSTEM as FILES_SYSTEM
from spikes import plan_brief

PLAN_DIGESTS = {  # sha256 of the committed plan files of the measured sets (R-786: measured inputs, never to change)
    "E15-plan.toml": "da792332be44d0b1625f3ee248763908f9d5798143e03aa3420f542dc794b43a",
    "E16-plan.toml": "25594a96946d811b164d1f5044c602a75948b09619e00f348447e548f2e89890",
    "E13-plan.toml": "6c32ac7e07b5a6a336bfa37f104b1f709f3ba77ba7dbdeacc4c185a6c2ab36e4",
}
FILES_REPLY = ("FILES E15a:\n<<<\nsheet/tokens.py\n>>>\nFILES E15b:\n<<<\nsheet/ast.py\nsheet/parser.py\nsheet/refs.py\nsheet/extra.py\n>>>")
BRIEF_A = "REQUEST:\n<<<\nMake the tokenizer keep the `$` signs.\n>>>\nBACKGROUND:\n<<<\nOnly `sheet/tokens.py` changes.\n>>>"
BRIEF_B = "REQUEST:\n<<<\nTeach the parser the absolute shapes; edit `sheet/parser.py` and `sheet/ast.py`.\n>>>\nBACKGROUND:\n<<<\n`parse_ref` in `sheet/refs.py` keeps its return values.\n>>>"


class Clients:
    """Stands in for OpenAICompatModel: every client built is kept with its thinking flag, every call in one list in call order."""

    def __init__(self, *replies):
        self.replies, self.built, self.calls = list(replies), [], []

    def __call__(self, model, base_url, *, thinking=None, **kw):
        self.built.append(thinking)
        index = len(self.built) - 1
        outer = self

        class Client:
            def complete(self, messages, schema=None, *, max_tokens=4096, temperature=0.2, **kw):
                assert outer.replies, "PLANBRIEF-default PLANBRIEF-refuse PLANBRIEF-name-default: the script made more calls than the test scripted"
                outer.calls.append({"client": index, "thinking": thinking, "messages": messages, "max_tokens": max_tokens, "temperature": temperature})
                return Completion(outer.replies.pop(0), None, "", 10, 5, 0.1, "stop")

        return Client()


def tmp_project(tmp_path):
    root = tmp_path / "spreadsheet"
    if not root.exists():
        shutil.copytree(Project().root, root)  # the plan file is written into this copy, never into the repository
    project = Project()
    project.root = root
    return project


def run_script(tmp_path, monkeypatch, clients, *flags, name="E15-plan-test"):
    """The script on a temporary copy of the project; the plan goes to `<name>.toml` there (the copy holds the committed E15-plan.toml,
    which the script refuses to overwrite). `name=None` leaves --name out."""
    project = tmp_project(tmp_path)
    root = project.root
    monkeypatch.setattr(plan_brief, "Project", lambda: project)
    monkeypatch.setattr(plan_brief, "OpenAICompatModel", clients)
    monkeypatch.setattr(plan_brief, "run_preflight", lambda base_url, model: (None, ""))
    monkeypatch.setattr(plan_brief, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(sys, "argv", ["plan_brief", "--item", "E15", "--model", "m-1", "--label", "pl-plan-test", *flags, *(["--name", name] if name else [])])
    plan_brief.main()
    return root / "splits" / f"{name or 'E15-plan'}.toml"


def test_without_the_new_flags_the_script_calls_the_briefs_only_with_thinking_off_and_the_built_cap(tmp_path, monkeypatch):
    clients = Clients(BRIEF_A, BRIEF_B)
    plan = run_script(tmp_path, monkeypatch, clients)
    assert clients.built == [False] and [c["max_tokens"] for c in clients.calls] == [1024, 1024], (
        "PLANBRIEF-default: today's command makes the two brief calls on a thinking-off client at 1,024 tokens, no files call")
    assert "were named by" not in plan.read_text(), "PLANBRIEF-default: the plan file says nothing of named files"


def test_with_name_files_the_files_call_comes_first_on_a_thinking_client_and_the_briefs_are_written_on_the_final_roots(tmp_path, monkeypatch):
    clients = Clients(FILES_REPLY, BRIEF_A, BRIEF_B)
    plan = run_script(tmp_path, monkeypatch, clients, "--name-files")
    first = clients.calls[0]
    assert first["messages"][0]["content"] == FILES_SYSTEM and first["max_tokens"] == 8192, "PLANBRIEF-files-first: the files call is the first call"
    assert clients.built == [True, False] and first["thinking"] is True, "PLANBRIEF-files-thinking: the files client has thinking on whatever --thinking says"
    brief_b = clients.calls[2]["messages"][1]["content"]
    assert "Files it may change: `sheet/ast.py`, `sheet/extra.py`, `sheet/parser.py`, `sheet/sheet.py`\n" in brief_b, (
        "PLANBRIEF-final-roots: E15b's brief is written on the final roots (a slice with a change signal keeps code's and adds the new file; refs.py is refused)")
    text = plan.read_text()
    assert 'write_roots = ["sheet/ast.py", "sheet/extra.py", "sheet/parser.py", "sheet/sheet.py"]' in text and "named by m-1 (D-208" in text and "Roots changed: E15b: sheet/ast.py, sheet/parser.py, sheet/sheet.py -> sheet/ast.py, sheet/extra.py, sheet/parser.py, sheet/sheet.py" in text, (
        "PLANBRIEF-note BRIEF-plan-note: the plan file's roots are the final ones and its header says who named the files and which roots changed")
    project = Project()
    project.root = plan.parent.parent
    parent, slices = load_slices(project, "E15-plan-test")
    assert parent.id == "E15", "PLANBRIEF-name-loads: a split under a name that is not <item>-plan loads, and its parent comes from its `parent =` line"
    assert [s.write_roots for s in slices] == [("sheet/tokens.py",), ("sheet/ast.py", "sheet/extra.py", "sheet/parser.py", "sheet/sheet.py")], "the plan file loads as a split"


def test_thinking_and_max_tokens_are_the_brief_calls_and_the_files_call_keeps_its_own_cap(tmp_path, monkeypatch):
    clients = Clients(FILES_REPLY, BRIEF_A, BRIEF_B)
    run_script(tmp_path, monkeypatch, clients, "--name-files", "--thinking", "--max-tokens", "777")
    assert clients.built == [True, True] and [c["thinking"] for c in clients.calls] == [True, True, True], "PLANBRIEF-thinking: --thinking is the brief client's"
    assert [c["max_tokens"] for c in clients.calls] == [8192, 777, 777], "PLANBRIEF-max-tokens: --max-tokens is the brief calls' cap, the files call has its own"


def test_the_dry_run_prints_the_files_calls_messages_only_with_name_files(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["plan_brief", "--item", "E12", "--model", "x", "--label", "pl-plan-dry", "--dry-run"])
    plan_brief.main()
    assert "files call" not in capsys.readouterr().out, "PLANBRIEF-dry-files: without --name-files the dry run is as before"
    monkeypatch.setattr(sys, "argv", ["plan_brief", "--item", "E12", "--model", "x", "--label", "pl-plan-dry", "--dry-run", "--name-files"])
    plan_brief.main()
    out = capsys.readouterr().out
    assert out.index("===== files call: system =====") < out.index("===== E12a: system =====") and "# Name the files for: E12a" in out, (
        "PLANBRIEF-dry-files: with --name-files the dry run prints the files call's messages first, then the brief messages")


def test_a_split_file_that_exists_is_never_overwritten_and_the_refusal_comes_before_any_call(tmp_path, monkeypatch):
    project = tmp_project(tmp_path)
    existing = project.root / "splits" / "E15-plan.toml"
    before = existing.read_bytes()
    clients = Clients()  # no replies scripted: any call, or any client built, is a failure
    try:
        run_script(tmp_path, monkeypatch, clients, name=None)
        refused = False
    except SystemExit as e:
        refused = e.code not in (0, None)
    assert refused and clients.built == [] and clients.calls == [], "PLANBRIEF-refuse PLANBRIEF-name-default: an existing split file is refused before the model client is even built"
    assert existing.read_bytes() == before, "PLANBRIEF-refuse: the existing file is untouched"
    existing.unlink()
    plan = run_script(tmp_path, monkeypatch, Clients(BRIEF_A, BRIEF_B), name=None)
    assert plan.name == "E15-plan.toml" and plan.exists(), "PLANBRIEF-name-default: without --name, and with no such file, the plan goes to <item>-plan.toml as before"


def test_name_chooses_the_split_file_and_a_split_under_any_name_loads_with_the_parent_its_file_names(tmp_path, monkeypatch):
    try:
        plan = run_script(tmp_path, monkeypatch, Clients(BRIEF_A, BRIEF_B), name="split-of-e15-by-hand")
    except SystemExit:
        plan = None
    assert plan is not None and plan.exists() and plan.name == "split-of-e15-by-hand.toml", "PLANBRIEF-name: --name chooses the split file"
    project = tmp_project(tmp_path)
    try:
        parent, slices = load_slices(project, "split-of-e15-by-hand")
        loaded = parent.id == "E15" and [s.id for s in slices] == ["E15a", "E15b"]
    except Exception:
        loaded = False
    assert loaded, "PLANBRIEF-name-loads: bench.slices.load_slices takes the parent from the file's `parent = ` line, not from its name"


def test_a_dry_run_writes_nothing_and_does_not_mind_an_existing_split_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["plan_brief", "--item", "E15", "--model", "x", "--label", "pl-plan-dry", "--dry-run"])
    before = (Project().root / "splits" / "E15-plan.toml").read_bytes()
    try:
        plan_brief.main()
        refused = False
    except SystemExit:
        refused = True
    assert not refused and "===== E15a: system =====" in capsys.readouterr().out, "PLANBRIEF-dry-existing: a dry run prints its messages though E15-plan.toml exists"
    assert (Project().root / "splits" / "E15-plan.toml").read_bytes() == before, "PLANBRIEF-dry-existing: and writes nothing"


def test_the_plan_files_of_the_measured_sets_are_byte_identical_to_the_committed_inputs():
    digests = {name: hashlib.sha256((Project().root / "splits" / name).read_bytes()).hexdigest() for name in PLAN_DIGESTS}
    assert digests == PLAN_DIGESTS, "PLANBRIEF-pin-e15 PLANBRIEF-pin-e16 PLANBRIEF-pin-e13: the plan files of the measured sets never change; got " + str(digests)
