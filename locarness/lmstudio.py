"""D-213 (R-798, R-800): LM Studio's CLI, through ONE seam, and what its two lists say. `run_lms` is the only place code runs `lms`
for a load, an unload, `lms ls` or `lms ps`; a test replaces it (no test needs LM Studio). The readers are functions of text:

- `lms ls --json`: the INSTALLED models; each has `modelKey` (the key `lms load` takes) and `path`;
- `lms ps --json`: the LOADED instances; each has `modelKey`, `identifier`, `contextLength`, `parallel` and `path`.

`resolve_key` is the rule of D-213 point 1: a load key is exact, one installed `modelKey` equal to it. LM Studio itself matches a key
loosely and takes "the first one" of several (R-796: five installed models matched `qwen3.8-27b`).
"""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

LMS = Path.home() / ".lmstudio" / "bin" / "lms"


def run_lms(args: list[str], timeout: float | None = None) -> subprocess.CompletedProcess:
    """`lms <args>`, captured. A missing binary or a timeout is a result with a return code, not an exception (127, 124)."""
    try:
        return subprocess.run([str(LMS), *args], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return subprocess.CompletedProcess([str(LMS), *args], 127, "", f"{LMS} not found")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([str(LMS), *args], 124, "", f"lms {' '.join(args)} timed out after {timeout} s")


@dataclass(frozen=True)
class Instance:
    """One loaded model as `lms ps --json` lists it."""
    model_key: str
    identifier: str
    context: int | None
    parallel: int | None
    path: str


def _json_list(text: str, what: str) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError as e:
        raise ValueError(f"the output of `{what}` is not JSON ({e})") from e
    if not isinstance(data, list) or not all(isinstance(m, dict) for m in data):
        raise ValueError(f"the output of `{what}` is not a list of models")
    return data


def read_ps(text: str) -> list[Instance]:
    """The loaded instances of `lms ps --json`; a ValueError when the text is not that list."""
    return [Instance(str(m.get("modelKey", "")), str(m.get("identifier", "")), m.get("contextLength"), m.get("parallel"), str(m.get("path", "")))
            for m in _json_list(text, "lms ps --json")]


def read_installed(text: str) -> list[str]:
    """The model keys of `lms ls --json` (its `modelKey` field), in order; a ValueError when the text is not that list."""
    return [str(m["modelKey"]) for m in _json_list(text, "lms ls --json") if m.get("modelKey")]


def resolve_key(key: str, installed: list[str]) -> str | None:
    """None when `key` equals exactly one installed model key; else the refusal, naming the candidates (the installed keys that contain it,
    case-insensitively, else every installed key)."""
    exact = [k for k in installed if k == key]
    if len(exact) == 1:
        return None
    near = [k for k in installed if key.lower() in k.lower()]
    if len(exact) > 1:
        return f"the model key {key!r} is installed {len(exact)} times: LM Studio would take one of them; refusing to load"
    if near:
        return (f"the model key {key!r} is not one installed model key: it matches {len(near)} models ({', '.join(near)}), and LM Studio would take "
                "the first one; set [model] key to one of them exactly; nothing was loaded")
    return f"the model key {key!r} matches no installed model; installed: {', '.join(installed) or 'none'}; nothing was loaded"


def installed_keys() -> list[str]:
    """The installed model keys, asked of LM Studio; a ValueError with the reason when it cannot say."""
    r = run_lms(["ls", "--json"], timeout=60)
    if r.returncode != 0:
        raise ValueError(f"`lms ls --json` failed (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}")
    return read_installed(r.stdout)


def key_problem(key: str) -> str | None:
    """The refusal of `key` as a load key (`resolve_key` on the installed models), also when the installed models cannot be listed."""
    try:
        return resolve_key(key, installed_keys())
    except ValueError as e:
        return f"cannot check the model key {key!r}: {e}; nothing was loaded"
