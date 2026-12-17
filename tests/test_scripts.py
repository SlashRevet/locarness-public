"""HOOK-1 (D-040): the project's moment scripts from `.locarness/config.toml` [scripts]: config, the
exit-code rule (0 silent, 1 shown once per script per run, 2+ fail-open), and a scripted run end to end."""
import pytest

from locarness.config import init_workspace, load_config
from locarness.fake import ScriptedModel
from locarness.hooks import HookContext
from locarness.run import Run, RunConfig, run_item
from locarness.scripts import Scripts
from test_hooks import CFG, docker, make, reference_writes, results, step  # the hook tests' helpers (rootdir import)


def write_config(ws, text):
    init_workspace(ws)
    (ws / ".locarness" / "config.toml").write_text(text)


# -- config ------------------------------------------------------------------------------------------
def test_scripts_table_loads_and_reaches_the_run_config(tmp_path):
    write_config(tmp_path, '[scripts]\nbefore_edit = ["sh scripts/a.sh"]\nafter_accept = ["sh scripts/b.sh", "true"]\nbefore_steps = []\n')
    cfg = load_config(tmp_path)
    assert cfg.scripts == {"before_edit": ["sh scripts/a.sh"], "after_accept": ["sh scripts/b.sh", "true"]}, "HOOK-1: [scripts] must load"
    assert cfg.run_config().scripts == cfg.scripts, "HOOK-1: the scripts must reach RunConfig"


def test_default_config_has_no_scripts(tmp_path):
    init_workspace(tmp_path)
    assert "[scripts]" in (tmp_path / ".locarness" / "config.toml").read_text()
    assert load_config(tmp_path).scripts == {} and load_config(tmp_path).run_config().scripts == {}


def test_unknown_or_malformed_scripts_keys_fail_loud(tmp_path):
    write_config(tmp_path, '[scripts]\nbefore_edits = ["sh x.sh"]\n')
    with pytest.raises(ValueError, match="before_edits"):
        load_config(tmp_path)
    write_config(tmp_path, '[scripts]\nbefore_edit = "sh x.sh"\n')
    with pytest.raises(ValueError, match="list of shell commands"):
        load_config(tmp_path)


# -- dark by default ---------------------------------------------------------------------------------
def test_no_scripts_means_no_scripts_hook(tmp_path):
    store, item, ws = make(tmp_path)
    assert not any(isinstance(h, Scripts) for h in Run(store, ScriptedModel([]), item, ws, CFG, None).hooks.hooks)
    empty = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, scripts={"before_edit": []})
    assert not any(isinstance(h, Scripts) for h in Run(store, ScriptedModel([]), item, ws, empty, None).hooks.hooks)
    on = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, scripts={"before_edit": ["true"]})
    assert [type(h) for h in Run(store, ScriptedModel([]), item, ws, on, None).hooks.hooks] == [Scripts]


# -- the exit-code rule, without Docker ---------------------------------------------------------------
class FakeChecks:
    """`run_check` stand-in: each command maps to (exit code, output) or an exception to raise."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, cmd, label):
        self.calls.append((cmd, label))
        answer = self.answers[cmd.split(" ", 1)[0]]
        if isinstance(answer, Exception):
            raise answer
        return answer


def hook(scripts, answers, tmp_path):
    checks = FakeChecks(answers)
    return Scripts(HookContext(tmp_path, checks, lambda: 0), RunConfig(scripts=scripts)), checks


def test_exit_codes_decide_what_the_model_sees(tmp_path):
    h, checks = hook({"before_edit": ["say", "quiet", "broken", "slow", "crash"]},
                     {"say": (1, "  look at {} \n"), "quiet": (0, "noise"), "broken": (3, "trace"),
                      "slow": (124, "timeout"), "crash": RuntimeError("docker gone")}, tmp_path)
    assert h.before_action("write_file", "sheet/my file.py") is None, "HOOK-1: before_edit scripts never refuse"
    assert checks.calls[0] == ("say 'sheet/my file.py'", "script"), "HOOK-1: the path is appended shell-quoted"
    assert h.tail() == "Script said: look at {}\n" and h.tail() == "", "HOOK-1: exit 1 shown once in the next tail, then cleared"
    h.before_action("replace", "sheet/a.py")
    h.before_action("read_file", None)  # not an edit: no script runs
    assert h.tail() == "", "HOOK-1: a script's exit-1 output is shown once per run (PRIN-12)"
    assert h.report() == {"ran": 10, "shown": 1, "suppressed": 1, "failed": 6, "vetoes": 0}


def test_output_is_clipped_to_its_last_1500_characters(tmp_path):
    h, _ = hook({"before_steps": ["long"]}, {"long": (1, "x" * 2000 + "END")}, tmp_path)
    notice = h.before_steps()
    assert len(notice) == 1500 and notice.endswith("END")


# -- end to end in the sandbox ------------------------------------------------------------------------
SCRIPTS = {
    "hello.sh": 'echo "HELLO-$((40 + 2))"; exit 1\n',  # computed text: only a run of the script produces it
    "fail.sh": 'echo "FAIL-$((1 + 1))"; exit 3\n',
    "quiet.sh": 'echo "QUIET-$((2 + 2))"; exit 0\n',
    "edit.sh": 'echo "EDIT-$((3 + 4)) $1"; exit 1\n',
    "review.sh": 'echo "REVIEW-$((5 + 4)) $*"; exit 1\n',
}


@docker
def test_scripts_speak_once_and_after_accept_vetoes_the_first_done(tmp_path):
    store, item, ws = make(tmp_path)
    (ws / "scripts").mkdir()
    for name, text in SCRIPTS.items():
        (ws / "scripts" / name).write_text(text)
    cfg = RunConfig(write_roots=["sheet"], protected=["tests"], accept_must_fail=False, scripts={
        "before_steps": ["sh scripts/hello.sh", "sh scripts/fail.sh", "sh scripts/quiet.sh"],
        "before_edit": ["sh scripts/edit.sh"],
        "after_accept": ["sh scripts/review.sh"],
    })
    writes = reference_writes(tmp_path)  # three files, sheet/__init__.py first
    model = ScriptedModel(writes + [step("done", summary="first"), step("done", summary="second")])
    out = run_item(store, model, item, ws, cfg)
    res = results(store, out.run_id)
    prompts = [m[1]["content"] for m in model.seen]

    assert res[-2].startswith("acceptance tests pass, but: script objected: REVIEW-9 "), "HOOK-1: an after_accept script exiting 1 must veto the first done"
    assert "sheet/tokens.py" in res[-2], "HOOK-1: after_accept gets the written paths"
    assert res[-1] == "acceptance tests pass" and out.end_reason == "accepted", "HOOK-1: the same script's objection is not repeated"
    assert "- HELLO-42" in prompts[0] and not any("HELLO-42" in p for p in prompts[1:]), "HOOK-1: the before_steps notice is shown in step 1 only"
    assert "Script said: EDIT-7 sheet/__init__.py\n" in prompts[1], "HOOK-1: before_edit output reaches the next prompt's tail"
    assert not any("EDIT-7" in p for p in prompts[2:]) and "EDIT-7" not in prompts[0], "HOOK-1: before_edit output is shown once per run"
    assert not any("FAIL-2" in p or "QUIET-4" in p for p in prompts), "HOOK-1: exit 0 and exit 3 show nothing"
    assert out.report["hooks"]["scripts"] == {"ran": 8, "shown": 3, "suppressed": 3, "failed": 1, "vetoes": 1}
    assert sum(r.title.startswith("script ") for r in store.records(kind="EV")) == 8, "HOOK-1: every script run is evidence"
