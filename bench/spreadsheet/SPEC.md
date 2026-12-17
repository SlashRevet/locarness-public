# Project: `sheet`, a small spreadsheet engine

Conventions for every item:

- Python 3.12, **standard library only**. All code lives in the package `sheet/`.
- **All numbers are `decimal.Decimal`, never `float`.** Number literals become `Decimal(text)`.
- **Syntax errors are exceptions:** the tokenizer and the parser raise `sheet.errors.SheetSyntaxError`
  (a subclass of `ValueError`).
- **Evaluation errors are values, not exceptions** (from item E04 on): they are returned as
  `sheet.errors.ErrorValue` instances such as `#DIV/0!`.
- Tests use `unittest` and live in `tests/`. Do **not** modify existing tests.
- Run all tests with: `python3 -m unittest discover -s tests -t .`
