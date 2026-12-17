"""D-208 (R-746, R-749…R-751): the planner names each slice's files before the briefs are written.

One thinking-on call per item on the code-written cut (D-203, D-207 C1) names, per slice, the files that must change or be
created; code turns the names into write roots by the rule that was measured (EXPERIMENTS `pl-name-files`). A reply with no block
for some slice is asked once more (fresh, the wider cap), and a slice still without a block keeps code's roots. The model object
is passed in (the script builds it with thinking on); both calls are plan-mode `files` steps with their reasoning. Library only.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .contracts import public_signatures
from .llm import ChatModel, Completion
from .slicer import SliceSpec, Split
from .store import Store

FIRST_TOKENS = 8192
SECOND_TOKENS = 16384

SYSTEM = """You plan work for a smaller coding model. It will change the code later, one slice at a time; you do not write code. A program has cut the task into slices and worked out, from the names each slice's goals call, which files the slice may change. That list can be wrong in both directions: a goal may call an entry point while the change belongs in a file behind it, the task may need a file that does not exist yet, and a listed file may need no change at all.

For every slice, name the files that must be changed or created so that the slice's goals pass. Name a listed file only if it really must change. Name no file that needs no change.

Reply with one block per slice, in the slices' order, and nothing else:

FILES <slice id>:
<<<
one file path per line, like sheet/name.py
>>>"""

_NAME = re.compile(r"(?<![\w./-])(?:[\w-]+/)+[\w-]+\.\w+(?![\w/-])")  # folder/name.ext: a `.py` one is the measured reader's; others are read to be refused


@dataclass(frozen=True)
class SliceFiles:
    """What came of one slice: code's roots, the planner's names (None: no block), the names refused with their reasons, whether
    the second call was made, and the final roots."""
    id: str
    code_roots: tuple[str, ...]
    named: tuple[str, ...] | None
    refused: tuple[tuple[str, str], ...]
    second_call: bool
    final: tuple[str, ...]


def files_messages(title: str, request: str, split: Split, code_files: dict[str, str]) -> list[dict]:
    """The system and the user message of the files call: the request, the slices in order with the files code listed and the goals'
    sentences, every code file whole, and the slice ids to answer for."""
    slices = "\n\n".join(f"## {s.id}\nFiles the program listed: {', '.join(sorted(s.write_roots)) or 'none'}\nGoals:\n" + "\n".join(f"- {g}" for g in s.sentences if g)
                         for s in split.slices)
    code = "\n\n".join(f"## {path}\n```python\n{text.rstrip(chr(10))}\n```" for path, text in code_files.items())
    user = (f"# The task: {title}\n{request.strip()}\n\n# The slices, in order\n{slices}\n\n# The code as it is now\n{code}\n\n"
            f"# Name the files for: {', '.join(s.id for s in split.slices)}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def read_files(reply: str, slice_id: str) -> list[str] | None:
    """The file names of the slice's `FILES <id>:` block (between `<<<` and `>>>`, tokens of the form folder/name.ext, each once, in
    order), or None when the reply has no block for it."""
    m = re.search(rf"FILES\s+{re.escape(slice_id)}\s*:\s*\n?\s*<<<\n?(.*?)\n?\s*>>>", reply, re.S | re.I)
    return None if m is None else list(dict.fromkeys(_NAME.findall(m.group(1))))


def arity_files(code_files: dict[str, str]) -> set[str]:
    """The code files holding a public function whose return arity is stated: a contract the planner may not bring into a slice."""
    return {path for path, text in code_files.items() if any(s.arity for s in public_signatures(text).values())}


def judge_names(names: list[str], code_roots: list[str], arity: set[str]) -> tuple[list[str], list[tuple[str, str]]]:
    """(the valid names, the refused ones with the reason). Valid: under a code root, ending in `.py`, existing or new, and no file
    with an arity contract."""
    valid, refused = [], []
    for name in names:
        if not any(name.startswith(r.rstrip("/") + "/") for r in code_roots):
            refused.append((name, f"outside the code roots {code_roots}"))
        elif not name.endswith(".py"):
            refused.append((name, "not a .py file"))
        elif name in arity:
            refused.append((name, "holds a public function with a stated return arity: a contract"))
        else:
            valid.append(name)
    return valid, refused


def final_roots(spec: SliceSpec, valid: list[str]) -> tuple[str, ...]:
    """A slice with a change signal keeps code's roots and adds the valid names; one without takes the valid names, or keeps
    code's when none is valid (or there is no block)."""
    return tuple(sorted(set(spec.write_roots) | set(valid) if spec.signal else set(valid) or set(spec.write_roots)))


def decide(split: Split, blocks: dict[str, list[str] | None], code_roots: list[str], arity: set[str], second: bool) -> list[SliceFiles]:
    """Per slice, in order: the judged names and the final roots, from the blocks that were read (None: no block)."""
    out = []
    for s in split.slices:
        got = blocks.get(s.id)
        valid, refused = judge_names(got or [], code_roots, arity)
        out.append(SliceFiles(s.id, s.write_roots, None if got is None else tuple(got), tuple(refused), second, final_roots(s, valid)))
    return out


def _call(model: ChatModel, store: Store, messages: list[dict], max_tokens: int, ids: list[str]) -> Completion:
    """One call, recorded as a plan-mode `files` step with the completion's reasoning; the result names the slices with no block."""
    c = model.complete(messages, max_tokens=max_tokens, temperature=0)
    open_ids = [i for i in ids if read_files(c.text, i) is None]
    step = store.add_step(mode="plan", action="files", prompt=json.dumps(messages, ensure_ascii=False), output=c.text, reasoning=c.reasoning,
                          valid=not open_ids, prompt_tokens=c.prompt_tokens, completion_tokens=c.completion_tokens, seconds=c.seconds)
    if open_ids:
        store.set_step_result(step, "no block for: " + ", ".join(open_ids))
    return c


def name_files(model: ChatModel, store: Store, title: str, request: str, split: Split, code_files: dict[str, str], code_roots: list[str]) -> list[SliceFiles]:
    """The files call, and when the reply has no block for some slice ONE more, fresh (the same messages, nothing of the first
    reply) at the wider cap; its blocks serve only the slices the first left open. A slice still without a block keeps code's roots."""
    messages, ids = files_messages(title, request, split, code_files), [s.id for s in split.slices]
    first = _call(model, store, messages, FIRST_TOKENS, ids)
    blocks = {i: read_files(first.text, i) for i in ids}
    second = any(b is None for b in blocks.values())
    if second:
        again = _call(model, store, messages, SECOND_TOKENS, ids)
        blocks = {i: blocks[i] if blocks[i] is not None else read_files(again.text, i) for i in ids}
    return decide(split, blocks, code_roots, arity_files(code_files), second)


def roots_note(model_name: str, results: list[SliceFiles]) -> str:
    """The plan file's header lines for a split whose files a model named: who named them, and which slices' roots changed."""
    changed = [f"{r.id}: {', '.join(r.code_roots) or 'none'} -> {', '.join(r.final) or 'none'}" for r in results if r.final != r.code_roots]
    return (f"# The slices' write roots were named by {model_name} (D-208, locarness/slice_files.py) and judged by code; the kept contracts and path lines follow them.\n"
            + ("# Roots changed: " + "; ".join(changed) + "\n" if changed else "# Roots changed: none (code's roots stood).\n"))


__all__ = ["FIRST_TOKENS", "SECOND_TOKENS", "SYSTEM", "SliceFiles", "arity_files", "decide", "files_messages", "final_roots", "judge_names", "name_files", "read_files", "roots_note"]
