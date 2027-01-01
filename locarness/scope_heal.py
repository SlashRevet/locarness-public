"""Generalized slice-scope normalization and automatic write_roots widening (`scope_heal.py`).

Eliminates recurring planner-scope friction across all languages without project-specific rules:
1. Pre-flight normalization: pairs C/C++ sources with existing sibling headers and includes any
   non-protected test files referenced in `accept_cmd`.
2. Dynamic scope healing on retry: detects when a run blocked on a write_roots rejection or a
   repeated read-loop over a non-protected project file outside `write_roots`, and widens
   `write_roots` safely (never touching protected roots like `.git`, `.locarness`, or `ref_roots`).
"""
from __future__ import annotations

import json
import re
from dataclasses import is_dataclass, replace
from pathlib import Path
from typing import Iterable

_REJECT_RE = re.compile(r"only files under .+ may be changed, not '([^']+)'")
_TEST_PATH_RE = re.compile(r"\b(?:tests|test)/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+")
_READ_PART_RE = re.compile(r"^lines \d+-\d+ of ([^:\n]+):")
_UNDEF_REF_RE = re.compile(r"undefined reference to [`']([A-Za-z_][A-Za-z0-9_]*)'")
_CC_CMD_RE = re.compile(r"\b(?:gcc|g\+\+|clang|clang\+\+)\b")
_SKIP_DIRS = {".git", ".locarness", "build", "tests", "test", "rom", "node_modules", ".venv"}
_SIBLING_EXTS = {
    ".c": (".h",),
    ".cc": (".h", ".hpp"),
    ".cpp": (".h", ".hpp"),
    ".h": (".c", ".cc", ".cpp"),
    ".hpp": (".cpp", ".cc"),
}
_DEFAULT_PROTECTED = (".git", ".locarness", "tests_proof")


def _norm(p: str) -> str:
    return p.strip().lstrip("./").rstrip("/")


def _is_protected(rel: str, protected: Iterable[str]) -> bool:
    clean = _norm(rel)
    if not clean or clean.startswith("/") or ".." in Path(clean).parts:
        return True
    for raw in (*_DEFAULT_PROTECTED, *protected):
        prot = _norm(raw)
        if prot and (clean == prot or clean.startswith(prot + "/")):
            return True
    return False


def _in_roots(rel: str, roots: Iterable[str]) -> bool:
    clean = _norm(rel)
    for raw in roots:
        r = _norm(raw)
        if r in ("", ".") or clean == r or clean.startswith(r + "/"):
            return True
    return False


def _sibling_paths(ws: Path, rel: str) -> list[str]:
    p = Path(_norm(rel))
    out: list[str] = []
    for ext in _SIBLING_EXTS.get(p.suffix.lower(), ()):
        cand = str(p.with_suffix(ext))
        if (ws / cand).is_file():
            out.append(cand)
    return out


def normalize_write_roots(
    ws: Path, write_roots: list[str], accept_cmd: str = "", protected: Iterable[str] = (),
) -> list[str]:
    """Return deduplicated `write_roots` with protected paths scrubbed, sibling C/C++ headers, and non-protected test files."""
    out: list[str] = []
    for raw in write_roots:
        r = _norm(raw) or "."
        if r != "." and _is_protected(r, protected):
            continue
        if r not in out:
            out.append(r)
        for sib in _sibling_paths(ws, r):
            if sib not in out and not _is_protected(sib, protected):
                out.append(sib)
    for tf in _TEST_PATH_RE.findall(accept_cmd or ""):
        clean = _norm(tf)
        if clean not in out and not _is_protected(clean, protected):
            out.append(clean)
    return out


def estimate_preflight_split(
    ws: Path,
    prompt_text: str,
    write_roots: list[str],
    context_tokens: int,
    required_symbols: Iterable[str] = (),
) -> tuple[bool, str]:
    """Pre-flight check (Item #12): flag slices likely to exhaust context/budget before Attempt 1."""
    syms = [s for s in required_symbols if str(s).strip()]
    if len(syms) >= 4:
        return True, f"{len(syms)} required symbols (>= 4)"
    est_tokens = len(prompt_text) // 4
    total_lines = 0
    for raw in write_roots:
        p = ws / _norm(raw)
        if p.is_file():
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
                total_lines += len(text.splitlines())
                est_tokens += len(text) // 4
            except OSError:
                pass
    if context_tokens > 0 and est_tokens > int(context_tokens * 0.65):
        return True, f"estimated prompt+files {est_tokens} tokens > 65% of {context_tokens}"
    if total_lines > 400 and len(prompt_text) > 1200:
        return True, f"writable targets {total_lines} lines (> 400) with large multi-part prompt"
    return False, ""


def detect_scope_block(
    steps: list[dict], write_roots: list[str], protected: Iterable[str] = (),
) -> list[str]:
    """Return non-protected project files that caused write_roots rejections or repeated read-loops."""
    rejected: list[str] = []
    read_counts: dict[str, int] = {}
    for s in steps:
        res = str(s.get("result") or "")
        for m in _REJECT_RE.finditer(res):
            p = _norm(m.group(1))
            if p not in rejected:
                rejected.append(p)
        if s.get("action") in ("read_file", "read_part"):
            target = ""
            try:
                raw_c = json.loads(s.get("call") or "{}")
                c_args = (raw_c.get("call") or {}).get("args") if isinstance(raw_c, dict) and isinstance(raw_c.get("call"), dict) else raw_c
                target = _norm(str((c_args or {}).get("path") or ""))
            except Exception:
                pass
            if not target:
                if m := _READ_PART_RE.match(res):
                    target = _norm(m.group(1))
            if target:
                read_counts[target] = read_counts.get(target, 0) + 1
    candidates = list(rejected) + [p for p, c in read_counts.items() if c >= 2 and p not in rejected]
    return [p for p in candidates if not _is_protected(p, protected) and not _in_roots(p, write_roots)]


def widen_write_roots(
    ws: Path, write_roots: list[str], extra_paths: list[str], protected: Iterable[str] = (),
) -> tuple[list[str], list[str]]:
    """Safely append validated in-workspace non-protected paths (+ sibling headers) to `write_roots`."""
    widened = list(write_roots)
    added: list[str] = []
    for raw in extra_paths:
        p = _norm(raw)
        if _is_protected(p, protected) or _in_roots(p, widened):
            continue
        if not ((ws / p).exists() or (ws / p).parent.is_dir()):
            continue
        widened.append(p)
        added.append(p)
        for sib in _sibling_paths(ws, p):
            if not _is_protected(sib, protected) and not _in_roots(sib, widened):
                widened.append(sib)
                added.append(sib)
    return widened, added


def _find_c_def_file(ws: Path, symbol: str) -> str | None:
    pat = re.compile(rf"(?m)^[^\n/#*]*\b{re.escape(symbol)}\s*\([^;]*\)\s*\{{")
    for p in sorted(ws.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".c", ".cc", ".cpp"):
            continue
        if any(part in _SKIP_DIRS for part in p.relative_to(ws).parts):
            continue
        try:
            if pat.search(p.read_text(encoding="utf-8", errors="ignore")):
                return p.relative_to(ws).as_posix()
        except Exception:
            continue
    return None


def heal_link_cmd(ws: Path, accept_cmd: str, error_texts: Iterable[str]) -> tuple[str, list[str]]:
    """Add missing workspace C/C++ source files to a gcc/clang `accept_cmd` on `undefined reference`."""
    if not accept_cmd or not _CC_CMD_RE.search(accept_cmd):
        return accept_cmd, []
    syms: list[str] = []
    for txt in error_texts:
        for m in _UNDEF_REF_RE.finditer(str(txt or "")):
            if m.group(1) not in syms:
                syms.append(m.group(1))
    if not syms:
        return accept_cmd, []
    missing: list[str] = []
    for sym in syms:
        src = _find_c_def_file(ws, sym)
        if src and src not in accept_cmd and src not in missing:
            missing.append(src)
    if not missing:
        return accept_cmd, []
    insert = " ".join(missing)
    if " -o " in accept_cmd:
        healed = accept_cmd.replace(" -o ", f" {insert} -o ", 1)
    else:
        healed = f"{accept_cmd} {insert}"
    return healed, missing


def apply_scope_heal(ws: Path, rc, slice_def: dict, step_rows: list[dict]) -> tuple[object, list[str]]:
    """Widen `write_roots` on scope blocks and heal missing C/C++ link sources on `undefined reference`."""
    protected = list(getattr(rc, "protected", ()) or ()) + list(getattr(rc, "ref_roots", ()) or ())
    cur_roots = list(getattr(rc, "write_roots", None) or slice_def.get("write_roots") or [])
    added: list[str] = []
    blocked = detect_scope_block(step_rows, cur_roots, protected)
    if blocked:
        widened, w_added = widen_write_roots(ws, cur_roots, blocked, protected)
        if w_added:
            slice_def["write_roots"] = widened
            added.extend(w_added)
            if is_dataclass(rc):
                show = getattr(rc, "show_roots", None)
                new_show = list(dict.fromkeys(list(show) + w_added)) if isinstance(show, list) else show
                rc = replace(rc, write_roots=widened, show_roots=new_show)
    if slice_def.get("accept_cmd"):
        healed_cmd, linked = heal_link_cmd(ws, str(slice_def["accept_cmd"]), [r.get("result", "") for r in step_rows])
        if linked:
            slice_def["accept_cmd"] = healed_cmd
            added.extend(f"link:{f}" for f in linked)
    return rc, added
