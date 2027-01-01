"""Backlog #34.1 Arm B ("Labeled Showcase"): reversible descriptive tool & argument aliasing.

When `RunConfig.descriptive_tools = True` (default False), exposes self-evident tool and argument
names to the JSON Schema grammar and system prompt while translating validated calls back to
canonical internal action/arg names before execution (`RunActions`, `FileView`, `hooks`, `store.db`).
"""
from __future__ import annotations

from .actions import Action

# canonical_name -> (display_name, display_description, {canonical_arg: display_arg})
_SPECS: dict[str, tuple[str, str, dict[str, str]]] = {
    "read_file": (
        "read_unshown_file",
        "open a workspace file NOT already shown under Current files",
        {"path": "file_path"},
    ),
    "read_part": (
        "read_file_section",
        "read a line range like `12-40` or one function/class by name from a workspace file",
        {"path": "file_path", "part": "line_range_or_symbol"},
    ),
    "replace": (
        "edit_file_replace",
        "replace one exact existing text block (`exact_old_text`, occurring once) in a writable file with `replacement_text`",
        {"path": "file_path", "old": "exact_old_text", "new": "replacement_text"},
    ),
    "write_file": (
        "write_full_file",
        "create a brand-new writable file with `full_content` (to modify an existing file, prefer `edit_file_replace`)",
        {"path": "file_path", "content": "full_content"},
    ),
    "append_file": (
        "append_to_file",
        "append `text_to_append` to the end of a writable file (creates it if missing)",
        {"path": "file_path", "content": "text_to_append"},
    ),
    "replace_lines": (
        "edit_file_line_range",
        "replace lines `start_line..end_line` (1-based, inclusive) in a writable file with `replacement_text`",
        {"path": "file_path", "start_line": "start_line", "end_line": "end_line", "new": "replacement_text"},
    ),
    "find_symbol": (
        "find_definition_and_callers",
        "look up where a function/class (`symbol_name`) is defined plus its 1-hop callers/callees; pass `directory` like `sheet` or `.`",
        {"name": "symbol_name", "scope": "directory"},
    ),
    "grep": (
        "search_code_text",
        "search workspace files for an exact text substring `query`; pass `directory` like `sheet` or `.` (up to 15 hits)",
        {"pattern": "query", "path": "directory"},
    ),
    "read_ref": (
        "lookup_reference_manual",
        "look up a section in the read-only reference manuals by heading or keyword",
        {"query": "topic_or_pattern_id"},
    ),
    "run_tests": (
        "run_test_suite",
        "run the test suite and task goal checks and show the result",
        {},
    ),
    "done": (
        "submit_solution",
        "submit the finished solution; runs all acceptance and task goal checks (if any fail you continue)",
        {"summary": "summary"},
    ),
    "to_plan": (
        "escalate_to_planner",
        "stop and hand the task back to planning when blocked or conflicting with a binding decision",
        {"reason": "reason"},
    ),
}

_REV_NAME: dict[str, str] = {disp: canon for canon, (disp, _, _) in _SPECS.items()}
_REV_ARGS: dict[str, dict[str, str]] = {
    disp: {d_arg: c_arg for c_arg, d_arg in amap.items()}
    for _, (disp, _, amap) in _SPECS.items()
}


def apply_tool_labels(actions: list[Action], enabled: bool) -> list[Action]:
    """Map canonical `Action` definitions to descriptive display names/args when `enabled=True`."""
    if not enabled:
        return actions
    out: list[Action] = []
    for a in actions:
        spec = _SPECS.get(a.name)
        if spec is None:
            out.append(a)
            continue
        disp_name, disp_desc, arg_map = spec
        new_args = {arg_map.get(k, k): t for k, t in a.args.items()}
        out.append(Action(disp_name, disp_desc, new_args))
    return out


def to_canonical_step(checked: tuple[str, dict, str] | str, enabled: bool) -> tuple[str, dict, str] | str:
    """Translate a validated `(display_name, display_args, note)` back to canonical names/args."""
    if not enabled or isinstance(checked, str):
        return checked
    name, args, note = checked
    canon = _REV_NAME.get(name, name)
    rev_map = _REV_ARGS.get(name)
    if not rev_map:
        return canon, args, note
    return canon, {rev_map.get(k, k): v for k, v in args.items()}, note


def label_for(canonical_name: str, enabled: bool) -> str:
    """Return the model-facing tool name for `canonical_name` when `enabled=True`."""
    if not enabled:
        return canonical_name
    spec = _SPECS.get(canonical_name)
    return spec[0] if spec else canonical_name


def to_display_call(action: str, args: dict, enabled: bool) -> tuple[str, dict]:
    """Render a canonical step `(action, args)` using descriptive names for `# Steps so far` consistency."""
    if not enabled or not action:
        return action, args
    spec = _SPECS.get(action)
    if spec is None:
        return action, args
    disp_name, _, arg_map = spec
    return disp_name, {arg_map.get(k, k): v for k, v in args.items()}
