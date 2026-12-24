"""D-122 (R-518, R-610): the model's backend, one interface and a unit per backend (the structure rule: a variant is a unit).

`LMStudioBackend` is today's path, moved here unchanged from `config.py`: `lms load` with a load profile (D-034), LM Studio's
model list for "is it loaded". `LlamaServerBackend` starts LM Studio's bundled `llama-server` itself (R-519) with every load
setting a scripted flag, on 127.0.0.1 and a port of its own, and returns the flags it started with so the caller records them
as an EV record (the load becomes part of the record, which the app's load never was). It refuses to start while another
model holds the card (one load on the 16 GB card) and never takes an API key: the server listens on 127.0.0.1 only, and a key
in the config would be a secret in a tracked-looking file. Dark: `[model] backend = "lmstudio"` is the default; the run is
unchanged either way, it calls `base_url`.

The planned measures it builds: MOD-6 (any OpenAI-compatible endpoint, only load and unload backend-specific) for
llama.cpp's own server, and MOD-3 (loading explicit). MOD-6's amendment (R-601…R-603: a backend without constrained
decoding, its reader and repair turn) is not built here; it will be a unit behind this interface.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol

from . import lmstudio
from .llm import Sampling
from .lmstudio import LMS  # the CLI's path; every run of `lms` goes through `lmstudio.run_lms` (D-213)

# D-034: one model, two load profiles. Always loaded through the CLI with --gpu max.
# D-215 (R-811): a profile is also the model's one place for what its step call needs: `step` holds the output cap, the reasoning
# level and the sampling fields of a model; the load reads `lms`, the preflight (D-213) `context` and `parallel`, the step call `step`.
# A profile without `step` leaves every one of them to the project config and the defaults (today's two).
PROFILES = {
    "fast-16k": {"context": 16384, "parallel": 1, "lms": ["-c", "16384", "--parallel", "1", "--gpu", "max"]},
    "wide-32k": {"context": 32768, "parallel": 1, "lms": ["-c", "32768", "--parallel", "1", "--gpu", "max", "--no-speculative-draft-mtp"]},
    # gpt-oss-20b reasons on every step (1,600 to 8,100 tokens, EXPERIMENTS 2026-11-14): room for it, one slot, the model card's sampling
    "gpt-oss-20b": {"context": 32768, "parallel": 1, "lms": ["-c", "32768", "--parallel", "1", "--gpu", "max"],
                    "step": {"max_output": 8192, "reasoning": "low", "sampling": {"temperature": 1.0, "top_p": 1.0}}},
}


@dataclass(frozen=True)
class StepSettings:
    """What a profile fixes for the step call (D-215): None for each part the profile leaves to the project config."""
    max_output: int | None = None
    reasoning: str | None = None
    sampling: Sampling | None = None


def step_settings(profile: str) -> StepSettings:
    """The step call's settings of a load profile (`PROFILES[profile]["step"]`); all None when it names none."""
    step = PROFILES[profile].get("step") or {}
    sampling = step.get("sampling")
    return StepSettings(step.get("max_output"), step.get("reasoning"), Sampling.only(**sampling) if sampling else None)


HOST = "127.0.0.1"
FORBIDDEN_FLAGS = ("--api-key", "--api-key-file", "--host", "--port", "--model", "-m", "--alias")  # LLAMA-flags: set by code or never
PROPS_KEPT = ("build_info", "model_path", "total_slots", "n_ctx")  # what of `/props` the record keeps (the template only by size)


@dataclass
class LoadResult:
    ok: bool
    command: list[str]  # what was run, printable: no flag carries a secret (FORBIDDEN_FLAGS)
    detail: str = ""  # the refusal or the failure, for the caller to print
    record: dict | None = None  # the load's facts for an EV record; None = nothing to record (LM Studio's path)


class Backend(Protocol):
    name: str

    def command(self, profile: str | None = None) -> list[str]: ...
    def up(self, profile: str | None = None) -> LoadResult: ...
    def down(self) -> None: ...
    def loaded(self) -> bool: ...


# -- LM Studio (the default, D-034) ------------------------------------------------------------------
@dataclass
class LMStudioBackend:
    base_url: str
    model_key: str
    model_id: str
    profile: str
    name: str = "lmstudio"

    def command(self, profile: str | None = None) -> list[str]:
        p = PROFILES[profile or self.profile]
        return [str(LMS), "load", self.model_key, *p["lms"], "--identifier", self.model_id, "-y"]

    def up(self, profile: str | None = None) -> LoadResult:
        """Refuse a key that is not exactly one installed model (D-213, before anything is unloaded), then unload everything and load
        the configured model with a profile (explicit GPU use only)."""
        cmd = self.command(profile)
        if refusal := lmstudio.key_problem(self.model_key):
            return LoadResult(False, cmd, refusal)
        lmstudio.run_lms(["unload", "--all"])
        r = lmstudio.run_lms(cmd[1:])
        return LoadResult(r.returncode == 0, cmd, "" if r.returncode == 0 else f"{r.stdout[-800:]}{r.stderr[-800:]}")

    def down(self) -> None:
        lmstudio.run_lms(["unload", "--all"])

    def loaded(self) -> bool:
        """Is a model loaded under `model_id`? Asks LM Studio's model list; False if the server is down."""
        root = self.base_url.rsplit("/v1", 1)[0]
        try:
            with urllib.request.urlopen(f"{root}/api/v1/models", timeout=5) as r:
                models = json.load(r).get("models", [])
        except OSError:
            return False
        return any(inst.get("id") == self.model_id for m in models for inst in m.get("loaded_instances") or [])


# -- llama.cpp's own server (D-122) --------------------------------------------------------------------
@dataclass
class LlamaServerSettings:
    """`[llama_server]` in the project config: the binary (LM Studio's bundled one, R-519), the library path it needs, the
    model file, the port, and every other load setting as a flag list."""
    binary: str
    lib_path: str
    model_file: str
    port: int = 8091
    flags: list[str] = field(default_factory=list)
    health_timeout: float = 300.0  # seconds to wait for /health (a 27B load takes a while)


def check_flags(flags: list[str]) -> None:
    """The flag list never sets what code sets (host, port, model, alias) and never carries a key (D-122 point 5)."""
    bad = [f for f in flags if f.split("=", 1)[0] in FORBIDDEN_FLAGS]
    if bad:
        raise ValueError(f"[llama_server] flags may not set {', '.join(sorted(set(f.split('=', 1)[0] for f in bad)))}: "
                         "code sets host, port, model and alias, and the server takes no API key (D-122)")


def card_holders() -> list[str]:
    """What holds the GPU now: LM Studio's loaded models and any running `llama-server` (LM Studio's own included)."""
    out = []
    try:
        ps = subprocess.run([str(LMS), "ps", "--json"], capture_output=True, text=True, timeout=20)
        out += [f"LM Studio: {m.get('identifier') or m.get('modelKey')}" for m in json.loads(ps.stdout or "[]")]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass  # no LM Studio: nothing it holds
    pids = subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True, text=True).stdout.split()
    return out + [f"llama-server pid {p}" for p in pids]


@dataclass
class LlamaServerBackend:
    settings: LlamaServerSettings
    model_id: str
    state_dir: Path  # `.locarness/`: the pid file and the server's log
    holders: Callable[[], list[str]] = card_holders
    name: str = "llama-server"

    @property
    def base_url(self) -> str:
        return f"http://{HOST}:{self.settings.port}/v1"

    def command(self, profile: str | None = None) -> list[str]:
        s = self.settings
        check_flags(s.flags)
        return [s.binary, "--model", s.model_file, "--host", HOST, "--port", str(s.port), "--alias", self.model_id, *s.flags]

    def up(self, profile: str | None = None) -> LoadResult:
        cmd = self.command(profile)
        if held := self.holders():
            return LoadResult(False, cmd, f"refused: the card is held ({'; '.join(held)}); unload it first (one load, D-122)")  # LLAMA-card
        proc = self._spawn(cmd)
        if not self._healthy(proc):
            self.down()
            return LoadResult(False, cmd, f"no /health within {self.settings.health_timeout:.0f} s; see {self._log}")
        return LoadResult(True, cmd, record=self._facts(cmd, proc.pid))

    def down(self) -> None:
        pid = self._pid()
        if pid is not None:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            (self.state_dir / "llama-server.pid").unlink(missing_ok=True)

    def loaded(self) -> bool:
        models = self._get("/v1/models")
        return bool(models) and any(m.get("id") == self.model_id for m in models.get("data", []))

    # -- the parts of `up` --
    @property
    def _log(self) -> Path:
        return self.state_dir / "llama-server.log"

    def _spawn(self, cmd: list[str]) -> subprocess.Popen:
        env = {**os.environ, "LD_LIBRARY_PATH": ":".join(p for p in (self.settings.lib_path, os.environ.get("LD_LIBRARY_PATH", "")) if p)}
        self.state_dir.mkdir(parents=True, exist_ok=True)
        with open(self._log, "ab") as log:
            proc = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)  # detached
        (self.state_dir / "llama-server.pid").write_text(str(proc.pid), encoding="utf-8")
        return proc

    def _healthy(self, proc: subprocess.Popen) -> bool:
        deadline = time.monotonic() + self.settings.health_timeout
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return False  # the server exited
            if (self._get("/health") or {}).get("status") == "ok":
                return True
            time.sleep(1.0)
        return False

    def _facts(self, cmd: list[str], pid: int) -> dict:
        """The load's record: the command (no secret in it by construction), the binary, the server's own view of itself."""
        props = self._get("/props") or {}
        kept = {k: props[k] for k in PROPS_KEPT if k in props}
        kept["chat_template_chars"] = len(props.get("chat_template") or "")
        return {"backend": self.name, "pid": pid, "command": cmd, "binary": self.settings.binary,
                "lib_path": self.settings.lib_path, "props": kept, "models": (self._get("/v1/models") or {}).get("data", [])}  # LLAMA-record

    def _pid(self) -> int | None:
        path = self.state_dir / "llama-server.pid"
        return int(path.read_text(encoding="utf-8")) if path.is_file() and path.read_text(encoding="utf-8").strip().isdigit() else None

    def _get(self, path: str) -> dict | None:
        try:
            with urllib.request.urlopen(f"http://{HOST}:{self.settings.port}{path}", timeout=5) as r:
                return json.load(r)
        except (OSError, ValueError):
            return None


LOAD_TAG = "model_load"  # the meta domain a load's EV record lives in


def record_load(store, result: LoadResult) -> str:
    """D-122 point 2: a load's facts as an EV record (author `code`: code started it, nobody said it); returns its id."""
    if not any(row["tag"] == LOAD_TAG for row in store.domains()):
        store.add_domain(LOAD_TAG, "model loads the harness started itself (D-122)", kind="meta",
                         description="each llama-server load with the flags it started with and the server's own view")
    facts = result.record or {}
    title = f"model up: {facts.get('backend', '?')} pid {facts.get('pid', '?')}"
    return store.add_record("EV", title, json.dumps(facts, indent=1), domains=[LOAD_TAG], author="code")


BACKENDS = ("lmstudio", "llama-server")

__all__ = ["BACKENDS", "Backend", "HOST", "LMS", "LMStudioBackend", "LlamaServerBackend", "LlamaServerSettings", "LoadResult",
           "LOAD_TAG", "PROFILES", "StepSettings", "card_holders", "check_flags", "record_load", "step_settings"]
