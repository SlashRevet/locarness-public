"""R-250: D-080's bars, R-065's and R-227's time, D-102's 3/3 condition (bench/bars.py)."""
from bench.bars import common_items, median_seconds, set_bars, three_of_three


def _e(end="accepted", hidden=(5, 5), regr=(), s=10.0):
    return {"end_reason": end, "hidden_passed": hidden[0], "hidden_total": hidden[1], "regressions": list(regr), "seconds": s}


def test_bars_count_fully_right_and_time_takes_the_items_accepted_in_every_set():
    a = [{"E1": _e(s=10), "E2": _e(hidden=(4, 5), s=30)}, {"E1": _e(s=20), "E2": _e(regr=["x"], s=40)},
         {"E1": _e("blocked"), "E2": _e(s=50)}]
    b = [{"E1": _e(s=30), "E2": _e("blocked")}, {"E1": _e(s=30), "E2": _e("blocked")}, {"E1": _e(s=30), "E2": _e("blocked")}]
    bars = set_bars(a, {"E3": _e(), "E4": _e(hidden=(1, 2))})
    assert (bars.fully_right, bars.runs, bars.accepted_with_regression, bars.regression_right) == (3, 6, 1, 1), (
        "D-080: fully right is accepted, all hidden green and no regression; an accepted run with a regression counts apart")
    assert common_items(a, b) == ["E1"] and median_seconds(a, ["E1"]) == 15.0 and median_seconds(a + b, ["E1"]) == 30.0, (
        "R-065/R-227: the time over items accepted in every set, pooled by taking both sets' runs")
    assert three_of_three(a, b) == {"E1": True, "E2": False}
