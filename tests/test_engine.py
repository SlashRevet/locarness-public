"""D-213's amendment (R-882, R-902): the engine of a load read without a model call, and kept. A fabricated `/proc` holds a process line with an API key in it; the key must be in nothing
the reader returns, records or prints. Every test is named by an entry of `tests/break_checks.toml` and its assertion message carries the entry's id."""
import json
import os
from argparse import Namespace

import pytest

from bench.runner import engine_facts
from locarness import cli, preflight
from locarness.backend import LOAD_TAG
from locarness.engine import Engine, difference, engine_of_binary, package_of, parse_args, read_lmstudio_engine
from locarness.engine_record import last_engine, record_engine
from locarness.service import Harness
from locarness.store import Store

KEY = "sk-lm-SECRET-key-4711"
HOME = "/home/someone"
FOLDER = "llama.cpp-linux-x86_64-nvidia-cuda12-avx2-2.67.0"
MODEL = f"{HOME}/.lmstudio/models/unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q2_K_XL.gguf"
LINE = [f"{HOME}/.lmstudio/extensions/backends/{FOLDER}/llama-server", "--model", MODEL, "--ctx-size", "32756", "--n-gpu-layers", "999999", "--parallel", "1",
        "--cache-type-k", "f16", "--cache-type-v", "f16", "--flash-attn", "on", "--spec-type", "draft-mtp", "--spec-draft-n-max", "3", "--api-key", KEY,
        "--port", "51234", "--jinja", "--chat-template-file", "/tmp/lmstudio-llama-chat-template-x/chat-template.jinja"]


def proc(root, pid, argv):
    """One entry of a fabricated /proc: its NUL-separated command line and an exe link (to a path that need not exist)."""
    d = root / str(pid)
    d.mkdir(parents=True)
    (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in argv) + b"\0")
    os.symlink(argv[0], d / "exe")


def table(tmp_path, *lines):
    root = tmp_path / "proc"
    root.mkdir(parents=True)
    for pid, argv in enumerate(lines, 100):
        proc(root, pid, argv)
    (root / "self").mkdir()  # a /proc entry that is no process
    return root


def test_the_allow_list_keeps_only_its_flags_and_the_api_key_is_in_nothing_the_reader_returns(tmp_path):
    e = read_lmstudio_engine(MODEL, table(tmp_path, LINE, ["/usr/bin/sleep", "1000"]))
    assert e.known and e.settings == {"--ctx-size": "32756", "--parallel": "1", "--cache-type-k": "f16", "--cache-type-v": "f16", "--flash-attn": "on", "--spec-type": "draft-mtp",
                                      "--spec-draft-n-max": "3"}, f"ENGINE-allow-list: only the allow-listed flags with their values: {e.settings}"
    for name, text in (("repr", repr(e)), ("line", e.line()), ("dict", json.dumps(e.to_dict()))):
        assert KEY not in text and HOME not in text and "51234" not in text and "chat-template" not in text, f"ENGINE-allow-list: the key (or a path, a port) is in the engine's {name}: {text}"
    assert (e.package, e.version, e.draft) == (FOLDER.rsplit("-", 1)[0], "2.67.0", "draft-mtp"), "ENGINE-allow-list: package, version and draft"
    kept, model = parse_args(LINE[1:])
    assert KEY not in json.dumps(kept) and model == MODEL, "ENGINE-allow-list: the parser keeps the model value only to be compared, and no key"
    assert parse_args(["--api-key=" + KEY, "--ctx-size=8192"])[0] == {"--ctx-size": "8192"}, "ENGINE-allow-list: the `--flag=value` form is read the same way"


def test_no_process_or_two_or_an_unreadable_table_is_an_unknown_engine_with_its_reason_never_a_failure(tmp_path):
    none = read_lmstudio_engine(MODEL, table(tmp_path, ["/usr/bin/sleep", "1000"]))
    assert not none.known and "no running llama-server" in none.reason, f"ENGINE-unknown: no process: {none}"
    other = LINE[:2] + ["/elsewhere/other.gguf"] + LINE[3:]
    assert not read_lmstudio_engine(MODEL, table(tmp_path / "b", other)).known, "ENGINE-unknown: a llama-server of another model file is not the load's"
    two = read_lmstudio_engine(MODEL, table(tmp_path / "c", LINE, LINE))
    assert not two.known and "2 running llama-servers" in two.reason, f"ENGINE-unknown: two processes are not guessed between: {two}"
    assert not read_lmstudio_engine(MODEL, tmp_path / "missing").known and not read_lmstudio_engine("", table(tmp_path / "d", LINE)).known, "ENGINE-unknown: no table, no model file: unknown"
    assert "unknown (" in none.line() and KEY not in two.line(), "ENGINE-unknown: the line says it is unknown and why"


def test_the_package_and_version_come_from_the_runtime_folder_and_the_draft_is_off_without_a_type_or_with_none():
    assert package_of(FOLDER) == ("llama.cpp-linux-x86_64-nvidia-cuda12-avx2", "2.67.0"), "ENGINE-package: the version is the folder name's last number"
    assert package_of("llama-server-build") == ("llama-server-build", ""), "ENGINE-package: a folder with no version is the package, version unknown"
    assert Engine(True, "p", "1", {}).draft == "off" and Engine(True, "p", "1", {"--spec-type": "none"}).draft == "off", "ENGINE-package: no type, or none, is off"
    assert Engine(True, "p", "1", {"--spec-type": "draft-mtp"}).line().startswith("engine: p 1, draft on (draft-mtp)"), "ENGINE-package: the line says draft on with its type"


def test_our_own_server_gives_the_configured_binarys_engine_and_flags_through_the_same_allow_list():
    e = engine_of_binary(f"~/.lmstudio/extensions/backends/llama.cpp-linux-x86_64-nvidia-cuda12-avx2-2.38.0/llama-server",
                         ["--ctx-size", "16384", "--parallel", "1", "--spec-type", "none", "--api-key", KEY])
    assert (e.version, e.draft, e.source) == ("2.38.0", "off", "configured binary") and e.settings == {"--ctx-size": "16384", "--parallel": "1", "--spec-type": "none"}, f"ENGINE-own: {e}"
    assert KEY not in repr(e), "ENGINE-own: even a key in the configured flags is not kept"


def test_the_difference_line_names_package_version_and_draft_and_says_nothing_for_a_first_record_or_an_unknown_engine():
    old = Engine(True, "pkg", "2.38.0", {"--spec-type": "draft-mtp", "--spec-draft-n-max": "3"})
    assert difference(None, old) == "" and difference(old, old) == "", "ENGINE-diff: a first record, or no change, says nothing"
    line = difference(old, Engine(True, "pkg", "2.67.0", {"--spec-type": "none"}))
    assert "version 2.38.0 -> 2.67.0" in line and "draft draft-mtp -> off" in line, f"ENGINE-diff: version and draft: {line}"
    assert "package pkg -> other" in difference(old, Engine(True, "other", "2.38.0", old.settings)), "ENGINE-diff: the package"
    assert "draft settings" in difference(old, Engine(True, "pkg", "2.38.0", {"--spec-type": "draft-mtp", "--spec-draft-n-max": "5"})), "ENGINE-diff: a changed draft value"
    assert difference(old, Engine(False, reason="x")) == "" and difference(Engine(False, reason="x"), old) == "", "ENGINE-diff: an unknown engine is not compared"


def make_store(tmp_path):
    store = Store(tmp_path / "project.db")
    store.add_domain("calc", "Calc", kind="code")
    return store, store.add_item("An item", "request", primary="calc", accept="true", budget=5)


def test_an_engine_is_kept_as_an_ev_record_with_the_difference_and_the_baseline_is_the_last_known_engine(tmp_path):
    store, item = make_store(tmp_path)
    first = Engine(True, "pkg", "2.38.0", {"--spec-type": "none"})
    rid, diff = record_engine(store, first)
    assert diff == "" and last_engine(store)[0] == rid, "ENGINE-record: the first record has nothing to compare"
    rid2, diff2 = record_engine(store, Engine(False, reason="no process"), item_id=item)
    assert diff2 == "" and last_engine(store)[0] == rid, "ENGINE-record: an unknown engine is recorded but is not the baseline"
    rid3, diff3 = record_engine(store, Engine(True, "pkg", "2.67.0", {"--spec-type": "draft-mtp"}), item_id=item, note="run 1")
    assert "version 2.38.0 -> 2.67.0" in diff3, f"ENGINE-record: against the last known record, not the unknown one: {diff3}"
    body = json.loads(store.record(rid3).body)
    assert body["differs"] == diff3 and body["last_record"] == rid and body["draft"] == "draft-mtp" and body["note"] == "run 1", f"ENGINE-record: the difference is kept in the record: {body}"
    assert any(f == rid3 and t == item and typ == "evidence_for" for f, t, typ in store.record(item).links), "ENGINE-record: linked evidence_for the item it ran"
    assert any(r["tag"] == LOAD_TAG for r in store.domains()), "ENGINE-record: in the model-load meta domain"


def test_a_run_records_the_engine_once_at_its_start_and_says_so_when_it_differs(tmp_path, monkeypatch):
    store, item = make_store(tmp_path)
    record_engine(store, Engine(True, "pkg", "2.38.0", {"--spec-type": "none"}))
    h = Harness(tmp_path / "ws")
    notices, calls = [], []
    h.engine_notice = notices.append
    monkeypatch.setattr(preflight, "read_engine", lambda cfg: calls.append(1) or Engine(True, "pkg", "2.67.0", {"--spec-type": "draft-mtp"}))
    started = h._engine_at_start(store, item, lambda run_id: calls.append(("on_start", run_id)))
    started(1)
    started(2)  # a restart (D-117): the same load
    evs = [r for r in store.records(kind="EV", domain=LOAD_TAG) if r.title.startswith("engine: ")]
    assert len(evs) == 2 and calls.count(1) == 1, f"ENGINE-run: the engine is read and recorded once per run, at its start: {len(evs)} records, {calls}"
    assert len(notices) == 1 and "version 2.38.0 -> 2.67.0" in notices[0] and ("on_start", 2) in calls, f"ENGINE-run: one line says it differs, and the run's own start goes on: {notices}"
    h2 = Harness(tmp_path / "ws2", model_factory=lambda: None)
    assert h2._engine_at_start(store, item, None) is None, "ENGINE-run: a run with a model of the caller's (a test's) reads nothing"


def test_lc_model_up_and_status_print_the_engine_line_and_up_keeps_it(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("LOCARNESS_WORKSPACE", str(tmp_path))
    monkeypatch.delenv("LOCARNESS_DB", raising=False)
    (tmp_path / ".locarness").mkdir()
    store = Store(tmp_path / ".locarness" / "project.db")
    record_engine(store, Engine(True, "pkg", "2.38.0", {}))
    monkeypatch.setattr(preflight, "read_engine", lambda cfg: Engine(True, "pkg", "2.67.0", {"--spec-type": "draft-mtp", "--parallel": "1"}))
    cfg = cli.config_mod.load_config(tmp_path)
    cli._print_engine(cfg, record=False)
    out = capsys.readouterr().out
    assert "engine: pkg 2.67.0, draft on (draft-mtp), parallel 1" in out and "differs" not in out, f"ENGINE-cli: status prints the line and records nothing: {out!r}"
    cli._print_engine(cfg, record=True)
    out = capsys.readouterr().out
    assert "differs from the last recorded one: version 2.38.0 -> 2.67.0" in out and last_engine(Store(tmp_path / ".locarness" / "project.db"))[1].version == "2.67.0", f"ENGINE-cli: up says it differs and records: {out!r}"


def test_a_benchs_summary_names_the_engine_and_the_next_set_says_when_it_differs(tmp_path, monkeypatch):
    cfg = Namespace(backend="lmstudio", base_url="http://x/v1", model_key="m", model_id="i")
    monkeypatch.setattr(preflight, "read_engine", lambda c: Engine(True, "pkg", "2.67.0", {"--spec-type": "none"}))
    out = tmp_path / "set"
    out.mkdir()
    facts, notice = engine_facts("http://x/v1", "m", out, cfg)
    assert facts["version"] == "2.67.0" and notice == "", f"ENGINE-bench: the first set has nothing to compare: {facts} {notice!r}"
    (out / "summary.json").write_text(json.dumps({"config": {"engine": Engine(True, "pkg", "2.38.0", {"--spec-type": "none"}).to_dict()}, "items": {}}))
    facts, notice = engine_facts("http://x/v1", "m", out, cfg)
    assert "version 2.38.0 -> 2.67.0" in notice and facts["differs"] == notice, f"ENGINE-bench: the set after says so, and keeps it: {notice!r}"
    assert engine_facts("http://other/v1", "m", out, cfg) == (None, ""), "ENGINE-bench: a run that is not on the configured load records no engine"
