"""D-217, the fill step's conventions: how a goal's fields are written for each language, one text per language (the style's own shape).

The text says what the renderer does with each field, so the model writes values that fit: the same rules `styles.py` follows. It names the two groups once
(R-880): the **code** of the language (`uses`, `steps`, `call`, an expectation's `actual` and `equals`), written exactly as the test has it, and the **words**
(`given`, `say`, `msg`), text for a person that the renderer writes as text. A project's own conventions (its test layout, its error type) are the caller's and
follow this text.
"""
from __future__ import annotations

GROUPS = ("Code of the language, written exactly as the test has it: `uses`, `steps`, `call`, and `actual` and `equals` of each expectation. "
          "Words for a person, never code: `given`, `say` and `msg` (the renderer writes them as text; no quotes, no braces, no format string).")

RUST = """\
Each goal becomes a `#[test]` function in one integration test file of the library crate, which is imported by its crate name (`rust_project::…`).
- `uses`: import paths without `use` and `;`, one per entry, e.g. `rust_project::domain::issue::{Issue, Severity}`; use the full paths the types are shown under.
- `steps`: Rust statements without the closing `;` (a `for` or `if` block is written whole), in order, before `call`; a goal builds what it needs here (there are no shared constants).
- `call`: one expression; the test binds it as `let result = <call>;`.
- `expect`: each entry is `actual` and `equals`, written as `assert_eq!(actual, equals)`; a condition is `actual: <the condition>` with `equals: true`; `msg` says in words what a failure means.
- No `unwrap` on a value the request does not promise; an `expect("…")` message says what was meant."""

PYTHON = """\
Each goal becomes a `unittest` method in one `unittest.TestCase`; the module under test is imported by `uses`.
- `uses`: complete import lines (`import calc`, `from calc import add`).
- `steps`: Python statements, one per entry, in order, before `call`; a goal builds what it needs here (there are no shared constants).
- `call`: one expression; the test binds it as `result = <call>`.
- `expect`: each entry is `actual` and `equals`, written as `self.assertEqual(actual, equals)`; a condition is `actual: <the condition>` with `equals: True`; `msg` says in words what a failure means."""

BY_LANGUAGE = {"rust": RUST, "python": PYTHON}


def conventions(language: str, project: str = "") -> str:
    """The two groups of fields, the language's text, then the project's own conventions when the caller has them."""
    base = GROUPS + "\n" + BY_LANGUAGE[language]
    return base + (f"\nThe project's own:\n{project.strip()}" if project.strip() else "")


__all__ = ["BY_LANGUAGE", "GROUPS", "PYTHON", "RUST", "conventions"]
