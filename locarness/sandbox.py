"""Run commands in the code-mode sandbox: no network, only the workspace mounted (MCP-6, D-024)."""
from __future__ import annotations

import os
import re
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

SANDBOX_IMAGE = "locarness/sandbox:1"  # R-818: the tag carries this project's name, the same in the public tree
RUST_SANDBOX_IMAGE = "locarness/sandbox-rust:1"  # D-108: the same image plus the Rust toolchain, named by a project's [sandbox] image


@dataclass
class CmdResult:
    exit_code: int
    output: str
    seconds: float
    timed_out: bool


def clip(text: str, limit: int) -> str:
    """Keep the head and the tail of long output; the middle is the least informative part."""
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n… [{len(text) - limit} chars cut] …\n{text[-half:]}"


def user_args() -> list[str]:
    """`--user uid:gid` so files written in the workspace stay the host user's: right under a rootful docker, wrong under a
    rootless one, where the container's root already is the host user and `--user` maps to a subordinate uid that cannot
    write the mount (D-108, found when cargo had to write `target/`: the bench's containers only ever read). Read once."""
    global _ROOTLESS
    if _ROOTLESS is None:
        try:
            info = subprocess.run(["docker", "info", "--format", "{{.SecurityOptions}}"], capture_output=True, text=True, timeout=20).stdout
        except Exception:
            info = ""
        _ROOTLESS = "name=rootless" in info
    if _ROOTLESS or not hasattr(os, "getuid"):
        return []  # SANDBOX-user: no --user under rootless docker or Windows
    return ["--user", f"{os.getuid()}:{os.getgid()}"]


_ROOTLESS: bool | None = None
DEFAULT_MEMORY = "2g"  # the container's caps for a Python project's tests; a Rust project's config raises them (D-108)
DEFAULT_CPUS = 2


def cache_root() -> Path:
    """The only place a writable mount may be (D-221): `~/.cache/locarness/`."""
    return Path("~/.cache/locarness").expanduser()



_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class SandboxRefused(RuntimeError):
    """A sandbox setting the project's config asks for cannot be honoured; the message names the setting (a path, a variable's name), never a value."""


@dataclass(frozen=True)
class Mount:
    """`[sandbox] mounts` (D-221): a host folder at an absolute path of the container, read-only (`ro`) or, for at most one, writable (`rw`) under the cache root."""
    host: str
    path: str
    mode: str = "ro"


def parse_mounts(table: list, env: dict) -> tuple[tuple[Mount, ...], dict[str, str]]:
    """The `[sandbox]` `mounts` array and `env` table as values, checked at config load: modes, container paths, the one writable mount under `~/.cache/locarness/`, variable names.
    Whether a host folder exists is checked when a call is made (`check_mounts`), since a folder can come and go."""
    mounts = []
    for m in table or []:
        if not isinstance(m, dict) or set(m) - {"host", "path", "mode"} or "host" not in m or "path" not in m:
            raise ValueError(f"a [sandbox] mounts entry is {{host, path, mode}}: {sorted(m) if isinstance(m, dict) else m!r}")
        mount = Mount(str(Path(str(m["host"])).expanduser()), str(m["path"]), str(m.get("mode", "ro")))
        if mount.mode not in ("ro", "rw"):
            raise ValueError(f"[sandbox] mount {mount.host}: mode is `ro` or `rw`, not {mount.mode!r}")
        if not mount.path.startswith("/") or mount.path.rstrip("/") in ("", "/workspace") or mount.path.startswith("/workspace/"):
            raise ValueError(f"[sandbox] mount {mount.host}: the container path must be absolute and not the workspace's, {mount.path!r}")
        mounts.append(mount)
    writable = [m for m in mounts if m.mode == "rw"]
    if len(writable) > 1:
        raise ValueError("[sandbox] mounts: at most one writable mount, found " + ", ".join(m.host for m in writable))
    for m in writable:
        if not Path(m.host).resolve().is_relative_to(cache_root().resolve()):
            raise ValueError(f"[sandbox] mount {m.host}: a writable mount lies under {cache_root()}")
    paths = [m.path.rstrip("/") for m in mounts]
    if len(set(paths)) != len(paths):
        raise ValueError("[sandbox] mounts: two mounts at one container path")
    bad = sorted(k for k in (env or {}) if not _ENV_NAME.match(str(k)))
    if bad:
        raise ValueError(f"[sandbox] env: not a variable name: {', '.join(map(repr, bad))}")
    return tuple(mounts), {str(k): str(v) for k, v in (env or {}).items()}


def check_mounts(mounts: tuple[Mount, ...]) -> None:
    """A mount whose host folder is missing is a refusal that names it, before anything runs."""
    missing = [m.host for m in mounts if not Path(m.host).is_dir()]
    if missing:
        raise SandboxRefused("[sandbox] mounts: the host folder " + ", ".join(missing) + " does not exist")


def docker_args(cmd: str, workdir: Path, name: str, *, timeout: int, image: str, read_only: bool, memory: str, cpus: int, mounts: tuple[Mount, ...] = (),
                env_names: tuple[str, ...] = ()) -> list[str]:
    """The one place the sandbox's `docker run` arguments are built. `mounts` come after the workspace; `env_names` are passed by name only (`-e NAME`): the values travel in the
    child's environment, so no value is on a command line or in a log."""
    check_mounts(mounts)
    args = [
        "docker", "run", "--rm", "--name", name,
        "--network", "none", "--memory", memory, "--cpus", str(cpus), "--pids-limit", "256",
        *user_args(),
        "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTHONFAULTHANDLER=1", "-e", "HOME=/tmp",
        "-v", f"{Path(workdir).resolve()}:/workspace{':ro' if read_only else ''}", "-w", "/workspace",
    ]
    for m in mounts:
        args += ["-v", f"{Path(m.host).resolve()}:{m.path}:{m.mode}"]
    for n in env_names:
        args += ["-e", n]
    return args + ["--entrypoint", "sh", image, "-c", f"timeout -s ABRT -k 3 {timeout} sh -c {_quote(cmd)}"]


def faulthandler_frame(output: str, max_frames: int = 8) -> str:
    """Extract concise Python hang frames emitted by PYTHONFAULTHANDLER on SIGABRT (skip C stack noise)."""
    if not output or "Current thread" not in output:
        return ""
    lines, keep, inside = output.splitlines(), [], False
    for ln in lines:
        if ln.startswith("Current thread ") and "C stack trace" not in ln:
            inside = True
            keep.append(ln)
        elif inside and ln.startswith("  File "):
            keep.append(ln)
            if len(keep) >= max_frames + 1:
                break
        elif inside and ln.strip() == "":
            break
    return ("\nHang stack trace (where code was stuck):\n" + "\n".join(keep)) if len(keep) > 1 else ""


def _run_local(cmd: str, workdir: Path, timeout: int, env: dict[str, str]) -> CmdResult:
    """Run `cmd` directly in `workdir` (for headless execution inside an already-isolated container)."""
    child_env = {**os.environ, "PYTHONFAULTHANDLER": "1", **(env or {})}
    t0 = time.monotonic()
    try:
        p = subprocess.run(["sh", "-c", cmd], cwd=str(workdir), capture_output=True, text=True, timeout=timeout, env=child_env)
        return CmdResult(p.returncode, (p.stdout or "") + (p.stderr or ""), time.monotonic() - t0, False)
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return CmdResult(124, out, time.monotonic() - t0, True)


def run_in_sandbox(
    cmd: str,
    workdir: Path,
    *,
    timeout: int = 60,
    image: str = SANDBOX_IMAGE,
    read_only: bool = False,  # EXEC-1 (D-091): a snippet sees the workspace and cannot write it
    memory: str = DEFAULT_MEMORY,
    cpus: int = DEFAULT_CPUS,
    mounts: tuple[Mount, ...] = (),  # D-221: [sandbox] mounts, read-only folders and at most one cache, for every call of the project
    env: dict[str, str] | None = None,  # D-221: [sandbox] env
    local_exec: bool = False,  # opt-in for headless execution inside a benchmark task container (no nested Docker)
) -> CmdResult:
    """Run `cmd` with `sh -c` in a throwaway container, `workdir` mounted at /workspace.

    Runs as the host user so files written in the workspace stay deletable, and without bytecode
    files so the workspace stays clean. The output comes back in full: code parses it (the `prove`
    hook reads one status line per goal, D-082), and each reader clips what it shows or stores
    (`FileView.keep` for the model, the evidence record in `RunActions._run_cmd`).
    """
    env = env or {}
    if local_exec:
        return _run_local(cmd, workdir, timeout, env)
    name = f"locarness-{uuid.uuid4().hex[:12]}"
    args = docker_args(cmd, workdir, name, timeout=timeout, image=image, read_only=read_only, memory=memory, cpus=cpus, mounts=mounts, env_names=tuple(env))
    child_env = {**os.environ, **env} if env else None
    t0 = time.monotonic()
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout + 15, env=child_env)
        out = (p.stdout or "") + (p.stderr or "")
        return CmdResult(p.returncode, out, time.monotonic() - t0, p.returncode == 124)
    except subprocess.TimeoutExpired as e:
        subprocess.run(["docker", "kill", name], capture_output=True)
        out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return CmdResult(124, out, time.monotonic() - t0, True)


def _quote(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"
