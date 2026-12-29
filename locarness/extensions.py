"""Item #11: Opt-in plugin / capability extension layer (`locarness/extensions.py`).

Keeps Locarness core minimal and language-agnostic by letting projects or external packages attach
extra `Hook` capabilities (custom actions, rules, checks, or toolchain add-ons) without modifying
core loop files. Zero extensions are loaded unless explicitly requested via `RunConfig.extensions`
or `--extensions` / `--commands`.

Supported extension specs:
    - Built-in add-on name (e.g. `"cmd_templates"`)
    - Already-registered hook name in `hooks.REGISTRY`
    - Installed Python entry point in group `"locarness.extensions"`
    - Dotted `"module.path:factory"` reference
    - Explicit Python file path (`.py` relative to workspace, absolute, or `.locarness/plugins/<name>.py`)
"""
from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
from pathlib import Path
from typing import Callable

from .hooks import Hook, HookContext, REGISTRY

ENTRYPOINT_GROUP = "locarness.extensions"
PLUGINS_DIR = ".locarness/plugins"
BUILTIN_EXTENSIONS: dict[str, str] = {
    "cmd_templates": "locarness.cmd_templates",
}


def _factory_from_module(mod, spec: str) -> Callable[[HookContext, object], Hook]:
    """Extract a `make_hook(ctx, cfg)` factory from a loaded extension module."""
    if callable(fn := getattr(mod, "make_hook", None)):
        return fn
    if callable(reg := getattr(mod, "register_extension", None)):
        before = set(REGISTRY)
        reg(REGISTRY)
        added = [k for k in REGISTRY if k not in before]
        if len(added) == 1:
            return REGISTRY[added[0]]
        if spec in REGISTRY:
            return REGISTRY[spec]
    if spec in REGISTRY:
        return REGISTRY[spec]
    raise ValueError(f"extension {spec!r} module defines neither `make_hook(ctx, cfg)` nor `register_extension(registry)`")


def _load_file_factory(path: Path, spec: str) -> Callable[[HookContext, object], Hook]:
    mod_name = f"locarness_ext_{path.stem}_{abs(hash(str(path))) % 100000}"
    loader_spec = importlib.util.spec_from_file_location(mod_name, path)
    if loader_spec is None or loader_spec.loader is None:
        raise ValueError(f"cannot load extension file: {path}")
    mod = importlib.util.module_from_spec(loader_spec)
    loader_spec.loader.exec_module(mod)
    return _factory_from_module(mod, spec)


def _find_entry_point(name: str) -> Callable[[HookContext, object], Hook] | None:
    try:
        eps = importlib.metadata.entry_points(group=ENTRYPOINT_GROUP)
    except TypeError:
        eps = importlib.metadata.entry_points().get(ENTRYPOINT_GROUP, ())  # pragma: no cover
    for ep in eps:
        if ep.name == name:
            obj = ep.load()
            return obj if callable(obj) else _factory_from_module(obj, name)
    return None


def resolve_extension(spec: str, ws: Path) -> Callable[[HookContext, object], Hook]:
    """Resolve one extension spec string into a `factory(ctx, cfg) -> Hook` callable."""
    raw = (spec or "").strip()
    if not raw:
        raise ValueError("empty extension spec")
    if raw in BUILTIN_EXTENSIONS:
        return _factory_from_module(importlib.import_module(BUILTIN_EXTENSIONS[raw]), raw)
    if raw in REGISTRY:
        return REGISTRY[raw]
    if (ep := _find_entry_point(raw)) is not None:
        return ep
    if ":" in raw and not Path(raw).is_file():
        mod_name, attr = raw.split(":", 1)
        fn = getattr(importlib.import_module(mod_name), attr, None)
        if not callable(fn):
            raise ValueError(f"extension {raw!r} is not callable")
        return fn
    candidates = [Path(raw), ws / raw, ws / PLUGINS_DIR / (raw if raw.endswith(".py") else f"{raw}.py")]
    for cand in candidates:
        if cand.is_file() and cand.suffix == ".py":
            return _load_file_factory(cand.resolve(), raw)
    raise ValueError(f"unknown extension {raw!r} (not a built-in add-on, entry point, module:fn, or .py plugin)")


def load_extensions(ctx: HookContext, cfg) -> list[Hook]:
    """Instantiate all opt-in extensions configured on `cfg` (empty list when none are enabled)."""
    specs = [s.strip() for s in (getattr(cfg, "extensions", ()) or ()) if str(s).strip()]
    if getattr(cfg, "commands_file", "") and "cmd_templates" not in specs:
        specs.append("cmd_templates")
    seen: list[str] = []
    for s in specs:
        if s not in seen:
            seen.append(s)
    hooks: list[Hook] = []
    for spec in seen:
        hook = resolve_extension(spec, ctx.root)(ctx, cfg)
        if not isinstance(hook, Hook):
            raise TypeError(f"extension {spec!r} returned {type(hook).__name__}, expected Hook")
        hooks.append(hook)
    return hooks
