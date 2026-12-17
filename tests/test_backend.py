"""D-122 (R-610): the backend units. LM Studio's path unchanged; llama-server started by code with a fake server here (no GPU),
refused while the card is held, its flags never carrying a key, its load recorded as an EV record."""
import json
import socket
import subprocess
import sys
import textwrap

import pytest

from locarness.backend import LlamaServerBackend, LlamaServerSettings, LMStudioBackend, check_flags, record_load
from locarness.config import init_workspace, load_config
from locarness.store import Store

FAKE_SERVER = textwrap.dedent('''\
    import json, sys
    from http.server import BaseHTTPRequestHandler, HTTPServer
    args = sys.argv[1:]
    port, alias = int(args[args.index("--port") + 1]), args[args.index("--alias") + 1]
    ANSWERS = {"/health": {"status": "ok"}, "/v1/models": {"data": [{"id": alias}]},
               "/props": {"build_info": "b-fake", "model_path": args[args.index("--model") + 1], "chat_template": "x" * 42,
                          "total_slots": 1, "secret_like": "never kept"}}
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps(ANSWERS.get(self.path, {})).encode()
            self.send_response(200 if self.path in ANSWERS else 404); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    HTTPServer(("127.0.0.1", port), H).serve_forever()
''')


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _fake_binary(tmp_path):
    script = tmp_path / "fake_llama_server.py"
    script.write_text(FAKE_SERVER)
    binary = tmp_path / "llama-server"
    binary.write_text(f"#!/bin/sh\nexec {sys.executable} {script} \"$@\"\n")
    binary.chmod(0o755)
    return binary


class _TrackedBackend(LlamaServerBackend):
    """Keeps every process it spawns, so the test's teardown can stop it whatever the code under test did."""

    def __init__(self, *args, spawned: list, **kwargs):
        super().__init__(*args, **kwargs)
        self._spawned = spawned

    def _spawn(self, cmd):
        proc = super()._spawn(cmd)
        self._spawned.append(proc)
        return proc


@pytest.fixture
def make_backend(tmp_path):
    """Builds fake-server backends and kills every server they started at teardown (R-646: a break check that disabled
    LLAMA-card left one `fake_llama_server.py` running per run)."""
    spawned: list = []

    def make(holders=lambda: [], flags=None):
        s = LlamaServerSettings(str(_fake_binary(tmp_path)), str(tmp_path / "lib"), str(tmp_path / "model.gguf"),
                                port=_free_port(), flags=flags or ["--ctx-size", "16384"], health_timeout=20)
        return _TrackedBackend(s, "locarness", tmp_path / ".locarness", holders=holders, spawned=spawned)

    yield make
    for proc in spawned:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)


def _gone(proc, seconds: float = 5.0) -> bool:
    try:
        proc.wait(timeout=seconds)
        return True
    except subprocess.TimeoutExpired:
        return False


def test_lm_studios_load_command_is_unchanged():
    cmd = LMStudioBackend("http://127.0.0.1:1234/v1", "qwen3.8-27b", "locarness", "fast-16k").command()
    assert cmd[1:] == ["load", "qwen3.8-27b", "-c", "16384", "--parallel", "1", "--gpu", "max", "--identifier", "locarness", "-y"], (
        f"LMS-command: LM Studio's load command is unchanged by D-122: {cmd}")


def test_a_held_card_refuses_the_start_and_spawns_nothing(tmp_path, make_backend):
    b = make_backend(holders=lambda: ["LM Studio: qwen3.8-27b@q2_k_xl"])
    r = b.up()
    assert not r.ok and "the card is held" in r.detail and "qwen3.8-27b@q2_k_xl" in r.detail, (
        f"LLAMA-card: a second load on the 16 GB card is refused: {r.detail!r}")
    assert not (tmp_path / ".locarness" / "llama-server.pid").exists(), "nothing was started"


def test_the_flags_never_set_a_key_or_what_code_sets(make_backend):
    for bad in (["--api-key", "k"], ["--api-key=k"], ["--port", "9"], ["--host", "0.0.0.0"]):
        with pytest.raises(ValueError, match="LLAMA-flags|may not set"):
            check_flags(bad)
    cmd = make_backend().command()
    assert cmd[cmd.index("--host") + 1] == "127.0.0.1" and "--api-key" not in cmd


def test_a_started_server_is_recorded_with_its_flags_and_stopped(tmp_path, make_backend):
    b = make_backend(flags=["--ctx-size", "16384", "--jinja"])
    r = b.up()
    try:
        assert r.ok, r.detail
        assert b.loaded(), "the alias is the model id the run calls"
        rec = r.record
        assert rec["command"][-3:] == ["--ctx-size", "16384", "--jinja"] and rec["props"]["build_info"] == "b-fake", (
            f"LLAMA-record: the load's command and the server's own view are recorded: {rec}")
        assert rec["props"]["chat_template_chars"] == 42 and "secret_like" not in json.dumps(rec), "only the kept props, the template by size"
        store = Store(tmp_path / "p.db")
        rid = record_load(store, r)
        assert rid.startswith("EV-") and '"--jinja"' in store.record(rid).body
    finally:
        b.down()
    assert not (tmp_path / ".locarness" / "llama-server.pid").exists()
    assert _gone(b._spawned[0]), "LLAMA-down: down() stops the server it started, not only its pid file"


def _config(tmp_path, model: str, table: str = "", base_url: str = "") -> object:
    init_workspace(tmp_path)
    path = tmp_path / ".locarness" / "config.toml"
    text = path.read_text().replace('backend = "lmstudio"', model)
    if base_url:  # "-" removes the line: the base_url then follows the server's port
        line = "" if base_url == "-" else f'base_url = "{base_url}"'
        text = text.replace('base_url = "http://127.0.0.1:1234/v1"', line)
    path.write_text(text + table)
    return load_config(tmp_path)


TABLE = '\n[llama_server]\nbinary = "/x/llama-server"\nlib_path = "/x/lib"\nmodel_file = "/x/m.gguf"\nport = 8099\nflags = ["--ctx-size", "16384"]\n'


def test_the_config_names_the_backend_and_the_run_calls_its_server(tmp_path):
    assert _config(tmp_path / "a", 'backend = "lmstudio"').model_backend().name == "lmstudio", "the default stays LM Studio"
    with pytest.raises(ValueError, match="is not the llama-server's"):
        _config(tmp_path / "d", 'backend = "llama-server"', TABLE)  # LM Studio's base_url left in place: refused at load, not at the first request
    cfg = _config(tmp_path / "b", 'backend = "llama-server"', TABLE, base_url="-")
    assert cfg.base_url == "http://127.0.0.1:8099/v1" and cfg.model_backend().name == "llama-server", (
        f"CONFIG-backend: the run calls the server it started: {cfg.base_url}")
    with pytest.raises(ValueError, match="needs a \\[llama_server\\] table"):
        _config(tmp_path / "c", 'backend = "llama-server"')


def test_a_server_context_below_the_profiles_is_refused(tmp_path):
    with pytest.raises(ValueError, match="CONFIG-ctx|below the profile"):
        _config(tmp_path, 'backend = "llama-server"', TABLE.replace('"16384"', '"8192"'), base_url="http://127.0.0.1:8099/v1")


def test_the_project_sampling_table_reaches_the_run(tmp_path):
    """D-200: `[model.sampling]` turns the explicit sampling on for a project; without it the run is as before."""
    from locarness.llm import Sampling

    assert _config(tmp_path / "a", 'backend = "lmstudio"').run_config().sampling is None, "dark: no table, no sampling"
    cfg = _config(tmp_path / "b", 'backend = "lmstudio"', "\n[model.sampling]\ntop_k = 40\n")
    assert cfg.run_config().sampling == Sampling(top_k=40), f"CONFIG-sampling: the table reaches the run: {cfg.run_config().sampling}"
    with pytest.raises(ValueError, match="unknown \\[model.sampling\\] key"):
        _config(tmp_path / "c", 'backend = "lmstudio"', "\n[model.sampling]\ntopk = 40\n")
