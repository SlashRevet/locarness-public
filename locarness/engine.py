"""D-213's amendment (R-882, R-902): the engine of a load, read without a model call, and what is kept of it.

LM Studio's engine updates apart from the app (the project's records named runtime 2.38.0 while 2.67.0 ran), and the draft setting changes what the model writes at
temperature 0 (R-902). So a load and a run record which engine build ran and whether the draft was on.

**The process line carries the server's API key, so no argument is kept but an allow-list's.** `parse_args` walks a server's arguments once and keeps only `ALLOWED`
flags (`--ctx-size`, `--parallel`, `--spec-type`, every `--spec-draft-*`, `--flash-attn`, `--cache-type-k`, `--cache-type-v`) with their values; every other argument is read
for nothing but being skipped, and `--model` only to decide whether this process is the load's (a yes or no, the path is not kept). Nothing an `Engine` holds, returns or
prints is a raw argument; the executable's folder name gives the runtime package and version and the home folder in its path is dropped. No process found, or two, is an
engine recorded as unknown with its reason: reading it is never a refusal.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

ALLOWED = ("--ctx-size", "--parallel", "--spec-type", "--flash-attn", "--cache-type-k", "--cache-type-v")
ALLOWED_PREFIX = ("--spec-draft-",)
_PACKAGE = re.compile(r"^(?P<package>.+?)-(?P<version>\d+(?:\.\d+)+)$")  # `llama.cpp-linux-x86_64-nvidia-cuda12-avx2-2.67.0`


def _allowed(flag: str) -> bool:
    return flag in ALLOWED or flag.startswith(ALLOWED_PREFIX)


@dataclass(frozen=True)
class Engine:
    """The engine of one load: its runtime package and version and the allow-listed settings; or unknown, with the reason."""
    known: bool
    package: str = ""
    version: str = ""
    settings: dict[str, str] = field(default_factory=dict)
    reason: str = ""  # why it is unknown
    source: str = ""  # what it was read from: "process" (LM Studio's server) or "configured binary" (our own, D-122)

    @property
    def draft(self) -> str:
        """`off` (no `--spec-type`, or `none`) or the type the draft runs with (`draft-mtp`)."""
        kind = self.settings.get("--spec-type", "none")
        return "off" if kind == "none" else kind

    @property
    def draft_setting(self) -> tuple:
        """What the draft is, for comparing two engines: its type and every `--spec-draft-*` value."""
        return (self.draft, tuple(sorted((k, v) for k, v in self.settings.items() if k.startswith(ALLOWED_PREFIX))))

    def line(self) -> str:
        if not self.known:
            return f"engine: unknown ({self.reason})"
        draft = "draft off" if self.draft == "off" else f"draft on ({self.draft})"
        rest = ", ".join(f"{k[2:]} {v}" for k, v in sorted(self.settings.items()) if k != "--spec-type" and not k.startswith(ALLOWED_PREFIX))
        return f"engine: {self.package} {self.version or '?'}, {draft}" + (f", {rest}" if rest else "")

    def to_dict(self) -> dict:
        return {"known": self.known, "package": self.package, "version": self.version, "draft": self.draft, "settings": dict(sorted(self.settings.items())),
                "reason": self.reason, "source": self.source}

    @classmethod
    def from_dict(cls, d: dict) -> "Engine":
        return cls(bool(d.get("known")), d.get("package", ""), d.get("version", ""), {k: str(v) for k, v in (d.get("settings") or {}).items()}, d.get("reason", ""), d.get("source", ""))


def unknown(reason: str) -> Engine:
    return Engine(False, reason=reason)


def package_of(exe_dir_name: str) -> tuple[str, str]:
    """(package, version) from the runtime folder's name; the whole name and no version when it has none."""
    m = _PACKAGE.match(exe_dir_name)
    return (m.group("package"), m.group("version")) if m else (exe_dir_name, "")


def parse_args(argv: list[str]) -> tuple[dict[str, str], str | None]:
    """(the allow-listed settings, the `--model` value) of a server's arguments. The model value is for the caller to compare and drop; no other argument leaves this function."""
    kept: dict[str, str] = {}
    model = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        flag, eq, inline = arg.partition("=")
        has_next = i + 1 < len(argv) and not argv[i + 1].startswith("--")
        if flag == "--model":
            model = inline if eq else (argv[i + 1] if has_next else None)
        elif _allowed(flag):
            kept[flag] = inline if eq else (argv[i + 1] if has_next else "")
        i += 1 + (0 if eq or not has_next else 1)
    return kept, model


@dataclass(frozen=True)
class Process:
    """What is kept of one running `llama-server` that is the load's: its runtime folder's name and the allow-listed settings. No other argument, no path."""
    folder: str
    settings: dict[str, str]


def process_of(exe: str, argv: list[str], model_file: str) -> Process | None:
    """The process if it is a `llama-server` whose `--model` is `model_file` (the file the load log names); else None. `argv` is not kept."""
    if Path(exe or (argv[0] if argv else "")).name != "llama-server":
        return None
    kept, model = parse_args(argv[1:])
    if not model or not model_file or not (model == model_file or model_file.endswith(model) or model.endswith(model_file)):
        return None
    return Process(Path(exe or argv[0]).parent.name, kept)


def engine_from(processes: list[Process]) -> Engine:
    """The engine of the load from the matching processes: exactly one, else unknown with the reason."""
    if not processes:
        return unknown("no running llama-server has the loaded model file")
    if len(processes) > 1:
        return unknown(f"{len(processes)} running llama-servers have the loaded model file")
    package, version = package_of(processes[0].folder)
    return Engine(True, package, version, dict(processes[0].settings), "", "process")


def running(model_file: str, proc_root: Path = Path("/proc")) -> list[Process]:
    """The edge: every process of `proc_root` (Linux `/proc`) that `process_of` accepts. Reads each command line and executable link and keeps only what `process_of` keeps."""
    found = []
    for d in sorted(p for p in proc_root.iterdir() if p.name.isdigit()) if proc_root.is_dir() else []:
        try:
            argv = (d / "cmdline").read_bytes().decode(errors="replace").split("\0")
            exe = os.readlink(d / "exe") if (d / "exe").is_symlink() else ""
        except OSError:
            continue  # gone, or not ours to read
        if p := process_of(exe, [a for a in argv if a != ""], model_file):
            found.append(p)
    return found


def read_lmstudio_engine(model_file: str, proc_root: Path = Path("/proc")) -> Engine:
    """The engine of LM Studio's running load: the `llama-server` whose `--model` is `model_file`. Never raises: an unreadable table is an unknown engine."""
    if not model_file:
        return unknown("the load log names no model file")
    try:
        return engine_from(running(model_file, proc_root))
    except OSError as e:
        return unknown(f"the process table cannot be read ({e.__class__.__name__})")


def engine_of_binary(binary: str, flags: list[str]) -> Engine:
    """Our own `llama-server` (D-122): the configured binary's runtime folder and the configured flags, through the same allow-list (the configured flags carry no key by construction)."""
    folder = Path(os.path.expanduser(binary)).parent.name
    package, version = package_of(folder)
    kept, _ = parse_args(flags)
    return Engine(True, package, version, kept, "", "configured binary")


def difference(previous: Engine | None, now: Engine) -> str:
    """One line when the package, the version or the draft setting differs from the last recorded engine; "" when they are the same, when there is no earlier record
    (the first record has nothing to compare) or when either engine is unknown."""
    if previous is None or not (previous.known and now.known):
        return ""
    parts = []
    if previous.package != now.package:
        parts.append(f"package {previous.package} -> {now.package}")
    if previous.version != now.version:
        parts.append(f"version {previous.version or '?'} -> {now.version or '?'}")
    if previous.draft_setting != now.draft_setting:
        parts.append(f"draft {previous.draft} -> {now.draft}" if previous.draft != now.draft else f"draft settings {dict(previous.draft_setting[1])} -> {dict(now.draft_setting[1])}")
    return "engine differs from the last recorded one: " + "; ".join(parts) if parts else ""


__all__ = ["ALLOWED", "Engine", "Process", "difference", "engine_from", "engine_of_binary", "package_of", "parse_args", "process_of", "read_lmstudio_engine", "running", "unknown"]
