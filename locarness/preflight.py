"""D-213 (R-798, R-800): PRE-1's first form, the preflight before a GPU run: the configured model alone, loaded as its profile says.

One check, two sources. LM Studio's own list (`lms ps --json`) says which models are loaded, under which identifier, with which context
and how many slots; the engine's load log (`~/.lmstudio/server-logs/<month>/<day>.<n>.log`) says what the engine really loaded:
`load_model: loading model '<path>'` and `load_model: initializing, n_slots = <n>, n_ctx_slot = <n>`. Both GameCodebase's GUI and its list
have lied, so the check passes only when exactly one instance is loaded, it is the configured key under the configured identifier, and
context and slots are the profile's in BOTH sources. Anything else, the two disagreeing and an unreadable log included, is a failure
whose lines say what was expected and what was found. The readers and the verdict are functions of text; the I/O is at the edge
(`check_load`), through `lmstudio.run_lms`. The log reader is for LM Studio's llama.cpp engine; another backend reads its own (D-122).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import lmstudio
from .engine import Engine, engine_of_binary, read_lmstudio_engine, unknown
from .backend import PROFILES
from .lmstudio import Instance

LOG_ROOT = Path.home() / ".lmstudio" / "server-logs"
_LOADING = re.compile(r"load_model: loading model '([^']*)'")
_SLOTS = re.compile(r"load_model: initializing, n_slots = (\d+), n_ctx_slot = (\d+)")


@dataclass(frozen=True)
class Expected:
    model_key: str
    identifier: str
    context: int
    parallel: int = 1


@dataclass(frozen=True)
class LoadLog:
    """The last load in a log: the model file the engine loaded and the slots and context it initialised with (None: no such line)."""
    path: str
    n_slots: int | None
    n_ctx: int | None


def expected_for(model_key: str, identifier: str, profile: str) -> Expected:
    """What a load of `profile` must look like: its context and its slots (D-034's profiles)."""
    return Expected(model_key, identifier, PROFILES[profile]["context"], PROFILES[profile].get("parallel", 1))


def read_load_log(text: str) -> LoadLog | None:
    """The LAST load in the log text: the model path of the last `loading model` line and the first `initializing` line after it; None
    when the log has no load at all."""
    loads = list(_LOADING.finditer(text))
    if not loads:
        return None
    last = loads[-1]
    slots = _SLOTS.search(text, last.end())
    return LoadLog(last.group(1), int(slots.group(1)) if slots else None, int(slots.group(2)) if slots else None)


def newest_log(root: Path) -> Path | None:
    """The newest `*.log` under the server-log folder, by modification time (then by name); None when there is none."""
    logs = [p for p in root.rglob("*.log") if p.is_file()] if root.is_dir() else []
    return max(logs, key=lambda p: (p.stat().st_mtime, p.name), default=None)


def _differs(what: str, expected, found) -> str | None:
    return None if expected == found else f"{what}: expected {expected!r}, found {found!r}"


def verdict(instances: list[Instance], log: LoadLog | None, log_problem: str, expected: Expected) -> list[str]:
    """The failures of a load against `expected`, empty when it is right. `log` is the last load of the engine's log, `log_problem` why
    there is none (the log could not be found or read, or holds no load)."""
    out = []
    one = len(instances) == 1
    if not one:
        out.append(f"instances loaded: expected exactly 1 ({expected.model_key} as {expected.identifier}), found {len(instances)}"
                   + (f": {', '.join(f'{i.model_key} as {i.identifier}' for i in instances)}" if instances else ""))
    else:
        i = instances[0]
        out += [m for m in (_differs("model key", expected.model_key, i.model_key), _differs("identifier", expected.identifier, i.identifier),
                            _differs("contextLength (lms ps)", expected.context, i.context), _differs("parallel (lms ps)", expected.parallel, i.parallel)) if m]
    if log is None:
        out.append(f"the engine's load log cannot be used: {log_problem}")
        return out
    out += [m for m in (_differs("n_slots (load log)", expected.parallel, log.n_slots), _differs("n_ctx_slot (load log)", expected.context, log.n_ctx)) if m]
    if one and not log.path.replace("\\", "/").lower().endswith(instances[0].path.replace("\\", "/").lower()):
        out.append(f"model file (load log): expected a path ending {instances[0].path!r} (the loaded model's), found {log.path!r}")
    if one and None not in (instances[0].context, log.n_ctx) and instances[0].context != log.n_ctx:
        out.append(f"the two sources disagree on the context: lms ps says {instances[0].context}, the load log says {log.n_ctx}")
    return out


def check_load(expected: Expected, log_root: Path | None = None) -> list[str]:
    """The edge: ask LM Studio what is loaded, read the newest log, give the verdict. Empty = the load is right."""
    ps = lmstudio.run_lms(["ps", "--json"], timeout=30)
    if ps.returncode != 0:
        return [f"`lms ps --json` failed (exit {ps.returncode}): {(ps.stderr or ps.stdout).strip()[-300:]}"]
    try:
        instances = lmstudio.read_ps(ps.stdout)
    except ValueError as e:
        return [str(e)]
    log, problem = None, ""
    path = newest_log(log_root or LOG_ROOT)
    if path is None:
        problem = f"no log file under {log_root or LOG_ROOT}"
    else:
        try:
            log = read_load_log(path.read_text(errors="replace", encoding="utf-8"))
        except OSError as e:
            problem = f"{path} cannot be read ({e})"
        if log is None and not problem:
            problem = f"{path.name} holds no `load_model: loading model` line (the newest log is not the one of the load)"
    return verdict(instances, log, problem, expected)


def read_engine(cfg, log_root: Path | None = None) -> Engine:
    """D-213's amendment (R-882): the engine of the configured load, no model call. Our own `llama-server` (D-122): the configured binary and flags. LM Studio: the running
    `llama-server` whose `--model` is the file the newest load log names, its runtime and its allow-listed settings (`engine.py`). Never raises, never refuses: what cannot be
    read is an unknown engine with its reason."""
    if cfg.backend == "llama-server" and cfg.llama_server is not None:
        return engine_of_binary(cfg.llama_server.binary, cfg.llama_server.flags)
    path = newest_log(log_root or LOG_ROOT)
    if path is None:
        return unknown(f"no log file under {log_root or LOG_ROOT}")
    try:
        log = read_load_log(path.read_text(errors="replace", encoding="utf-8"))
    except OSError as e:
        return unknown(f"the load log cannot be read ({e.__class__.__name__})")
    return read_lmstudio_engine(log.path) if log else unknown("the newest load log holds no load")


def message(failures: list[str]) -> str:
    """The failure as the script prints it."""
    return "PRE-1: the model is [the owner's words, not published]:\n" + "\n".join(f"  - {f}" for f in failures)


def lmstudio_run(cfg, base_url: str, model: str) -> bool:
    """Whether a run against `base_url` with `model` is a run on the configured LM Studio load: the configured backend is LM Studio, the
    server is the configured one and the model is the configured key or identifier."""
    return cfg.backend == "lmstudio" and base_url.rstrip("/") == cfg.base_url.rstrip("/") and model in (cfg.model_key, cfg.model_id)


def check_config(cfg, log_root: Path | None = None) -> list[str]:
    """The check for a project's configured model and profile (the caller of `lc model up` and `lc model status`)."""
    return check_load(expected_for(cfg.model_key, cfg.model_id, cfg.profile), log_root)


_PREFLIGHT_SCHEMA = {
    "type": "object",
    "properties": {"note": {"type": "string"}, "pattern": {"type": "string"}},
    "required": ["note", "pattern"],
    "additionalProperties": False,
}


def check_structured_output(model) -> tuple[bool, str]:
    """PRE-2: 2-second compatibility ping verifying the server honors JSON-schema structured output and returns coherent JSON."""
    import json
    msgs = [
        {"role": "system", "content": "Return ONLY a JSON object matching the schema."},
        {"role": "user", "content": 'Set note to "ok" and pattern to the regex string ^[A-Z]+\\d+$'},
    ]
    try:
        comp = model.complete(msgs, _PREFLIGHT_SCHEMA, max_tokens=96, temperature=0.0)
        data = json.loads((comp.text or "").strip())
    except Exception as e:
        return False, f"PRE-2: structured output check failed ({e.__class__.__name__}: {e}); use a JSON-schema-capable backend or reply_form=template"
    if not isinstance(data, dict) or not isinstance(data.get("note"), str) or not isinstance(data.get("pattern"), str):
        return False, f"PRE-2: structured output check returned non-conforming JSON: {str(comp.text)[:160]!r}"
    return True, "ok"
