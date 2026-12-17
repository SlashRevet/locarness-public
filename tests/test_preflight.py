"""D-213 (R-798, R-800): PRE-1's first form: the load key names one installed model; the load is read back from LM Studio's list and the
engine's log; a run script stops on a load nobody chose. LM Studio is faked at its one seam (`lmstudio.run_lms`); no test needs it."""
import json
import os
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest

from bench import run as bench_run
from bench import split as bench_split
from bench.runner import NOT_CHECKED, run_preflight
from locarness import cli, lmstudio, preflight
from locarness.backend import LMS, LMStudioBackend
from locarness.config import DEFAULT_TOML, Config, init_workspace, load_config
from locarness.lmstudio import Instance, read_installed, read_ps, resolve_key
from locarness.preflight import Expected, LoadLog, expected_for, read_load_log, verdict
from spikes import plan_brief

FIX = Path(__file__).parent / "fixtures"
PS = (FIX / "lms_ps_right_load.json").read_text()
LOG = (FIX / "lms_load_log_right.txt").read_text()
INSTALLED = (FIX / "lms_ls_installed.json").read_text()
KEY, ID = "qwen3.8-27b@q2_k_xl", "locarness"
EXPECTED = expected_for(KEY, ID, "fast-16k")
FIVE = ["huihui-qwen3.8-27b-abliterated", "qwen3.8-27b@iq3_xxs", "qwen3.8-27b@q2_k_xl", "qwen3.8-27b@q3_k_xl", "qwen3.8-27b-uncensored-hauhaucs-aggressive-mtp"]


class FakeLms:
    """The seam: answers `ls`, `ps`, `unload` and `load` from what the test says and keeps every call."""

    def __init__(self, ps=PS, installed=INSTALLED, load_rc=0, load_out=""):
        self.ps, self.installed, self.load_rc, self.load_out, self.calls = ps, installed, load_rc, load_out, []

    def __call__(self, args, timeout=None):
        self.calls.append(list(args))
        out = {"ls": self.installed, "ps": self.ps}.get(args[0], "")
        rc, err = (self.load_rc, self.load_out) if args[0] == "load" else (0, "")
        return subprocess.CompletedProcess(args, rc, out, err)


def ps_json(**over):
    inst = {**json.loads(PS)[0], **over}
    return json.dumps([inst])


def log_dir(tmp_path, text=LOG, name="2026-11-14.1.log"):
    d = tmp_path / "server-logs" / "2026-11"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(text)
    return tmp_path / "server-logs"


@pytest.fixture
def lms(monkeypatch):
    fake = FakeLms()
    monkeypatch.setattr(lmstudio, "run_lms", fake)
    return fake


def logtext(slots, ctx, path="models/unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q2_K_XL.gguf"):
    return (f"[t] I srv    load_model: loading model '{path}'\n[t] I srv    load_model: initializing, n_slots = {slots}, n_ctx_slot = {ctx}, kv_unified = 'true'\n")


# -- the key names one model ------------------------------------------------------------------------------------------------
def test_a_key_matching_several_installed_models_is_refused_before_any_load_with_the_candidates_named(lms):
    r = LMStudioBackend("http://127.0.0.1:1234/v1", "qwen3.8-27b", ID, "fast-16k").up()
    assert not r.ok and lms.calls == [["ls", "--json"]], "PRE-key-ambiguous: only the installed list is asked: nothing is unloaded, nothing is loaded"
    assert all(k in r.detail for k in FIVE) and "matches 5 models" in r.detail and "nothing was loaded" in r.detail, (
        f"PRE-key-candidates: the refusal names the five candidates of R-796 and says nothing was loaded: {r.detail}")


def test_an_unknown_key_is_refused_before_any_load_and_the_installed_models_are_named(lms):
    r = LMStudioBackend("http://127.0.0.1:1234/v1", "no-such-model", ID, "fast-16k").up()
    assert not r.ok and lms.calls == [["ls", "--json"]] and "matches no installed model" in r.detail and "qwen3.8-27b@q2_k_xl" in r.detail, (
        f"PRE-key-unknown: a key that matches nothing is refused with the installed keys named: {r.detail}")
    assert read_installed(INSTALLED) and resolve_key("qwen3.8-27b@q2_k_xl", read_installed(INSTALLED)) is None, "PRE-key-exact: an exact installed key is accepted"
    assert resolve_key("k", ["k", "k"]) and "2 times" in resolve_key("k", ["k", "k"]), "PRE-key-twice: a key installed twice is refused too"


def test_an_exact_key_loads_with_the_command_it_always_had_and_an_unlistable_installed_set_refuses(lms, monkeypatch):
    b = LMStudioBackend("http://127.0.0.1:1234/v1", KEY, ID, "fast-16k")
    r = b.up()
    assert r.ok and lms.calls == [["ls", "--json"], ["unload", "--all"], r.command[1:]], "PRE-key-command: an exact key: the list, the unload, the load"
    assert r.command == [str(LMS), "load", KEY, "-c", "16384", "--parallel", "1", "--gpu", "max", "--identifier", ID, "-y"], "PRE-key-command: the load command is what it was, apart from the key"
    monkeypatch.setattr(lmstudio, "run_lms", FakeLms(installed="not json"))
    refused = b.up()
    assert not refused.ok and "cannot check the model key" in refused.detail, "PRE-key-unlistable: when the installed models cannot be read, nothing is loaded"


def test_the_default_key_is_the_official_build_in_both_places():
    assert Config(Path(".")).model_key == "qwen3.8-27b@q2_k_xl", "PRE-default-key: the dataclass default is the exact key"
    assert 'key = "qwen3.8-27b@q2_k_xl"' in DEFAULT_TOML, "PRE-default-key-template: so is the template text of `lc init`"


# -- the readers and the verdict ----------------------------------------------------------------------------------------------
def test_the_recorded_right_load_passes_in_both_sources_and_the_readers_read_what_they_say(tmp_path, lms):
    (inst,) = read_ps(PS)
    assert inst == Instance(KEY, ID, 16384, 1, "unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q2_K_XL.gguf"), "PRE-read-ps: modelKey, identifier, contextLength, parallel and path"
    assert read_load_log(LOG) == LoadLog("models/unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q2_K_XL.gguf", 1, 16384), "PRE-read-log: the model path, n_slots and n_ctx_slot"
    assert preflight.check_load(EXPECTED, log_dir(tmp_path)) == [], "PRE-pass: the right load passes"
    assert preflight.check_config(Config(Path("."), model_key=KEY), log_dir(tmp_path)) == [], "the check for a configuration passes the same load"


def test_the_load_of_r_796_fails_naming_what_was_expected_and_what_was_found(tmp_path, lms):
    lms.ps = ps_json(contextLength=8192, parallel=4, identifier=KEY)
    found = preflight.check_load(EXPECTED, log_dir(tmp_path, logtext(4, 8192)))
    assert found == [
        "identifier: expected 'locarness', found 'qwen3.8-27b@q2_k_xl'",
        "contextLength (lms ps): expected 16384, found 8192",
        "parallel (lms ps): expected 1, found 4",
        "n_slots (load log): expected 1, found 4",
        "n_ctx_slot (load log): expected 16384, found 8192"], f"PRE-8192 PRE-8192-parallel PRE-8192-identifier PRE-8192-log: the on-demand load of R-796 fails on identifier, context and slots in both sources; got {found}"
    assert preflight.message(found).startswith("PRE-1: the model is [the owner's words, not published]:\n  - identifier: expected")


def test_two_instances_loaded_fail_and_the_instances_are_named(tmp_path, lms):
    lms.ps = json.dumps([*json.loads(PS), {**json.loads(PS)[0], "modelKey": "gpt-oss-20b", "identifier": "other"}])
    found = preflight.check_load(EXPECTED, log_dir(tmp_path))
    assert any(f.startswith("instances loaded: expected exactly 1") and "found 2" in f and "gpt-oss-20b as other" in f for f in found), f"PRE-two: {found}"


def test_a_list_and_a_log_that_disagree_on_the_context_fail_and_say_so(tmp_path, lms):
    found = preflight.check_load(EXPECTED, log_dir(tmp_path, logtext(1, 8192)))
    assert "n_ctx_slot (load log): expected 16384, found 8192" in found and any("the two sources disagree on the context: lms ps says 16384, the load log says 8192" in f for f in found), (
        f"PRE-disagree: the list says the profile's context and the log another: {found}")


def test_a_log_naming_another_model_file_fails(tmp_path, lms):
    found = preflight.check_load(EXPECTED, log_dir(tmp_path, logtext(1, 16384, "models/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF/x.gguf")))
    assert any(f.startswith("model file (load log): expected a path ending 'unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q2_K_XL.gguf'") for f in found), f"PRE-other-file: {found}"


def test_a_missing_or_unusable_log_and_an_unreadable_list_are_failures_not_passes(tmp_path, lms):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert any("the engine's load log cannot be used: no log file under" in f for f in preflight.check_load(EXPECTED, empty)), "PRE-no-log: no log file is a failure"
    assert any("holds no `load_model: loading model` line" in f for f in preflight.check_load(EXPECTED, log_dir(tmp_path / "x", "nothing here\n"))), "PRE-empty-log: a log with no load is a failure"
    lms.ps = "garbage"
    assert preflight.check_load(EXPECTED, log_dir(tmp_path / "y"))[0].startswith("the output of `lms ps --json` is not JSON"), "PRE-bad-ps: an unreadable list is a failure"
    lms.ps = "[]"
    assert preflight.check_load(EXPECTED, log_dir(tmp_path / "z"))[0].startswith("instances loaded: expected exactly 1"), "no model loaded at all fails"
    assert verdict(read_ps(PS), None, "no log", EXPECTED) == ["the engine's load log cannot be used: no log file under".replace("no log file under", "no log")], "the verdict says why the log is no use"


def test_the_last_load_of_the_newest_log_is_the_one_that_counts(tmp_path, lms):
    two_loads = logtext(4, 8192) + logtext(1, 16384)
    assert read_load_log(two_loads).n_ctx == 16384, "PRE-last-load: of two loads in one log the last counts"
    d = log_dir(tmp_path, logtext(4, 8192), "2026-11-13.1.log")
    old = d / "2026-11" / "2026-11-13.1.log"
    new = d / "2026-11" / "2026-11-14.1.log"
    new.write_text(LOG)
    os.utime(old, (1_000_000, 1_000_000))
    os.utime(new, (2_000_000, 2_000_000))
    assert preflight.newest_log(d) == new and preflight.check_load(EXPECTED, d) == [], "PRE-newest-log: the newest log file is read, not the oldest"


# -- the callers --------------------------------------------------------------------------------------------------------------
def test_lc_model_up_with_a_failing_load_command_exits_non_zero_and_prints_the_commands_message(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(lmstudio, "run_lms", FakeLms(load_rc=1, load_out="Error: model failed to load: out of memory"))
    code = cli._cmd_model(Namespace(action="up", profile=None))
    out = capsys.readouterr().out
    assert code == 1 and "load failed:" in out and "model failed to load: out of memory" in out, f"PRE-up-fails: a failing `lms load` ends `lc model up` with its own message: {out}"


def test_lc_model_up_reads_back_a_load_that_succeeded_and_status_prints_the_verdict(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(preflight, "LOG_ROOT", log_dir(tmp_path))
    monkeypatch.setattr(lmstudio, "run_lms", FakeLms())
    assert cli._cmd_model(Namespace(action="up", profile=None)) == 0 and capsys.readouterr().out.strip().endswith("loaded"), "PRE-up-checks: a right load ends `lc model up` with `loaded`"
    monkeypatch.setattr(lmstudio, "run_lms", FakeLms(ps=ps_json(contextLength=8192, parallel=4)))
    assert cli._cmd_model(Namespace(action="up", profile=None)) == 1, "PRE-up-checks: a load that succeeded but is not the profile's ends `lc model up` non-zero"
    assert "PRE-1: the model is [the owner's words, not published]" in capsys.readouterr().out
    assert cli._cmd_model(Namespace(action="status", profile=None)) == 0 and "PRE-1: the model is [the owner's words, not published]" in capsys.readouterr().out, (
        "PRE-status: `lc model status` prints the check's verdict")
    monkeypatch.setattr(lmstudio, "run_lms", FakeLms())
    assert cli._cmd_model(Namespace(action="status", profile=None)) == 0 and "PRE-1: the load is the configured one" in capsys.readouterr().out, "PRE-status: and says so when it is right"


class Called(Exception):
    """Raised by anything a script must not reach before its check has passed."""


@pytest.mark.parametrize("script, patches, argv", [
    (bench_run, ("build_model", "Project"), ["--model", ID, "--label", "pl-pre"]),
    (bench_split, ("build_model",), ["--model", ID, "--label", "pl-pre", "--no-profiles", "--item", "E15"]),
    (plan_brief, ("OpenAICompatModel", "Store"), ["--item", "E15", "--model", ID, "--label", "pl-pre", "--name", "E15-plan-pre"]),
])
def test_a_script_on_a_failed_check_exits_before_any_model_call(tmp_path, monkeypatch, capsys, script, patches, argv):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(lmstudio, "run_lms", FakeLms(ps=ps_json(contextLength=8192, parallel=4)))
    monkeypatch.setattr(preflight, "LOG_ROOT", log_dir(tmp_path, logtext(4, 8192)))
    for name in patches:
        monkeypatch.setattr(script, name, lambda *a, **k: (_ for _ in ()).throw(Called(name)))
    monkeypatch.setattr(sys, "argv", ["script", *argv])
    try:
        script.main()
        code = 0
    except SystemExit as e:
        code = e.code
    except Called as reached:
        pytest.fail(f"PRE-script-stops: {script.__name__} went on to {reached} after a failed check")
    assert code not in (0, None) and "PRE-1: the model is [the owner's words, not published]" in capsys.readouterr().err, (
        f"PRE-script-stops: {script.__name__} exits non-zero with the check's message before it builds a client or a store")


def test_a_run_against_another_server_is_not_blocked_and_says_in_one_line_that_the_load_is_not_checked(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    fake = FakeLms(ps=ps_json(contextLength=8192, parallel=4))
    monkeypatch.setattr(lmstudio, "run_lms", fake)
    monkeypatch.setattr("bench.runner.server_problem", lambda base_url, model: None)
    assert run_preflight("http://127.0.0.1:1919/v1", "Qwen3.6-35B-A3B-NVFP4") == (None, NOT_CHECKED) and fake.calls == [], (
        "PRE-other-server: FreeToken's server keeps today's check, the load is not read, and the note says so")
    monkeypatch.setattr(bench_run, "Project", lambda: (_ for _ in ()).throw(Called("Project")))
    monkeypatch.setattr(sys, "argv", ["bench.run", "--model", "Qwen3.6-35B-A3B-NVFP4", "--label", "pl-pre", "--base-url", "http://127.0.0.1:1919/v1"])
    with pytest.raises(Called):
        bench_run.main()
    out = capsys.readouterr().out
    assert out.count("load not checked by PRE-1") == 1, f"PRE-other-server: one line, and the script went on to its work: {out}"
    monkeypatch.setattr("bench.runner.server_problem", lambda base_url, model: "no model server")
    assert run_preflight("http://127.0.0.1:1919/v1", "x")[0] == "no model server", "PRE-other-server: today's server_problem still stops a run whose server is down"


def test_only_a_run_on_the_configured_lm_studio_load_is_checked(tmp_path):
    init_workspace(tmp_path)
    cfg = load_config(tmp_path)
    url = cfg.base_url
    assert preflight.lmstudio_run(cfg, url, KEY) and preflight.lmstudio_run(cfg, url + "/", ID), "PRE-applies: the configured server with the key or the identifier is checked"
    assert not preflight.lmstudio_run(cfg, url, "other-model") and not preflight.lmstudio_run(cfg, "http://127.0.0.1:1919/v1", KEY), (
        "PRE-applies: another model or another server is not")
    cfg.backend = "llama-server"
    assert not preflight.lmstudio_run(cfg, url, KEY), "PRE-applies-backend: nor is a run whose backend is llama.cpp's own (it reads its own, D-122)"
