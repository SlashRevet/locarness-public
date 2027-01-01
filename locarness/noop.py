"""NOOP-1 (D-054) with D-099 (R-099, R-116, R-118): an edit that would change nothing is not applied and is answered.

The study (EXPERIMENTS.md, R-099): the model copies `old` exactly and states the change in its note, but the change is not
in `new`; the old answer named neither, and the same call followed it in 20 of 48 episodes. The answer now puts the
model's own note beside the unchanged text (where it sits), says what a `replace` cannot do (move code), and names an
exact resend; D-100: a no-op on text the run's own last edit wrote is answered with that step, both notes and
the line the tests gave after it, the two possibilities as conditionals (R-128: facts only, code cannot tell which). Each kind carries a code for counting (R-083: the store, never the prompt). LOOP-5 keys a step answered
here on its call alone (`is_noop`), so the varying answer does not hide a repeat (R-118).
"""
from __future__ import annotations

from .editcheck import LANDED, Finding, apply_edit

PREFIX = "nothing changed"  # how every answer here begins; LOOP-5 and the offline studies read it
REPLACE = "NOOP-REPLACE"
WRITE = "NOOP-WRITE"
RESEND = "NOOP-RESEND"
OWN = "NOOP-OWN"
NOTE_CHARS = 200


def is_noop(result: str) -> bool:
    """The result of a step this module answered."""
    return result.startswith(PREFIX)


def noop_answer(name: str, args: dict, before: str | None, note: str) -> Finding | None:
    """The answer to an edit that would change nothing (`before`: the file's text, None if it does not exist), or None
    when the edit changes something. The empty append keeps its short answer and no code."""
    if name == "replace" and args["old"] == args["new"]:
        return Finding(REPLACE, f"{PREFIX}: `new` is the same text as `old` ({_where(args['old'], before, args['path'])})."
                                f"{_said(note)} Put the changed lines into `new`. A `replace` changes text where it is; to move "
                                f"code, `old` must reach from where the code is to where it goes, or write the whole file.")
    if name == "replace_lines" and before is not None:
        after, _ = apply_edit(name, args, before)
        if after is not None and after == before:
            return Finding(REPLACE, f"{PREFIX}: lines {args['start_line']}-{args['end_line']} of {args['path']} already match `new`.{_said(note)}")
    if name == "write_file" and before is not None and before == args["content"]:
        lines = len(before.splitlines())
        missing = " If that change is still missing, it is not in `content` either." if note.strip() else ""
        return Finding(WRITE, f"{PREFIX}: {args['path']} already has exactly this content ({lines} lines).{_said(note, '')}{missing}")
    if name == "append_file" and not args["content"]:
        return Finding("", f"{PREFIX}: the text to append is empty.")
    return None


def own_resend(name: str, args: dict, steps: list) -> object | None:
    """D-100: the run's last landed edit of the same file (a `StepView`) when this no-op re-sends the text it wrote: its
    `new` or `content` equals, contains or is inside the no-op's `old` or `content` (43 of 51 episodes, EXPERIMENTS.md)."""
    if name not in ("replace", "write_file"):
        return None
    sent = args.get("old", args.get("content", ""))
    prior = next((s for s in reversed(steps) if s.action in ("replace", "write_file", "append_file")
                  and s.args.get("path") == args.get("path") and s.result.startswith(LANDED)), None)
    wrote = prior.args.get("new", prior.args.get("content", "")) if prior else ""
    return prior if wrote and sent and (wrote in sent or sent in wrote) else None


def own_answer(prior, check, note_now: str = "") -> Finding:
    """D-100 (R-128): facts only, like GameCodebase's `just_met` line. Code knows that step K wrote this text, both notes and
    what the tests said after K (`check`: the history's latest check since K, None if none ran); it does not know whether
    the model re-sends K's change or means a new one (20 of 53 overlaps carry a different note), so both are said."""
    then, now = _quote(prior.note), _quote(note_now)
    head = (f"{PREFIX}: `new` is the same as `old`. This text is what step {prior.n} wrote"
            f"{f' (its note then: {then})' if then else ''}.{f' Your note now: {now}.' if now else ''}")
    if check is None:
        tests = "; no test has run since, so run the tests to see what still fails"
    elif check.green:
        tests = f", and the tests after it (step {check.step}) passed"
    else:
        first = check.lines[0].removeprefix("- ") if check.lines else "they failed"
        tests = f", and the tests after it (step {check.step}) said: {first}"
    return Finding(OWN, f"{head} If that is the change step {prior.n} made, it is already in the file{tests}. If it is a "
                        "new change, it is not in `new` yet: put the changed lines into `new`.")


def _quote(note: str) -> str:
    """A note quoted for the answer, whitespace folded, cut at NOTE_CHARS; "" for none."""
    note = " ".join(note.split())
    return f'"{note[:NOTE_CHARS]}{"…" if len(note) > NOTE_CHARS else ""}"' if note else ""


def resend_line(step: int) -> Finding:
    """An exact resend of an earlier no-op call (R-118: the step it repeats, the episode's first)."""
    return Finding(RESEND, f"This is the same call as step {step}.")


def _where(old: str, before: str | None, path: str) -> str:
    """`old`'s size and place: "<n> lines from line <L> of <path>: `<first line>`"; the line only when `old` is in the file."""
    lines = old.splitlines() or [""]
    first = next((ln.strip() for ln in lines if ln.strip()), "")[:80]
    at = f" from line {before[:before.index(old)].count(chr(10)) + 1}" if before and old and old in before else ""
    return f"{len(lines)} line{'s' if len(lines) != 1 else ''}{at} of {path}: `{first}`"


def _said(note: str, gap: str = " None of that is in `new`.") -> str:
    """The model's own note quoted back; nothing when it wrote none."""
    note = " ".join(note.split())
    if not note:
        return ""
    return f' Your note says: "{note[:NOTE_CHARS]}{"…" if len(note) > NOTE_CHARS else ""}".{gap}'


__all__ = ["OWN", "PREFIX", "REPLACE", "RESEND", "WRITE", "is_noop", "noop_answer", "own_answer", "own_resend", "resend_line"]
