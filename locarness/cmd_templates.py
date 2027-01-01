"""Item #27: Parameterized Command Templates add-on (`locarness/cmd_templates.py`).

Built strictly as an Item #11 extension (`Hook` subclass) so Locarness core stays shell-free.
Projects or benchmark runners declare safe, slot-filling command templates in `.locarness/commands.toml`
(or via `--commands <path>`). The harness owns the binary, flags, strict slot validation, `shlex.quote`,
sandboxed execution, timeouts, and output clipping; the model only fills the typed JSON-schema slots.

Supported slot types in `[command.args]`:
    path        workspace-relative path (no `..`, no leading `/`, no shell metacharacters)
    ident       safe identifier/filter token (`[A-Za-z0-9_.:/-]+`, max 120 chars)
    int         strict integer (exposed as JSON schema `"integer"`)
    enum:a|b|c  exact match against pipe-separated allowed values
    text        bounded single-line string (max 160 chars), always `shlex.quote`d
    code        bounded multi-line code snippet (max 2000 chars, no NUL), always `shlex.quote`d
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shlex
import tomllib

from .actions import Action
from .hooks import Hook, HookContext
from .sandbox import clip, run_in_sandbox

COMMANDS_FILE = ".locarness/commands.toml"
RESERVED_ACTIONS = frozenset({
    "read_file", "write_file", "append_file", "replace", "run_tests",
    "done", "to_plan", "read_part", "grep", "find_symbol", "read_ref",
})
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,47}$")
_IDENT_RE = re.compile(r"^[A-Za-z0-9_.:/\-]{1,120}$")
_SLOT_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_BAD_PATH_CHARS = frozenset(";|&$`><\n\r\0'\"\\*?[]{}()!")


@dataclass(frozen=True)
class CommandTemplate:
    name: str
    description: str
    template: str
    args: dict[str, str]
    timeout: int = 30
    max_output: int = 2500
    cwd: str = ""


def _valid_slot_type(spec: str) -> bool:
    if spec in ("path", "ident", "int", "text", "code"):
        return True
    if spec.startswith("enum:"):
        choices = [c for c in spec[5:].split("|") if c]
        return len(choices) >= 1 and all("\n" not in c and "\r" not in c for c in choices)
    return False


def _parse_template(raw: dict) -> CommandTemplate:
    name = str(raw.get("name") or "").strip()
    if not _NAME_RE.match(name) or name in RESERVED_ACTIONS:
        raise ValueError(f"invalid or reserved command template name: {name!r}")
    template = str(raw.get("template") or "").strip()
    if not template or "\n" in template or "\r" in template:
        raise ValueError(f"command {name!r}: template must be a non-empty single line")
    raw_args = raw.get("args") or {}
    if not isinstance(raw_args, dict):
        raise ValueError(f"command {name!r}: args must be a table of slot -> type")
    args = {str(k): str(v).strip() for k, v in raw_args.items()}
    for k, st in args.items():
        if not _valid_slot_type(st):
            raise ValueError(f"command {name!r}: unknown slot type {st!r} for arg {k!r}")
    placeholders = set(_SLOT_RE.findall(template))
    if placeholders != set(args):
        raise ValueError(f"command {name!r}: template slots {sorted(placeholders)} != declared args {sorted(args)}")
    timeout = max(1, min(300, int(raw.get("timeout", 30))))
    max_output = max(200, min(20000, int(raw.get("max_output", 2500))))
    desc = str(raw.get("description") or f"Run parameterized command `{name}`").strip()
    return CommandTemplate(name, desc, template, args, timeout=timeout, max_output=max_output, cwd=str(raw.get("cwd") or "").strip())


def load_templates(ws: Path, path: str = "") -> list[CommandTemplate]:
    """Load and validate `[[command]]` entries from `path` or `<ws>/.locarness/commands.toml`."""
    target = (Path(path) if Path(path).is_absolute() else ws / path) if path else (ws / COMMANDS_FILE)
    if not target.is_file():
        if path:
            raise ValueError(f"commands file not found: {target}")
        return []
    data = tomllib.loads(target.read_text(encoding="utf-8"))
    seen: set[str] = set()
    out: list[CommandTemplate] = []
    for entry in data.get("command") or []:
        tpl = _parse_template(entry)
        if tpl.name in seen:
            raise ValueError(f"duplicate command template name: {tpl.name!r}")
        seen.add(tpl.name)
        out.append(tpl)
    return out


def validate_slot(ws: Path, slot_type: str, value: object) -> tuple[str | None, str | None]:
    """Validate one slot argument against its declared type; returns `(clean_str, error)`."""
    if slot_type == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return None, "must be an integer"
        return str(value), None
    if not isinstance(value, str):
        return None, f"must be a string ({slot_type})"
    if slot_type == "ident":
        return (value, None) if _IDENT_RE.match(value) else (None, "invalid ident (allowed: A-Z, a-z, 0-9, _ . : / -)")
    if slot_type == "path":
        if not value or value.startswith(("/", "~")) or any(ch in _BAD_PATH_CHARS for ch in value):
            return None, "invalid workspace-relative path"
        root = ws.resolve()
        resolved = (root / value).resolve()
        if not resolved.is_relative_to(root):
            return None, "path escapes workspace"
        return value, None
    if slot_type.startswith("enum:"):
        choices = [c for c in slot_type[5:].split("|") if c]
        return (value, None) if value in choices else (None, f"must be one of: {', '.join(choices)}")
    if slot_type == "text":
        if len(value) > 160 or any(ch in value for ch in ("\n", "\r", "\0")):
            return None, "text must be single-line and <= 160 chars"
        return value, None
    if slot_type == "code":
        if len(value) > 2000 or "\0" in value:
            return None, "code must be <= 2000 chars and contain no NUL bytes"
        return value, None
    return None, f"unsupported slot type {slot_type!r}"


def render_command(ws: Path, tpl: CommandTemplate, raw_args: dict) -> tuple[str | None, str | None]:
    """Validate all slots and render the final shell-safe command string with `shlex.quote`."""
    clean: dict[str, str] = {}
    for k, st in tpl.args.items():
        if k not in raw_args:
            return None, f"{tpl.name}: missing arg {k!r}"
        val, err = validate_slot(ws, st, raw_args[k])
        if err is not None:
            return None, f"{tpl.name}: invalid arg {k!r} ({err})"
        clean[k] = val if st == "int" else shlex.quote(val)
    rendered = _SLOT_RE.sub(lambda m: clean[m.group(1)], tpl.template)
    return rendered, None


class CommandTemplatesHook(Hook):
    """Exposes validated `.locarness/commands.toml` templates as constrained JSON-schema actions."""

    name = "cmd_templates"

    def __init__(self, ctx: HookContext, cfg):
        self.ctx, self.cfg = ctx, cfg
        self.templates = {t.name: t for t in load_templates(ctx.root, getattr(cfg, "commands_file", ""))}
        self.calls = 0

    def actions(self) -> list[Action]:
        out: list[Action] = []
        for t in self.templates.values():
            schema_args = {k: ("integer" if st == "int" else "string") for k, st in t.args.items()}
            hints = [f"{k}: {st}" for k, st in t.args.items()]
            desc = f"{t.description} [{'; '.join(hints)}]" if hints else t.description
            out.append(Action(t.name, desc, schema_args))
        return out

    def rules(self) -> str:
        if not self.templates:
            return ""
        names = ", ".join(self.templates)
        return f"- Parameterized command helpers ({names}) are read/test utilities; always edit files via `replace`/`write_file`.\n"

    def execute(self, name: str, args: dict) -> str | None:
        if name not in self.templates:
            return None
        tpl = self.templates[name]
        cmd, err = render_command(self.ctx.ws, tpl, args)
        if err is not None:
            return f"command rejected: {err}"
        run_dir = self.ctx.ws
        if tpl.cwd:
            cwd_val, cwd_err = validate_slot(self.ctx.ws, "path", tpl.cwd)
            if cwd_err is not None:
                return f"command rejected: invalid cwd ({cwd_err})"
            run_dir = (self.ctx.ws / cwd_val).resolve()
        self.calls += 1
        res = run_in_sandbox(cmd, run_dir, timeout=tpl.timeout, **self.cfg.sandbox)
        body = clip(res.output, tpl.max_output) if res.output else "(no output)"
        return f"exit {res.exit_code}\n{body}"

    def report(self) -> dict:
        return {"templates": len(self.templates), "calls": self.calls} if self.templates else {}


def make_hook(ctx: HookContext, cfg) -> Hook:
    """Item #11 extension factory entrypoint."""
    return CommandTemplatesHook(ctx, cfg)
