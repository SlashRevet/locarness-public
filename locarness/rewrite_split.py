"""Item #28: Deterministic large-rewrite detection, file section maps, and chunked auto-split.

Zero-LLM-cost guards derived from `project.db` failure traces:
1. `file_section_map` + `large_rewrite_refusal`: attach exact symbol/section line spans when refusing
   a monolithic `write_file`/`c_write` overwrite so the model can edit surgically instead of fighting the guard.
2. `detect_write_cutoff` + `cutoff_result_message`: recognize mid-write output-token cutoffs and inject
   an immediate deterministic chunk-split directive.
3. `detect_large_rewrite` + `build_deterministic_split`: classify write cutoffs, repeated large-rewrite
   refusals, and untested full-file write thrash into deterministic 2-3 pass incremental plans.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Sequence

from .namespan import definitions

_WRITE_ACTIONS = frozenset({"write_file", "c_write"})
_CUTOFF_WRITE_RE = re.compile(r'"action"\s*:\s*"(write_file|c_write|append_file|c_append)"')
_CUTOFF_PATH_RE = re.compile(r'"path"\s*:\s*"([^"\n]{1,240})"')
_LISP_EXTS = (".scm", ".rkt", ".lisp", ".ss", ".el", ".clj")
_LISP_DEF_RE = re.compile(r"^\(\s*(?:define(?:-syntax|-macro|-record-type)?|defun|defmacro|defvar|defn)\s+\(?([^\s()\"';]+)")
_GENERIC_DEF_RE = re.compile(
    r"^(?:export\s+)?(?:async\s+)?(?:function|class|func|def|sub|interface|struct|type)\s+([A-Za-z_][\w$-]*)"
)
_EXEC_ACTIONS = frozenset({"run_tests", "run_python", "run_pytest", "run_make", "c_shell_check"})


@dataclass(frozen=True)
class LargeRewriteSignal:
    kind: str  # "write_cutoff" | "large_rewrite_refused" | "write_thrash"
    paths: tuple[str, ...]
    count: int
    detail: str


def _lisp_spans(text: str) -> list[tuple[str, int, int]]:
    """Top-level Scheme/Lisp definition spans `(name, start_line, end_line)` (1-based)."""
    lines, out, i = text.splitlines(), [], 0
    while i < len(lines):
        m = _LISP_DEF_RE.match(lines[i])
        if not m:
            i += 1
            continue
        depth, in_str, esc, j = 0, False, False, i
        while j < len(lines):
            for ch in lines[j]:
                if in_str:
                    in_str, esc = (False, False) if (ch == '"' and not esc) else (True, ch == "\\" and not esc)
                    continue
                if ch == ";":
                    break
                if ch == '"':
                    in_str = True
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            if depth <= 0 and j >= i:
                break
            j += 1
        out.append((m.group(1), i + 1, min(len(lines), j + 1)))
        i = max(i + 1, j + 1)
    return out


def _generic_spans(text: str) -> list[tuple[str, int, int]]:
    lines = text.splitlines()
    hits = [(m.group(1), idx + 1) for idx, ln in enumerate(lines) if (m := _GENERIC_DEF_RE.match(ln))]
    if not hits:
        return []
    out: list[tuple[str, int, int]] = []
    for k, (name, start) in enumerate(hits):
        end = (hits[k + 1][1] - 1) if k + 1 < len(hits) else len(lines)
        out.append((name, start, max(start, end)))
    return out


def file_section_map(path: str, text: str, max_items: int = 24) -> str:
    """Compact deterministic `name (Lstart-Lend)` outline for any source or text file."""
    n_lines = len(text.splitlines())
    if n_lines == 0:
        return "(empty file)"
    defs = definitions(path, text)
    spans = [(name, a, b) for name, _k, a, b, _priv in defs] if defs else []
    if not spans and path.lower().endswith(_LISP_EXTS):
        spans = _lisp_spans(text)
    if not spans:
        spans = _generic_spans(text)
    if not spans:
        step = 80
        spans = [(f"section_{i // step + 1}", i + 1, min(n_lines, i + step)) for i in range(0, n_lines, step)]
    shown = [f"{name} (L{a}-L{b})" for name, a, b in spans[:max_items]]
    extra = f", ... (+{len(spans) - max_items} more)" if len(spans) > max_items else ""
    return ", ".join(shown) + extra


def large_rewrite_refusal(
    path: str,
    existing_text: str,
    n_lines: int,
    *,
    write_act: str = "write_file",
    read_act: str = "read_part",
    replace_act: str = "replace",
    append_act: str = "append_file",
) -> str:
    """Actionable refusal for a monolithic overwrite, embedding the file's deterministic section map."""
    outline = file_section_map(path, existing_text)
    return (
        f"not applied: `{path}` already exists ({n_lines} lines). Do NOT rewrite large files with `{write_act}` "
        f"(risks token cutoff). Sections: {outline}. "
        f"use `{read_act}` to inspect the target span and `{replace_act}` to edit surgically, "
        f"or extend incrementally with `{append_act}`."
    )


def detect_write_cutoff(raw_output: str) -> tuple[bool, str]:
    """True when a token-limited completion was cut off mid-`write_file`/`c_write`/`append`."""
    if not raw_output:
        return False, ""
    if not _CUTOFF_WRITE_RE.search(raw_output):
        return False, ""
    m_path = _CUTOFF_PATH_RE.search(raw_output)
    return True, (m_path.group(1).strip() if m_path else "")


def cutoff_result_message(raw_output: str, capped: str = "") -> tuple[str, bool]:
    """Return `(step_result, is_large_write_cutoff)` for a `finish_reason='length'` step."""
    is_write, target = detect_write_cutoff(raw_output)
    if capped:
        return capped, is_write
    if not is_write:
        return "cut off at the token limit without an action; keep the next answer short", False
    label = f"`{target}`" if target else "the target file"
    return (
        f"LARGE-WRITE CUTOFF on {label}: full-file write exceeded the output token limit. "
        "Split deterministically NOW: (1) write a <=80-line core skeleton first, "
        "(2) add remaining sections in <=80-line chunks via `append_file`/`c_append` or surgical `replace`/`c_replace`, "
        "(3) run a quick test after each chunk."
    ), True


def _row_fields(row: object) -> tuple[str, dict, str, str]:
    if isinstance(row, dict):
        act = str(row.get("action") or "")
        res = str(row.get("result") or "")
        out = str(row.get("output") or "")
        args: dict = {}
        raw_call = row.get("call")
        if isinstance(raw_call, str) and raw_call.strip():
            try:
                parsed = json.loads(raw_call)
                args = parsed.get("call", {}).get("args", parsed) if isinstance(parsed, dict) else {}
            except Exception:
                args = {}
        elif isinstance(row.get("args"), dict):
            args = row["args"]
        return act, args if isinstance(args, dict) else {}, res, out
    return (
        str(getattr(row, "action", "") or ""),
        dict(getattr(row, "args", None) or {}),
        str(getattr(row, "result", "") or ""),
        str(getattr(row, "output", "") or ""),
    )


def _has_test_output(res: str) -> bool:
    return any(tok in res for tok in ("Automatic test check", "Test suite:", "Task goals:", "Earlier feature checks:", "Syntax check"))


def _is_exec_step(act: str, res: str) -> bool:
    head = res.lstrip()
    return act in _EXEC_ACTIONS or head.startswith("exit ") or _has_test_output(res)


_SURGICAL_ACTIONS = frozenset({"replace", "c_replace", "replace_lines", "append_file", "c_append"})


def detect_large_rewrite(step_rows: Sequence[object]) -> LargeRewriteSignal | None:
    """Deterministically detect large-rewrite failure patterns from recorded step rows."""
    cutoff_paths: list[str] = []
    cutoff_count = 0
    refused: dict[str, int] = {}
    consec_writes = 0
    max_untested = 0
    untested_paths: list[str] = []
    best_thrash_paths: list[str] = []

    for row in step_rows:
        act, args, res, out = _row_fields(row)
        path = str(args.get("path") or "").strip()
        if res.startswith("LARGE-WRITE CUTOFF") or (not act and detect_write_cutoff(out)[0]):
            cutoff_count += 1
            _, p_cut = detect_write_cutoff(out)
            if not p_cut and "`" in res:
                parts = res.split("`")
                p_cut = parts[1] if len(parts) >= 3 else ""
            if p_cut and p_cut not in cutoff_paths:
                cutoff_paths.append(p_cut)
        if act in _WRITE_ACTIONS and "Do NOT rewrite" in res:
            key = path or "<large file>"
            refused[key] = refused.get(key, 0) + 1
        if act in _WRITE_ACTIONS:
            if not res.startswith("nothing changed:"):
                consec_writes += 1
                if path and path not in untested_paths:
                    untested_paths.append(path)
                if consec_writes > max_untested:
                    max_untested = consec_writes
                    best_thrash_paths = list(untested_paths)
            if _has_test_output(res):
                consec_writes = 0
                untested_paths = []
        elif _is_exec_step(act, res) or act in _SURGICAL_ACTIONS:
            consec_writes = 0
            untested_paths = []

    if cutoff_count >= 1:
        return LargeRewriteSignal(
            "write_cutoff", tuple(cutoff_paths), cutoff_count,
            f"large-write token cutoff x{cutoff_count} on {', '.join(cutoff_paths) or 'target file'}",
        )
    hot_refused = [p for p, c in refused.items() if c >= 2]
    if hot_refused:
        total = sum(refused[p] for p in hot_refused)
        return LargeRewriteSignal(
            "large_rewrite_refused", tuple(hot_refused), total,
            f"repeated large-file overwrite refusal x{total} on {', '.join(hot_refused)}",
        )
    if max_untested >= 3:
        return LargeRewriteSignal(
            "write_thrash", tuple(best_thrash_paths), max_untested,
            f"{max_untested} consecutive full-file writes without running a test ({', '.join(best_thrash_paths[:4])})",
        )
    return None


def _split_passes(goal: str, signal: LargeRewriteSignal, target: str, map_block: str) -> list[tuple[str, str]]:
    if signal.kind == "large_rewrite_refused":
        return [
            (
                f"Surgical Core Fix ({target})",
                f"{goal}\n\n## Deterministic Split Pass 1/2 — Surgical Core Repair\n"
                f"Prior attempt tried to rewrite `{target}` monolithically ({signal.detail}). "
                f"Do NOT rewrite `{target}` in one call. Read the broken section(s) from the map below, "
                f"apply targeted surgical `replace`/`c_replace` fixes to the core logic, and run a minimal smoke test.{map_block}",
            ),
            (
                f"Remaining Sections & Full Verification ({target})",
                f"{goal}\n\n## Deterministic Split Pass 2/2 — Complete & Verify\n"
                f"Keep the working edits from Pass 1 in `{target}`. Fix any remaining failing sections surgically "
                f"via `replace`/`c_replace` (or `append_file`/`c_append` for new helpers), run full verification, and finish.{map_block}",
            ),
        ]
    if signal.kind == "write_thrash":
        return [
            (
                "Single Canonical Core + Immediate Test",
                f"{goal}\n\n## Deterministic Split Pass 1/2 — Single-File Core & Test\n"
                f"Prior attempt wrote {signal.count} full files in a row without testing ({signal.detail}). "
                f"Write ONE concise core implementation (<=120 lines) to `{target}` (NEVER create duplicate scripts) "
                f"and run a concrete verification test immediately after the first write.{map_block}",
            ),
            (
                "Iterative Surgical Refinement & Verification",
                f"{goal}\n\n## Deterministic Split Pass 2/2 — Refine One File Until Verified\n"
                f"Refine ONLY `{target}` using surgical `replace`/`c_replace` (or small <=80-line `append` chunks), "
                f"running a verification test after every 1-2 edits until all requirements pass.{map_block}",
            ),
        ]
    return [
        (
            f"Compact Core Skeleton ({target})",
            f"{goal}\n\n## Deterministic Split Pass 1/3 — Compact Core Skeleton\n"
            f"Prior attempt hit output-token cutoffs writing `{target}` monolithically ({signal.detail}). "
            f"Write ONLY a minimal runnable core skeleton (<=90 lines) to `{target}` and verify it parses/runs cleanly.{map_block}",
        ),
        (
            f"Chunked Feature Extension ({target})",
            f"{goal}\n\n## Deterministic Split Pass 2/3 — Chunked Extension\n"
            f"Extend `{target}` incrementally in <=80-line chunks using `append_file`/`c_append` or surgical "
            f"`replace`/`c_replace` (NEVER rewrite the whole file), running a test after every chunk.{map_block}",
        ),
        (
            f"End-to-End Verification & Edge Cases ({target})",
            f"{goal}\n\n## Deterministic Split Pass 3/3 — Verify & Polish\n"
            f"Run full end-to-end verification on `{target}`, fix remaining edge cases surgically via "
            f"`replace`/`c_replace`, and confirm all checks pass.{map_block}",
        ),
    ]


def build_deterministic_split(
    goal: str,
    signal: LargeRewriteSignal,
    *,
    write_roots: list[str] | None = None,
    accept_cmd: str = "true",
    file_maps: dict[str, str] | None = None,
    max_parts: int = 3,
) -> list[dict]:
    """Build a zero-LLM-cost 2-3 pass incremental split tailored to a `LargeRewriteSignal`."""
    roots = list(write_roots or ["."])
    target = signal.paths[0] if signal.paths else (roots[0] if roots else "target file")
    map_lines = [f"- `{p}` sections: {m}" for p, m in (file_maps or {}).items() if m]
    map_block = ("\n\n### Current Large-File Section Maps\n" + "\n".join(map_lines)) if map_lines else ""
    passes = _split_passes(goal, signal, target, map_block)
    selected = passes[: max(2, min(max_parts, len(passes)))]
    return [
        {
            "title": title,
            "goal": sub_goal,
            "write_roots": list(roots),
            "required_symbols": [],
            "accept_cmd": accept_cmd,
            "preserve_workspace": signal.kind == "large_rewrite_refused",
        }
        for title, sub_goal in selected
    ]


__all__ = [
    "LargeRewriteSignal",
    "build_deterministic_split",
    "cutoff_result_message",
    "detect_large_rewrite",
    "detect_write_cutoff",
    "file_section_map",
    "large_rewrite_refusal",
]
