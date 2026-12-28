"""Externalized pluggable post-edit & task hint system (`locarness/hints.py`).

Decouples static post-edit hints from `editcheck.py` and lets users or external planners
extend hints without editing core Python via `.locarness/hints.toml` or `--hints <file>`:
- `[[rule]]`: custom regex post-edit checks (`id`, `glob`, `pattern`, `message`, optional `requires`)
- `[[task_hint]]`: human/planner-provided pitfall hints injected as concise guidance
"""
from __future__ import annotations

import ast
from fnmatch import fnmatch
from pathlib import Path
import re
import tomllib

from .run_types import EDITS  # noqa: F401 (keeps domain alignment clear)

VARARG_SIG_CHANGE = "EDIT-VARARG-SIG"
DROPPED_CODE = "EDIT-DROPPED-CODE"
ANCHORED_REGEX = "EDIT-ANCHORED-REGEX"
RETURN_ARITY = "EDIT-RETURN-ARITY"
CUSTOM_HINT = "EDIT-CUSTOM-HINT"
HINTS_FILE = ".locarness/hints.toml"


def _vararg_sigs(tree: ast.Module) -> dict[str, tuple[list[str], str]]:
    return {
        n.name: ([a.arg for a in n.args.args], n.args.vararg.arg)
        for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.args.vararg is not None
    }


def vararg_sig_changed(before: str | None, after: str, path: str, finding_cls) -> list:
    """Warn when a `*vararg` function gains a leading positional param or a call leaves `*vararg` empty / puts it last."""
    if not path.endswith(".py"):
        return []
    try:
        new, old = ast.parse(after), (ast.parse(before) if before else None)
    except SyntaxError:
        return []
    old_sigs, new_sigs, out = (_vararg_sigs(old) if old else {}), _vararg_sigs(new), []
    for name, (nargs, nv) in new_sigs.items():
        calls = [c for c in ast.walk(new) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == name] if nargs else []
        if not calls:
            continue
        oargs, ov = old_sigs.get(name, (nargs, nv))
        nsig = ", ".join(nargs + [f"*{nv}"])
        if len(nargs) > len(oargs):
            osig, lns = ", ".join(oargs + [f"*{ov}"]), ", ".join(str(c.lineno) for c in calls[:6])
            out.append(finding_cls(VARARG_SIG_CHANGE, f"{path}: `{name}` signature changed from ({osig}) to ({nsig}) — update call sites at lines {lns} to pass `{nargs[0]}` as the 1st argument (or make `{nargs[0]}` keyword-only after `*{nv}`)."))
            continue
        p0 = nargs[0]
        bad = [
            c.lineno for c in calls
            if not any(isinstance(a, ast.Starred) for a in c.args)
            and (len(c.args) <= len(nargs) or (isinstance(c.args[-1], ast.Name) and c.args[-1].id == p0) or (isinstance(c.args[-1], ast.Attribute) and c.args[-1].attr == p0))
        ]
        if bad:
            out.append(finding_cls(VARARG_SIG_CHANGE, f"{path}: call to `{name}({nsig})` at line(s) {', '.join(str(ln) for ln in bad[:6])} has `{p0}` missing or in the wrong slot (leaving `*{nv}` empty or passing `{p0}` last)."))
    return out


def anchored_regex_match(after: str, path: str, finding_cls) -> list:
    """Warn when a `$`-anchored `re.compile(...)` is called with 2-arg `.match(src, pos)` (offset scanning)."""
    try:
        tree = ast.parse(after) if path.endswith(".py") else None
    except SyntaxError:
        return []
    if tree is None:
        return []
    anchored = {
        n.targets[0].id: n.value.args[0].value
        for n in ast.walk(tree)
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
        and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "compile"
        and n.value.args and isinstance(n.value.args[0], ast.Constant) and isinstance(n.value.args[0].value, str)
        and n.value.args[0].value.endswith("$") and not n.value.args[0].value.endswith(r"\$")
    }
    return [
        finding_cls(ANCHORED_REGEX, f"{path}:{n.lineno} calls `{n.func.value.id}.match(..., pos)` with a `$`-anchored regex ({anchored[n.func.value.id]!r}) — remove `^`/`$` when scanning at an offset, otherwise it only matches at end-of-string.")
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "match"
        and len(n.args) >= 2 and isinstance(n.func.value, ast.Name) and n.func.value.id in anchored
    ][:2]


def _isinstance_types(node: ast.AST) -> set[str]:
    return {
        e.id if isinstance(e, ast.Name) else e.attr
        for c in ast.walk(node)
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "isinstance" and len(c.args) >= 2
        for e in (c.args[1].elts if isinstance(c.args[1], ast.Tuple) else [c.args[1]])
        if isinstance(e, (ast.Name, ast.Attribute))
    }


def dropped_code(before: str | None, after: str, path: str, finding_cls) -> list:
    """Non-blocking warning when an edit drops existing top-level defs/classes or `isinstance` branches in a function."""
    if before is None or not path.endswith(".py"):
        return []
    try:
        old, new = ast.parse(before), ast.parse(after)
    except SyntaxError:
        return []
    out: list = []
    defs = lambda t: {n.name: n for n in t.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    old_top, new_top = defs(old), defs(new)
    if gone := sorted(k for k in old_top if k not in new_top and not k.startswith("_")):
        out.append(finding_cls(DROPPED_CODE, f"{path}: edit removed previously existing definition(s): {', '.join(gone[:6])} — restore them unless intentionally deleted (prefer surgical `replace` over full-file `write_file`)."))
    for name, ofn in old_top.items():
        if name in new_top and isinstance(ofn, (ast.FunctionDef, ast.AsyncFunctionDef)) and (lost := sorted(_isinstance_types(ofn) - _isinstance_types(new_top[name]))):
            out.append(finding_cls(DROPPED_CODE, f"{path}: `{name}` dropped previously handled `isinstance` branch(es): {', '.join(lost[:6])} — restore them unless intentionally removed."))
    return out[:2]


def _load_toml_hints(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def custom_rule_hints(ws: Path | None, before: str | None, after: str, path: str, finding_cls) -> list:
    """Evaluate external `[[rule]]` regex checks from `.locarness/hints.toml` (only on newly triggered matches)."""
    if ws is None:
        return []
    data = _load_toml_hints(ws / HINTS_FILE)
    out: list = []
    for rule in data.get("rule") or []:
        glob_pat, pat, msg = str(rule.get("glob") or "*"), str(rule.get("pattern") or ""), str(rule.get("message") or "").strip()
        if not pat or not msg or not fnmatch(path, glob_pat):
            continue
        req = str(rule.get("requires") or "")
        if req and req not in after:
            continue
        try:
            rx = re.compile(pat)
        except re.error:
            continue
        if rx.search(after) and not (before and rx.search(before)):
            code = str(rule.get("id") or CUSTOM_HINT)
            out.append(finding_cls(code, f"{path}: {msg}"))
    return out[:3]


def load_task_hints(ws: Path, hints_path: str = "") -> list[str]:
    """Load external human/planner task hints from `.locarness/hints.toml` (`[[task_hint]]`) and/or `--hints <file>`."""
    hints: list[str] = []
    for entry in _load_toml_hints(ws / HINTS_FILE).get("task_hint") or []:
        if text := str(entry.get("text") or "").strip():
            hints.append(text)
    if hints_path.strip():
        p = Path(hints_path.strip())
        if not p.is_absolute():
            p = ws / p
        if p.is_file():
            if p.suffix.lower() == ".toml":
                for entry in _load_toml_hints(p).get("task_hint") or []:
                    if text := str(entry.get("text") or "").strip():
                        hints.append(text)
            else:
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    clean = line.strip().lstrip("-* ").strip()
                    if clean and not clean.startswith("#"):
                        hints.append(clean)
    return list(dict.fromkeys(hints))[:12]


def return_arity_changed(before: str | None, after: str, path: str, finding_cls, *, ws: Path | None = None) -> list:
    """Warn when a public function/method changes its returned tuple arity (breaking unpacking callers)."""
    if before is None or not path.endswith(".py"):
        return []
    from .contracts import caller_files, public_signatures
    old_sigs, new_sigs = public_signatures(before), public_signatures(after)
    out: list = []
    for name, old_s in old_sigs.items():
        new_s = new_sigs.get(name)
        if not new_s or old_s.arity is None or new_s.arity == old_s.arity:
            continue
        new_desc = f"{new_s.arity} values" if new_s.arity else "a different shape"
        callers = [f for f, _ in caller_files(ws, name.split(".")[-1], exclude={path})] if ws else []
        where = f" (callers in {', '.join(callers[:4])})" if callers else ""
        out.append(finding_cls(
            RETURN_ARITY,
            f"{path}: `{name}` changed return tuple size from {old_s.arity} values to {new_desc}{where} — keep the existing {old_s.arity}-tuple return contract so unpacking callers do not break, or add a new helper function.",
        ))
    return out[:2]


def run_pluggable_hints(before: str | None, after: str, path: str, finding_cls, *, ws: Path | None = None) -> list:
    """Run all built-in pluggable AST hints plus any workspace `.locarness/hints.toml` rules."""
    return (
        vararg_sig_changed(before, after, path, finding_cls)
        + dropped_code(before, after, path, finding_cls)
        + anchored_regex_match(after, path, finding_cls)
        + return_arity_changed(before, after, path, finding_cls, ws=ws)
        + custom_rule_hints(ws, before, after, path, finding_cls)
    )
