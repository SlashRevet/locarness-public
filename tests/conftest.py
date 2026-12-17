"""D-214: the public tree has no hidden tests (`bench/spreadsheet/tests_hidden/` is never exported). A test marked `needs_hidden_tests` runs here,
where they exist, and is skipped there, with the reason."""
from pathlib import Path

import pytest

HIDDEN = Path(__file__).resolve().parents[1] / "bench" / "spreadsheet" / "tests_hidden"
REASON = "needs the benchmark's hidden tests, which are not part of this repository (D-214)"


def pytest_configure(config):
    config.addinivalue_line("markers", "needs_hidden_tests: scored against the hidden tests; skipped where bench/spreadsheet/tests_hidden/ is absent")


def pytest_collection_modifyitems(config, items):
    if HIDDEN.is_dir():
        return
    skip = pytest.mark.skip(reason=REASON)
    for item in items:
        if "needs_hidden_tests" in item.keywords:
            item.add_marker(skip)
