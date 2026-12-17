"""R-249: the scratchpad check, adopted from GameCodebase's wiring_check (P1.39 (2))."""
from locarness.scratchpad import candidates, summary


def test_unpromoted_unmarked_scripts_are_named_and_a_marker_counts_only_in_the_header(tmp_path):
    checkout, scratch = tmp_path / "repo", tmp_path / "scratch"
    (checkout / "spikes").mkdir(parents=True)
    (checkout / "spikes" / "promoted.py").write_text("x = 1\n")
    pad = scratch / "session-1" / "scratchpad"
    pad.mkdir(parents=True)
    body = "".join(f"x{i} = {i}\n" for i in range(25))
    (pad / "keep.py").write_text(body)
    (pad / "promoted.py").write_text(body)
    (pad / "marked.py").write_text("# throwaway: a one-off count\n" + body)
    (pad / "mentions.py").write_text(body + "y = 0  # throwaway, written below the header: it does not count\n")
    (pad / "short.py").write_text("x = 1\n")
    got = [p.name for p, _ in candidates(checkout, scratch)]
    assert got == ["keep.py", "mentions.py"], (
        "R-249: unpromoted, unmarked, non-trivial scripts are named; a marker counts only in the header")
    assert summary([]).endswith("none") and "keep.py (25 lines)" in summary(candidates(checkout, scratch))
