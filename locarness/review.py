"""REVIEW-1: one review step after the visible tests pass, before acceptance (D-038 C, D-039).

The model reviews its own diff against the task with a fixed checklist and answers in a fixed JSON
shape. Code decides what the answer means: any `critical` finding (or a `fix` verdict) sends the
run back to work with the findings as feedback; otherwise acceptance proceeds. This module holds
the checklist, the schema, the prompt, and that decision; experiment C measures whether it helps.
"""
from __future__ import annotations

CHECKLIST = """Review your change before it is accepted. Do not trust the code, including code that already existed:

1. For each rule the task states: where is it implemented (file and function), which test covers it,
   and which input would break it?
2. Which existing functions does your change rely on? Did you read or test each one, or only assume
   how it behaves?
3. Edge cases: invalid input, empty input, boundaries, and how errors propagate.
4. Did earlier behaviour stay the same (other tests, other callers)?

Report every problem you find as a finding. Severity: `critical` = a stated rule is not met or
something that worked before is broken; `high` = a likely bug in an edge case; `medium` = quality only.
Verdict `fix` if anything critical or high should be fixed now, else `accept`."""

SEVERITIES = ["critical", "high", "medium"]

SCHEMA = {
    "type": "object",
    "properties": {
        "rules_checked": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rule": {"type": "string"},
                    "implemented_in": {"type": "string"},
                    "covered_by": {"type": "string"},
                    "breaking_input": {"type": "string"},
                },
                "required": ["rule", "implemented_in", "covered_by", "breaking_input"],
                "additionalProperties": False,
            },
        },
        "existing_code_relied_on": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"function": {"type": "string"}, "checked": {"type": "boolean"}},
                "required": ["function", "checked"],
                "additionalProperties": False,
            },
        },
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": SEVERITIES},
                    "file": {"type": "string"},
                    "problem": {"type": "string"},
                    "fix": {"type": "string"},
                },
                "required": ["severity", "file", "problem", "fix"],
                "additionalProperties": False,
            },
        },
        "verdict": {"type": "string", "enum": ["accept", "fix"]},
    },
    "required": ["rules_checked", "existing_code_relied_on", "findings", "verdict"],
    "additionalProperties": False,
}


def prompt(task: str, diff: str, files: str) -> list[dict]:
    """Messages for the review step: the task, the change, the current files, the checklist."""
    user = f"# Task\n{task.strip()}\n\n# Your change\n{diff.strip() or '(no diff)'}\n\n# Current files\n{files}\n\n# Review\n{CHECKLIST}"
    return [
        {"role": "system", "content": "You are a strict code reviewer. Answer with one JSON object in the required shape."},
        {"role": "user", "content": user},
    ]


def validate(data: object) -> dict | str:
    """The review if its shape is right, else an error message (servers may ignore the schema)."""
    if not isinstance(data, dict):
        return "the review is not a JSON object"
    for key in ("rules_checked", "existing_code_relied_on", "findings"):
        if not isinstance(data.get(key), list):
            return f"missing list {key!r}"
    if data.get("verdict") not in ("accept", "fix"):
        return "verdict must be 'accept' or 'fix'"
    for f in data["findings"]:
        if not isinstance(f, dict) or f.get("severity") not in SEVERITIES:
            return "every finding needs a severity: critical, high, or medium"
    return data


def sends_back(review: dict) -> bool:
    """Code decides, not the model's tone: any critical finding or a `fix` verdict sends the run back."""
    return review["verdict"] == "fix" or any(f["severity"] == "critical" for f in review["findings"])


def feedback(review: dict) -> str:
    """The findings as a short result text for the next step."""
    lines = [f"[{f['severity']}] {f['file']}: {f['problem']} -> {f['fix']}" for f in review["findings"]]
    unchecked = [e["function"] for e in review["existing_code_relied_on"] if not e["checked"]]
    if unchecked:
        lines.append("Not checked, only assumed: " + ", ".join(unchecked) + ". Read or test them.")
    return "Review found problems; fix them, run the tests, then call done again:\n" + "\n".join(lines)
