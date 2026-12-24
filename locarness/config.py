"""Project config: `.locarness/config.toml` in the workspace, one source for the CLI and the MCP server.

`lc init` writes the defaults. The model is never loaded implicitly (P2 Q3): `lc model up` runs the
`lms load` command of a load profile (D-034); runs refuse to start when no model is loaded. The backend that loads it
is a unit of `backend.py` (D-122): LM Studio by default, llama.cpp's own server when `[model] backend` names it.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .attempts import escalation
from .backend import BACKENDS, LMS, PROFILES, Backend, LlamaServerBackend, LlamaServerSettings, LMStudioBackend, step_settings
from .llm import OpenAICompatModel, Sampling
from .reply_forms import reply_form
from .run import RunConfig
from .step_turns import step_turns
from .run_folder import run_folder
from .sandbox import DEFAULT_CPUS, DEFAULT_MEMORY, SANDBOX_IMAGE, parse_mounts
from .scripts import MOMENTS as SCRIPT_MOMENTS

INTERNAL_DIR = ".locarness"
DEFAULT_MAX_OUTPUT = 4096  # D-118: the cap per step when neither the project nor the profile names one

DEFAULT_TOML = """# Locarness project config (see docs/P2.md)

[model]
base_url = "http://127.0.0.1:1234/v1"   # any OpenAI-compatible endpoint
key = "qwen3.8-27b@q2_k_xl"             # LM Studio model key for `lc model up`: exactly one installed model key (D-213)
id = "locarness"                        # identifier the model is loaded under
profile = "fast-16k"                    # fast-16k | wide-32k (D-034) | gpt-oss-20b (D-215: its context, slots, step cap, reasoning level and sampling; the keys below override it)
backend = "lmstudio"                    # D-122: lmstudio | llama-server (then [llama_server] below, and base_url = "http://127.0.0.1:<its port>/v1")
thinking = false                        # D-113 (R-345): thinking on for every run of this project; the budget is the app's setting
effort = ""                             # with thinking: the template's reasoning_effort (low | medium | high | xhigh); "" = its default
# max_output = 4096                     # D-118: the owner's output cap per step without thinking (the request's max_tokens; default 4096)
# think_max_output = 16384              # D-118: with thinking (default 16384, D-113); keep the app's Reasoning Budget below it: a thought counts inside the cap

# reply_form = "json"                   # D-201: json (constrained, D-013) | template (the labelled form, no response_format: FreeToken)
# repair_turns = 0                      # D-201: a reply that does not read goes back this often inside the step
# step_turns = "single"                 # D-215: single (one call a step) | continue (a reply cut at the cap with only reasoning is continued once, with its reasoning as content)

# [model.sampling]                      # D-200: the step call's whole sampling, sent explicitly (dark: unset = the temperature 0.3 alone)
# temperature = 0.3
# top_k = 20
# top_p = 0.95
# min_p = 0.05
# repeat_penalty = 1.0
# presence_penalty = 0.0

# [llama_server]                        # D-122: llama.cpp's own server, started by `lc model up`; no API key (127.0.0.1 only)
# binary = "~/.lmstudio/extensions/backends/llama.cpp-linux-x86_64-nvidia-cuda12-avx2-2.38.0/llama-server"
# lib_path = "~/.lmstudio/extensions/backends/vendor/linux-llama-cuda12-vendor-v1"
# model_file = "~/.lmstudio/models/unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q2_K_XL.gguf"
# port = 8091
# flags = ["--ctx-size", "16384", "--n-gpu-layers", "999", "--parallel", "1", "--flash-attn", "on", "--jinja"]

[run]
write_roots = ["."]                     # where the model may write
protected = ["tests", ".git", ".locarness"]   # never writable
spec_file = ""                          # optional: project conventions shown on every step
budget = 30                             # default step budget for new items
accept_must_fail = true                 # ACCEPT-0: refuse a run whose acceptance already passes
restarts = 1                            # D-117 (R-359): a lost attempt runs once more on the start state (git only); 0 = off
escalation = "think_second"             # D-117 (R-370): blocked or budget, then once more with thinking; same: a blocked run again, same profile
# checkout = "workspace"                # D-221: "workspace" = runs in the project's own working tree (clean tree needed, D-035); "worktree" = an item's run happens in a git worktree
#                                       #   of its own under ~/.cache/locarness/checkouts/ on a branch locarness/<item>, Unix line endings; `lc take ITEM` brings an accepted result in

[decisions]                             # ONBOARD-1 (D-107): the hand-written decision file the initial run reads
file = "docs/DECISIONS.md"              # read when present, never required (R-061)
# head = '^\\*\\*(?P<id>D-\\d{3})\\*\\* · (?P<date>\\d{4}-\\d{2}-\\d{2})(?P<rest>.*)$'   # a foreign shape names its (?P<id>…) group (R-267); unset: the known shape reading the most (D-128)
# codified = "confirmed"                # D-128 (R-594): decision shims (_decision_graph/decisions/) enter confirmed, or "candidates"

[sandbox]                               # D-108: the container every command runs in (MCP-6); a Rust project raises the caps
# image = "locarness/sandbox-rust:1"    # the default image has python, node and a C toolchain; the rust image adds cargo
# memory = "6g"                         # default "2g"; cargo builds need more
# cpus = 4                              # default 2
# test_timeout = 600                    # default 120 s per command; a cargo build takes longer
# D-221: what a build needs from outside the project, for every sandbox call of the project (the run's tests, a goal record's check, a snippet). Off by default.
# mounts = [{ host = "~/.cache/locarness/vendor", path = "/vendor", mode = "ro" },        # read-only anywhere; the host folder must exist
#           { host = "~/.cache/locarness/cargo-home", path = "/cargo-home", mode = "ro" },
#           { host = "~/.cache/locarness/target", path = "/target", mode = "rw" }]        # at most one writable, and only under ~/.cache/locarness/
# env = { CARGO_HOME = "/cargo-home", CARGO_TARGET_DIR = "/target" }                     # values reach the container by name, never on a command line or in a log

[gate]
commands = []                           # GATE-1: run in order before the acceptance, e.g. ["python3 -m compileall -q ."]

[scripts]                               # HOOK-1: shell commands for loop moments, run in the sandbox
# exit 0: silent; exit 1: its output is shown to the model once per run; exit 2+: ignored (fail-open)
# before_steps = ["sh scripts/context.sh"]   # once before step 1: the output is the first notice
# before_edit = ["sh scripts/check_one.sh"]  # on every edit, the path appended: the output reaches the next prompt
# after_accept = ["sh scripts/review.sh"]    # after done's acceptance passed, the written paths appended: exit 1 vetoes done
"""


@dataclass
class Config:
    workspace: Path
    base_url: str = "http://127.0.0.1:1234/v1"
    model_key: str = "qwen3.8-27b@q2_k_xl"  # D-213: exactly one installed model key; the official Qwen3.8 27B UD Q2_K_XL
    model_id: str = "locarness"
    profile: str = "fast-16k"
    backend: str = "lmstudio"  # D-122: backend.BACKENDS; lmstudio = D-034's path
    llama_server: LlamaServerSettings | None = None  # D-122: [llama_server], required when backend is llama-server
    sampling: Sampling | None = None  # D-200: [model.sampling]; None = the profile's (D-215), else the temperature alone (dark until its criterion)
    reply_form: str = "json"  # D-201: [model] reply_form; reply_forms.FORMS
    repair_turns: int = 0  # D-201: [model] repair_turns
    step_turns: str = "single"  # D-215: [model] step_turns; step_turns.STEP_TURNS
    thinking: bool = False  # D-113, R-345: a user project's runs with thinking on
    effort: str = ""
    max_output: int | None = None  # D-118 (R-361): the owner's cap per step for the arm; the request's max_tokens; None = the profile's (D-215), else 4096
    think_max_output: int = 16384  # D-118: the cap with thinking (D-113's); a thought counts inside it
    write_roots: list[str] = field(default_factory=lambda: ["."])
    protected: list[str] = field(default_factory=lambda: ["tests", ".git", ".locarness"])
    sandbox_image: str = SANDBOX_IMAGE  # D-108: [sandbox] in config.toml
    sandbox_memory: str = DEFAULT_MEMORY
    sandbox_cpus: int = DEFAULT_CPUS
    test_timeout: int = 120
    sandbox_mounts: tuple = ()  # D-221: [sandbox] mounts, host folders into every sandbox call: read-only anywhere, at most one writable under ~/.cache/locarness/
    sandbox_env: dict[str, str] = field(default_factory=dict)  # D-221: [sandbox] env
    sandbox_local_exec: bool = False  # [sandbox] local_exec = true opts out of Docker and runs commands directly on host
    checkout: str = "workspace"  # D-221: [run] checkout, "workspace" (the project's own working tree) | "worktree" (an item's run in a git worktree of its own); run_folder.FOLDERS
    spec_file: str = ""
    budget: int = 30
    accept_must_fail: bool = True
    restarts: int = 1  # D-117 (R-359 Q1): the product path's restart, D-105's on the bench
    escalation: str = "think_second"  # D-117: attempts.ESCALATIONS; default since R-370
    gates: list[str] = field(default_factory=list)
    scripts: dict[str, list[str]] = field(default_factory=dict)  # HOOK-1 (D-040): moment -> shell commands
    db_file: Path | None = None  # override of the store location ($LOCARNESS_DB)
    decisions_file: str = "docs/DECISIONS.md"  # ONBOARD-1 (D-107): the owner's decision file
    decisions_head: str = ""  # its head pattern (R-267); "" = chosen among the known shapes by how many entries each reads (D-128, R-596)
    decisions_codified: str = "confirmed"  # D-128 (R-594): codified decision shims enter the store "confirmed" or as "candidates"

    @property
    def db_path(self) -> Path:
        return self.db_file or self.workspace / INTERNAL_DIR / "project.db"

    def run_config(self) -> RunConfig:
        spec = (self.workspace / self.spec_file).read_text(encoding="utf-8") if self.spec_file else ""
        return RunConfig(
            write_roots=self.write_roots,
            protected=self.protected,
            spec=spec,
            context_tokens=PROFILES[self.profile]["context"],
            max_output_tokens=self.cap(self.thinking),
            sampling=self.step_sampling(),  # PROFILE-sampling: D-215
            reply_form=self.reply_form, repair_turns=self.repair_turns,  # CONFIG-reply: D-201
            step_turns=self.step_turns,  # CONFIG-turns: D-215
            accept_must_fail=self.accept_must_fail,
            gates=self.gates,
            scripts=self.scripts,
            sandbox_image=self.sandbox_image, sandbox_memory=self.sandbox_memory, sandbox_cpus=self.sandbox_cpus,
            test_timeout=self.test_timeout,
            sandbox_mounts=self.sandbox_mounts, sandbox_env=self.sandbox_env,  # D-221
            sandbox_local_exec=self.sandbox_local_exec,
        )

    def cap(self, thinking: bool) -> int:
        """D-118: the output cap of a profile, the owner's setting from [model]; code never chooses it."""
        if thinking:
            return self.think_max_output
        return self.max_output or step_settings(self.profile).max_output or DEFAULT_MAX_OUTPUT  # PROFILE-cap: the project's, the profile's, today's

    def step_sampling(self) -> Sampling | None:
        """D-215: the project's `[model.sampling]` whole, else the profile's, else None (the temperature alone)."""
        return self.sampling or step_settings(self.profile).sampling

    def reasoning(self) -> str | None:
        """D-215: the reasoning level the profile fixes for the step call; None for a profile that sets none."""
        return step_settings(self.profile).reasoning

    def model(self) -> OpenAICompatModel:
        level = self.reasoning()  # PROFILE-reasoning: D-215, the profile's level replaces Qwen's thinking switch (nothing else is sent for it)
        return OpenAICompatModel(self.model_id, self.base_url, thinking=None if level else self.thinking, reasoning=level,
                                 effort=self.effort or None if self.thinking and not level else None,
                                 label=f"{self.model_key}/{self.profile}" + ("/think" if self.thinking else ""))  # CONFIG-thinking: [model] thinking reaches the client

    def model_backend(self) -> Backend:
        """D-122: the unit that loads, unloads and asks for the model; the run itself only calls `base_url`."""
        if self.backend == "llama-server":
            return LlamaServerBackend(self.llama_server, self.model_id, self.workspace / INTERNAL_DIR)
        return LMStudioBackend(self.base_url, self.model_key, self.model_id, self.profile)


def init_workspace(workspace: Path) -> Path:
    """Create `.locarness/` with a default config (kept if it exists) and ignore it in git."""
    d = Path(workspace) / INTERNAL_DIR
    d.mkdir(parents=True, exist_ok=True)
    cfg = d / "config.toml"
    if not cfg.exists():
        cfg.write_text(DEFAULT_TOML, encoding="utf-8")
    (d / ".gitignore").write_text("*\n", encoding="utf-8")  # the store and config never enter the project's history
    return cfg


def load_config(workspace: Path) -> Config:
    ws = Path(workspace).resolve()
    path = ws / INTERNAL_DIR / "config.toml"
    data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    m, r = data.get("model", {}), data.get("run", {})
    cfg = Config(ws)
    cfg.base_url = m.get("base_url", cfg.base_url)
    cfg.model_key = m.get("key", cfg.model_key)
    cfg.model_id = m.get("id", cfg.model_id)
    cfg.profile = m.get("profile", cfg.profile)
    cfg.thinking = bool(m.get("thinking", cfg.thinking))
    cfg.effort = str(m.get("effort", cfg.effort))
    cfg.max_output = int(m["max_output"]) if "max_output" in m else cfg.max_output  # D-118
    cfg.think_max_output = int(m.get("think_max_output", cfg.think_max_output))
    _backend(cfg, m, data.get("llama_server"))
    cfg.sampling = _sampling(m.get("sampling"))
    cfg.reply_form = reply_form(str(m.get("reply_form", cfg.reply_form))).name  # D-201: an unknown form fails at load
    cfg.repair_turns = int(m.get("repair_turns", cfg.repair_turns))
    cfg.step_turns = step_turns(str(m.get("step_turns", cfg.step_turns))).name  # D-215: an unknown unit fails at load
    if cfg.profile not in PROFILES:
        raise ValueError(f"unknown profile {cfg.profile!r}: {', '.join(PROFILES)}")
    cfg.write_roots = r.get("write_roots", cfg.write_roots)
    cfg.protected = r.get("protected", cfg.protected)
    cfg.spec_file = r.get("spec_file", cfg.spec_file)
    cfg.budget = r.get("budget", cfg.budget)
    cfg.accept_must_fail = r.get("accept_must_fail", cfg.accept_must_fail)
    cfg.restarts = int(r.get("restarts", cfg.restarts))
    cfg.escalation = escalation(str(r.get("escalation", cfg.escalation))).name  # an unknown name fails at load
    _reasoning_profile(cfg)
    cfg.gates = data.get("gate", {}).get("commands", cfg.gates)
    sb = data.get("sandbox", {})  # D-108
    cfg.sandbox_image = sb.get("image", cfg.sandbox_image)
    cfg.sandbox_memory = sb.get("memory", cfg.sandbox_memory)
    cfg.sandbox_cpus = int(sb.get("cpus", cfg.sandbox_cpus))
    cfg.test_timeout = int(sb.get("test_timeout", cfg.test_timeout))
    cfg.sandbox_mounts, cfg.sandbox_env = parse_mounts(sb.get("mounts", []), sb.get("env", {}))  # D-221: checked at load; a host folder's existence at each call
    cfg.sandbox_local_exec = bool(sb.get("local_exec", cfg.sandbox_local_exec))
    cfg.checkout = run_folder(str(r.get("checkout", cfg.checkout))).name  # D-221: an unknown name fails at load
    dec = data.get("decisions", {})
    cfg.decisions_file = dec.get("file", cfg.decisions_file)
    cfg.decisions_head = dec.get("head", cfg.decisions_head)
    cfg.decisions_codified = dec.get("codified", cfg.decisions_codified)
    cfg.scripts = _scripts(data.get("scripts", {}))
    return cfg


def _reasoning_profile(cfg: Config) -> None:
    """D-215: a profile that fixes a reasoning level is that model's own setting; Qwen's thinking switch and the thinking restart would
    send the other model a request it does not read (CONFIG-reasoning), so the config that asks for either fails at load."""
    if cfg.reasoning() is None:
        return
    if cfg.thinking:
        raise ValueError(f"[model] thinking = true with the profile {cfg.profile!r}, which sets a reasoning level ({cfg.reasoning()!r}): one or the other")
    if cfg.restarts > 0 and escalation(cfg.escalation).later is not None:  # CONFIG-reasoning
        raise ValueError(f"the profile {cfg.profile!r} sets a reasoning level; escalation {cfg.escalation!r} would restart with Qwen's thinking: "
                         'set [run] escalation = "same" or restarts = 0')


def _backend(cfg: Config, model: dict, table: dict | None) -> None:
    """D-122: the backend and, for llama-server, its settings; `base_url` follows the server's port, and a `base_url`
    naming another one fails here rather than in the first request (CONFIG-backend)."""
    cfg.backend = str(model.get("backend", cfg.backend))
    if cfg.backend not in BACKENDS:
        raise ValueError(f"unknown [model] backend {cfg.backend!r}: {', '.join(BACKENDS)}")
    if cfg.backend != "llama-server":
        return
    if not table:
        raise ValueError("[model] backend = \"llama-server\" needs a [llama_server] table (binary, lib_path, model_file)")
    paths = {k: str(Path(table[k]).expanduser()) for k in ("binary", "lib_path", "model_file") if k in table}
    missing = sorted({"binary", "lib_path", "model_file"} - set(paths))
    if missing:
        raise ValueError(f"[llama_server] lacks {', '.join(missing)}")
    cfg.llama_server = LlamaServerSettings(**paths, port=int(table.get("port", 8091)), flags=[str(f) for f in table.get("flags", [])],
                                           health_timeout=float(table.get("health_timeout", 300)))
    ctx = _flag_value(cfg.llama_server.flags, ("--ctx-size", "-c"))
    need = PROFILES[cfg.profile]["context"] if cfg.profile in PROFILES else 0
    if ctx is not None and int(ctx) < need:  # CONFIG-ctx: the run budgets its prompt by the profile's context
        raise ValueError(f"[llama_server] --ctx-size {ctx} is below the profile {cfg.profile!r}'s {need}: the prompts would not fit")
    url = LlamaServerBackend(cfg.llama_server, cfg.model_id, cfg.workspace / INTERNAL_DIR).base_url
    if "base_url" in model and model["base_url"] != url:
        raise ValueError(f"[model] base_url {model['base_url']!r} is not the llama-server's {url!r} (port {cfg.llama_server.port})")
    cfg.base_url = url  # CONFIG-backend: the run calls the server it started


def _sampling(table: dict | None) -> Sampling | None:
    """D-200: `[model.sampling]` as one value; a field it does not know fails at load (CONFIG-sampling), a missing one
    takes R-629's default."""
    if table is None:
        return None
    unknown = sorted(set(table) - set(Sampling().fields()))
    if unknown:
        raise ValueError(f"unknown [model.sampling] key(s) {unknown}: {', '.join(Sampling().fields())}")
    return Sampling(**table)  # CONFIG-sampling: the project's table reaches the run


def _flag_value(flags: list[str], names: tuple[str, ...]) -> str | None:
    """A flag's value from a llama-server flag list (`--x v` or `--x=v`); None when it is not set."""
    for i, f in enumerate(flags):
        name, eq, val = f.partition("=")
        if name in names:
            return val if eq else (flags[i + 1] if i + 1 < len(flags) else None)
    return None


def _scripts(table: dict) -> dict[str, list[str]]:
    """HOOK-1 (D-040): the [scripts] table, checked at load time; a typo must not silently switch a script off."""
    unknown = sorted(set(table) - set(SCRIPT_MOMENTS))
    if unknown:
        raise ValueError(f"unknown [scripts] key(s) {unknown}: {', '.join(SCRIPT_MOMENTS)}")
    for key, cmds in table.items():
        if not isinstance(cmds, list) or not all(isinstance(c, str) for c in cmds):
            raise ValueError(f"[scripts] {key} must be a list of shell commands, got {cmds!r}")
    return {key: list(cmds) for key, cmds in table.items() if cmds}

