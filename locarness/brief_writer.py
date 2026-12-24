"""D-205 (R-730…R-732): a second model writes the sentences of each slice's brief on the code-written cut.

Code keeps the cut (D-203): each slice's id, title, write roots, goals, `visible` name, the first line of its request and
its fact lines. One fresh call per slice writes only two blocks, REQUEST and BACKGROUND (one job per call); code
refuses a reply that does not fit; every call is a plan-mode step in a store. `merge` puts a brief into the
slice's record and `plan_file` writes the split as TOML for `bench/slices.py::load_slices`. Library only: no printing, no
paths of its own; the model is any `ChatModel` and is called without `schema` (FreeToken refuses `response_format`, R-601).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from pathlib import Path

from .llm import ChatModel, Completion
from .reply_forms import read_block, unfence
from .slicer import SliceSpec, Split
from .slicer_split import Record, background_text, limit_text, render_records, split_notes
from .store import Store
from .workspace import files_under, read_text

MAX_TOKENS = 1024
BLOCKS = ("REQUEST", "BACKGROUND")

SYSTEM = """You write work briefs for a smaller coding model. It will change the code later, one slice at a time; you do not write code. A program has already cut the task into slices and fixed, for each slice, the files it may change and the goals it must meet. You write the words for ONE slice.

Reply with exactly two blocks and nothing else:

REQUEST:
<<<
what this slice changes, in the task's own terms: only this slice's part, nothing that belongs to another slice
>>>
BACKGROUND:
<<<
what must stay as it is and why; what the code facts below mean for this change (for example why an obvious edit would not reach the place where the value is made); what the slice before or after this one does
>>>

Rules:
- The coder may change only this slice's files. Never tell it to change any other file, and never name another file in REQUEST.
- A function listed under "Kept contracts" keeps its parameters and what it returns. If the task seems to need more from it, say how to get that without changing it.
- Name only files and functions that appear below. Do not invent tests or files.
- No code blocks and no solution code. Plain sentences, at most 120 words per block."""

REPAIR = ("Your reply was refused:\n{reasons}\nReply again with exactly two blocks and nothing else: REQUEST:, a line `<<<`, "
          "the text, a line `>>>`; then BACKGROUND:, a line `<<<`, the text, a line `>>>`.")

PLAN_HEADER = """# {parent} cut by code (D-203, locarness/slicer.py): the files, the goals, the `visible` names, the first line of each `request`
# and the fact lines at the end of each `background` are code's. The `request` after its first line and the `background`
# before the fact lines were written by {model} (D-205, locarness/brief_writer.py), one fresh call per slice, each recorded.
{files_note}{limit}parent = "{parent}"
"""


@dataclass(frozen=True)
class Brief:
    request: str
    background: str


@dataclass(frozen=True)
class BriefResult:
    """What came of one slice: its brief (None when both replies were refused), the last reply's reasons, the calls made."""
    id: str
    brief: Brief | None
    reasons: tuple[str, ...]
    calls: int
    prompt_tokens: int
    completion_tokens: int
    seconds: float


# -- the prompt ---------------------------------------------------------------------------------------
def python_files(ws: Path, roots: list[str]) -> dict[str, str]:
    """`{relative path: text}` of every `.py` under the roots, sorted by path."""
    found = {p.relative_to(ws).as_posix(): text for p in files_under(ws, roots) if p.suffix == ".py" and (text := read_text(p)) is not None}
    return dict(sorted(found.items()))


def brief_messages(title: str, request: str, split: Split, target_id: str, code_files: dict[str, str]) -> list[dict]:
    """One system and one user message that ask for the brief of slice `target_id`; deterministic."""
    if target_id not in {s.id for s in split.slices}:
        raise ValueError(f"{target_id} is not a slice of {split.parent}")
    user = "\n\n".join([
        f"# The task: {title}\n{request.strip()}",
        "# The slices, in order\n" + "\n\n".join(_slice_block(s, s.id == target_id) for s in split.slices),
        "# The code\n" + "\n\n".join(f"## {path}\n```python\n{text.rstrip(chr(10))}\n```" for path, text in sorted(code_files.items())),
        f"# Write the brief for {target_id}",
    ])
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def _slice_block(s: SliceSpec, target: bool) -> str:
    files = ", ".join(f"`{r}`" for r in s.write_roots) or "none"
    goals = "\n".join(f"- {x}" for x in s.sentences if x)
    lines = [f"## {s.id}: {s.title}" + (" (write this one)" if target else ""), f"Files it may change: {files}",
             "Goals:" + (f"\n{goals}" if goals else " none")]
    if facts := background_text(s):
        lines.append(facts)
    return "\n".join(lines)


# -- the reader and the refusals ----------------------------------------------------------------------
def _label(line: str) -> tuple[str, str] | None:
    m = re.match(rf"^({'|'.join(BLOCKS)}):(.*)$", line, re.I)
    return (m.group(1).upper(), m.group(2)) if m else None


def read_brief(text: str) -> tuple[Brief | None, str | None]:
    """The two blocks of a reply, stripped, or the reason it does not read. One code fence around the reply is allowed, as
    the template form allows it (reply_forms); a block is `<<<` … `>>>` after its label."""
    lines = unfence(text)[0].split("\n")
    blocks: dict[str, str] = {}
    i = 0
    while i < len(lines):
        found = _label(lines[i])
        got = read_block(lines, i + 1, _label) if found and not found[1].strip() else None
        if found and got:
            blocks.setdefault(found[0], got[0].strip())
        i = got[1] if got else i + 1
    if missing := [b for b in BLOCKS if b not in blocks]:
        return None, "; ".join(f"no {b} block: write `{b}:`, then a line `<<<`, the text, and a line `>>>`" for b in missing)
    return Brief(blocks.get("REQUEST", ""), blocks.get("BACKGROUND", "")), None


# D-206 (ii): a REQUEST may name a workspace file outside the slice's write roots only in a sentence that says it stays.
STAYS_PHRASES = ("unchanged", "untouched", "stays as it is", "kept as is", "must not be modified", "must not change", "do not change",
                 "not yours to change")
_PATH = re.compile(r"(?<![\w./-])(?:[\w-]+/)+[\w-]+\.py(?![\w/-])")  # D-206 (i): folder/name.py, with or without backticks
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n")  # a `.` inside a file name is not followed by whitespace, so it ends nothing


def _project_paths(text: str) -> list[str]:
    """Every token of the form `folder/name.py` (one or more folders), in backticks or plain; one path counts once."""
    return list(dict.fromkeys(_PATH.findall(text)))


def says_it_stays(sentence: str) -> bool:
    """A sentence that says the file it names stays as it is: it contains one of `STAYS_PHRASES`, in any case."""
    return any(phrase in sentence.lower() for phrase in STAYS_PHRASES)


def _foreign_in_request(request: str, write_roots: tuple[str, ...], workspace: set[str]) -> list[str]:
    """The workspace files outside the slice's roots that a REQUEST sentence names without saying that they stay."""
    named = (p for s in _SENTENCE.split(request) if not says_it_stays(s) for p in _project_paths(s))
    return list(dict.fromkeys(p for p in named if p in workspace and p not in write_roots))


def refusals(brief: Brief, write_roots: tuple[str, ...], workspace: set[str]) -> list[str]:
    """The reasons a brief does not fit, empty when it does. (a) a block is empty; (b) a block names a file that is neither in
    the workspace nor one of the slice's own write roots (D-208); (c) REQUEST names a workspace file the slice may not change, in a sentence that does not say it stays.
    BACKGROUND may name any existing file."""
    texts = {"REQUEST": brief.request, "BACKGROUND": brief.background}
    out = [f"{name} is empty" for name, text in texts.items() if not text]
    for name, text in texts.items():
        out += [f"{name} names `{p}`, which is not a file of the project" for p in _project_paths(text)
                if p not in workspace and p not in write_roots]  # D-208 (R-751): a file the slice is to create is a file of the project
    out += [f"REQUEST names `{p}`, which this slice may not change; it may change only {', '.join(f'`{r}`' for r in write_roots)}. "
            "Name it only in a sentence that says it stays as it is (for example: unchanged)" for p in _foreign_in_request(brief.request, write_roots, workspace)]
    return out


# -- the merge ----------------------------------------------------------------------------------------
def merge(record: Record, brief: Brief) -> Record:
    """The record with the brief put in: code's first request line, then the model's REQUEST; the model's BACKGROUND, then
    code's fact lines unchanged. Everything else of the record stays."""
    head = record.request.split("\n", 1)[0]
    background = brief.background + (f"\n\n{record.background}" if record.background else "")
    return replace(record, request=f"{head}\n{brief.request}", background=background)


# -- the calls ----------------------------------------------------------------------------------------
def _ask_once(model: ChatModel, store: Store, messages: list[dict], write_roots: tuple[str, ...], workspace: set[str],
              max_tokens: int = MAX_TOKENS) -> tuple[Completion, Brief | None, list[str]]:
    """One call, read, checked and recorded as a plan-mode step; a refusal's reasons go in the step's result."""
    c = model.complete(messages, max_tokens=max_tokens, temperature=0)
    brief, unreadable = read_brief(c.text)
    reasons = [unreadable] if brief is None else refusals(brief, write_roots, workspace)
    step = store.add_step(mode="plan", action="brief", prompt=json.dumps(messages, ensure_ascii=False), output=c.text, reasoning=c.reasoning,
                          valid=not reasons, prompt_tokens=c.prompt_tokens, completion_tokens=c.completion_tokens, seconds=c.seconds)
    if reasons:
        store.set_step_result(step, "; ".join(reasons))
    return c, brief, reasons


def write_brief(model: ChatModel, store: Store, slice_id: str, messages: list[dict], write_roots: tuple[str, ...], workspace: set[str],
                max_tokens: int = MAX_TOKENS) -> BriefResult:
    """One slice's brief: a call, and when it is refused ONE repair turn (the reply back as an assistant message, then the
    reasons); a second refusal leaves the slice without a brief."""
    first, brief, reasons = _ask_once(model, store, messages, write_roots, workspace, max_tokens)
    replies = [first]
    if reasons:
        repair = REPAIR.format(reasons="\n".join(f"- {r}" for r in reasons))
        second, brief, reasons = _ask_once(model, store, [*messages, {"role": "assistant", "content": first.text}, {"role": "user", "content": repair}],
                                          write_roots, workspace, max_tokens)
        replies.append(second)
    return BriefResult(slice_id, None if reasons else brief, tuple(reasons), len(replies), sum(r.prompt_tokens for r in replies),
                       sum(r.completion_tokens for r in replies), round(sum(r.seconds for r in replies), 3))


def write_briefs(model: ChatModel, store: Store, title: str, request: str, split: Split, code_files: dict[str, str], workspace: set[str],
                 max_tokens: int = MAX_TOKENS) -> list[BriefResult]:
    """Every slice in order, one fresh conversation each, each reply capped at `max_tokens`. Whether the model thinks is the
    client's setting (`OpenAICompatModel(thinking=...)`), not an argument of the call."""
    return [write_brief(model, store, s.id, brief_messages(title, request, split, s.id, code_files), s.write_roots, workspace, max_tokens)
            for s in split.slices]


# -- the plan file ------------------------------------------------------------------------------------
def plan_file(parent: str, model_name: str, records: list[Record], results: list[BriefResult], files_note: str = "") -> str | None:
    """The split with the briefs put in, as TOML text; None when any slice has no brief (no file is written then). `files_note`
    (comment lines) says that a model named the files and which roots changed (D-208)."""
    by_id = {r.id: r.brief for r in results}
    if [r.id for r in records] != [r.id for r in results]:
        raise ValueError(f"the results {[r.id for r in results]} are not the records {[r.id for r in records]}")
    if any(b is None for b in by_id.values()):
        return None
    visible = {r.id: r.visible for r in records}
    header = PLAN_HEADER.format(parent=parent, model=model_name, files_note=files_note, limit=limit_text(visible))
    return render_records(header, [merge(r, by_id[r.id]) for r in records], split_notes(visible))


def plan_target(splits: Path, name: str) -> Path:
    """D-211: the file a plan is written to, `<splits>/<name>.toml`. A split file that exists is never overwritten (the plan files of
    measured sets are inputs that must not change): FileExistsError, naming the file, before any call is made."""
    if Path(name).name != name or not name:
        raise ValueError(f"{name!r} is not a split name: a file name without a folder")
    path = splits / f"{name}.toml"
    if path.exists():
        raise FileExistsError(f"{path.name} already exists: a split file is never overwritten; give the plan another --name")
    return path


__all__ = ["Brief", "BriefResult", "brief_messages", "merge", "plan_file", "plan_target", "python_files", "read_brief", "refusals", "write_brief", "write_briefs"]
