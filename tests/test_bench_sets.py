"""The two item sets (D-058): every item is in exactly one; probe items name what they probe."""
import pytest

from bench.kit import Project
from bench.runner import select_items

# Pinned so a set changes only on purpose (with a reason in docs/DECISIONS.md), never by an edit slip.
REGRESSION = ["E01", "E02", "E03", "E04", "E05", "E07", "E10", "E12", "E14", "E17", "E18", "E20"]
PROBE = ["E06", "E08", "E09", "E11", "E13", "E15", "E16", "E19"]


def test_every_item_is_in_one_set_and_probes_say_what_they_probe():
    project = Project()
    assert [i.id for i in project.items if i.set == "regression"] == REGRESSION
    assert [i.id for i in project.items if i.set == "probe"] == PROBE
    assert all(i.probes for i in project.items if i.set == "probe")
    assert not any(i.probes for i in project.items if i.set == "regression")


def test_selection_precedence():
    project = Project()
    assert [i.id for i in select_items(project, "E06,E01", "probe", ["E02"])] == ["E06", "E01"]
    assert [i.id for i in select_items(project, "", "probe", ["E02"])] == PROBE
    assert [i.id for i in select_items(project, "", "", ["E02"])] == ["E02"]
    assert len(select_items(project)) == 20
    with pytest.raises(ValueError):
        select_items(project, "", "nope")
