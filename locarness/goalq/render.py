"""D-217 part 2, the join: one question file in, the proof file and its sentences out.

`render(qf, style)` refuses a file whose `check` finds a problem, then writes the test file of the language's style and the sentence of each
goal's kind, in the file's order. The file is one a proof reader takes as it is (`proofs.goals_of`); the sentences are what the owner confirms.
"""
from __future__ import annotations

from dataclasses import dataclass

from .kinds import KINDS
from .question import QuestionFile, check
from .styles import Tag, TestStyle


@dataclass(frozen=True)
class Rendered:
    text: str  # the proof file
    sentences: dict[str, str]  # test name -> the sentence above (Rust) or inside (Python) it
    exempt: tuple[str, ...]  # the tests of kinds that need not be red on the start state (keeps)
    tags: tuple[Tag | None, ...] = ()  # per line of the file (0-based): the goal and field it came from, None for a line of the file's own (head, blank, class)


def render(qf: QuestionFile, style: TestStyle) -> Rendered:
    problems = check(qf)
    if problems:
        raise ValueError("the question file cannot be rendered: " + "; ".join(problems))
    sentences = {q.test_name: KINDS[q.kind].sentence(q) for q in qf.questions}
    tests = [style.test(q, sentences[q.test_name]) for q in qf.questions]
    exempt = tuple(q.test_name for q in qf.questions if not KINDS[q.kind].red_on_start)
    text = style.file(qf, tests)
    return Rendered(text, sentences, exempt, _tags(text, qf, style, sentences))


def _tags(text: str, qf: QuestionFile, style: TestStyle, sentences: dict[str, str]) -> tuple[Tag | None, ...]:
    """The tag of every line of the file: each goal's lines by where its test stands in the file, each `use` line by its place in the head."""
    tags: list[Tag | None] = [None] * (text.count("\n") + 1)
    lines = text.split("\n")
    for i, entry in enumerate(qf.uses):
        want = style.use_line(entry)
        at = next((n for n, l in enumerate(lines) if l == want and tags[n] is None), None)
        if at is not None:
            tags[at] = Tag("", f"uses[{i}]")
    cursor = 0
    for q in qf.questions:
        tagged = style.lines(q, sentences[q.test_name])
        pad = " " * style.col_shift  # the file indents every test by the language's class body
        first = next(n for n in range(cursor, len(lines)) if lines[n] == pad + tagged[0][1])
        for n, (tag, line) in enumerate(tagged):
            shifted = tuple((a + style.col_shift, b + style.col_shift, name) for a, b, name in tag.parts)
            tags[first + n] = Tag(tag.goal, tag.field, shifted)
        cursor = first + len(tagged)
    return tuple(tags)


def render_for(qf: QuestionFile, lang) -> Rendered:
    """`render` in a language of `lang.Language` (its `test_style`)."""
    return render(qf, lang.test_style)


__all__ = ["Rendered", "render", "render_for"]
