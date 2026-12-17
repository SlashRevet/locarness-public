"""D-210 (R-775): the template form's step reader takes three marker slips that have one reading, and refuses the rest."""
from locarness.actions import validate
from locarness.fileview import READ_PART
from locarness.reply_forms import known_label, read_labelled
from locarness.run_types import ACTIONS

ACTS = [*ACTIONS, READ_PART]
LABEL = known_label(ACTS)
HEAD = "NOTE: n\nACTION: replace\n"


def read(reply):
    """(the step's args, clean, whether the loop's own validate accepts the step)."""
    step, clean = read_labelled(reply, ACTS, LABEL)
    return (step["call"]["args"] if step else {}), clean, step is not None and not isinstance(validate(step, ACTS), str)


def test_t1_a_block_without_its_opening_marker_starts_at_the_line_after_its_label_and_is_not_clean():
    args, clean, ok = read(HEAD + "PATH:\nsheet/a.py\n>>>\nOLD:\n<<<\nx = 1\n>>>\nNEW:\n<<<\ny = 2\n>>>")
    assert args == {"path": "sheet/a.py", "old": "x = 1", "new": "y = 2"} and ok, "TOLERANT-t1: a block with no `<<<` starts at the first line that is no label"
    assert clean is False, "TOLERANT-clean: a reply read through a tolerance is not clean"
    args, _, _ = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\nx = 1\ny = 1\n>>>\nNEW:\n<<<\nz\n>>>")
    assert args["old"] == "x = 1\ny = 1", "TOLERANT-t1: the block's text runs to its closer, whole"
    assert read(HEAD + "PATH:\nOLD:\n<<<\nx\n>>>\nNEW:\n<<<\ny\n>>>")[0].get("path") is None, "TOLERANT-t1: a label directly followed by a label has no block"


def test_t2_a_block_closed_with_the_opening_marker_ends_there_under_the_condition_the_closing_marker_has():
    args, clean, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx = 1\n<<<\nNEW:\n<<<\ny = 2\n>>>")
    assert args == {"path": "a.py", "old": "x = 1", "new": "y = 2"} and ok and clean is False, "TOLERANT-t2: a `<<<` line after the first line closes the block"
    args, _, _ = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\na\n<<<\nb\n>>>\nNEW:\n<<<\ny\n>>>")
    assert args["old"] == "a\n<<<\nb", "TOLERANT-t2-condition: a `<<<` followed by something that is not a label stays text, as `>>>` does (R-656)"


def test_t3_a_block_with_no_marker_ends_at_a_label_in_capitals_alone_and_only_there():
    args, clean, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\nfoo\nNEW:\nbar\n>>>")
    assert args == {"path": "a.py", "old": "foo", "new": "bar"} and ok and clean is False, "TOLERANT-t3: `NEW:` in capitals ends the block that had no marker"
    args, _, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\nfoo\nnew:\nbar\n>>>")
    assert args["old"] == "foo\nnew:\nbar" and "new" not in args and not ok, (
        "TOLERANT-t3-caps: a lower-case `new:` inside a marker-less block does not end it, so the step lacks its argument")


def test_a_block_that_swallows_the_next_label_leaves_the_step_invalid():
    args, _, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\nfoo\nNEW: bar\n>>>")
    assert args["old"] == "foo\nNEW: bar" and "new" not in args and not ok, (
        "TOLERANT-swallow: a label with text behind its colon is not `NEW:` alone, the block swallows it and an argument is missing")


def test_a_block_that_is_opened_and_never_closed_stays_unreadable():
    args, _, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx = 1\nNEW:\n<<<\ny = 2\n")
    assert "old" not in args and "new" not in args and not ok, "TOLERANT-broken-off: a reply that broke off inside a block is not read, however it ends"
    args, _, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx = 1\n>>>\nNEW:\n<<<\ny = 2\nreturn")
    assert "new" not in args and not ok, "TOLERANT-broken-off: the last block cut in the middle of a line of code is not read"


def test_a_label_whose_text_runs_to_the_end_of_the_reply_with_no_marker_stays_unreadable():
    args, _, ok = read("NOTE: n\nACTION: done\nSUMMARY:\nAll tests pass.")
    assert "summary" not in args and not ok, "TOLERANT-tail: text with no marker at all, to the reply's end, is not read as the block"


def test_the_strict_form_stays_clean_and_a_reply_with_extra_text_is_not():
    args, clean, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx\n>>>\nNEW:\n<<<\ny\n>>>")
    assert ok and clean is True, "TOLERANT-clean: the strict form is read as it always was, and clean"


def test_t1_does_not_swallow_a_misplaced_opening_marker():
    for stray in ("NEW:\n\n<<<\nbar\n>>>", "NEW:\nhere it is\n<<<\nbar\n>>>"):
        args, _, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx\n>>>\n" + stray)
        assert "new" not in args and not ok, (
            f"TOLERANT-t1-stray-opener: a `<<<` that closes nothing in a block that was never opened leaves the argument unread, not '<<<' in the file; got {args}")
    args, clean, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx\n>>>\nNEW:\n<<<\nbar\n>>>")
    assert args["new"] == "bar" and clean is True and ok, "TOLERANT-t1-stray-opener: the strict form with the same text still reads `bar`, clean"
    args, _, ok = read(HEAD + "PATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx\n<<<\nNEW:\n<<<\ny\n>>>")
    assert args["old"] == "x" and ok, "TOLERANT-t2: a `<<<` that does close (before a label) still closes a block, opened or not"
