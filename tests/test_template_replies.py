"""D-210 (R-775): the template-form replies on record (tests/fixtures/template_replies.json, written by `spikes/record_replies.py` from
the run stores): the tolerant reader's offline count, and no reply that read before reads differently."""
import json
from pathlib import Path

from locarness.actions import validate
from locarness.fileview import READ_PART
from locarness.reply_forms import known_label, read_labelled
from locarness.run_types import ACTIONS

ACTS = [*ACTIONS, READ_PART]
RECORD = json.loads((Path(__file__).parent / "fixtures" / "template_replies.json").read_text())


def reading(text):
    step, _ = read_labelled(text, ACTS, known_label(ACTS))
    return step, step is not None and not isinstance(validate(step, ACTS), str)


def test_of_the_126_unread_replies_112_read_as_a_step_the_loops_validate_accepts_and_14_do_not():
    unread = [e for e in RECORD if not e["read"]]
    valid = sum(e["count"] for e in unread if reading(e["text"])[1])
    rest = [e for e in unread if not reading(e["text"])[1]]
    cut = sum(e["count"] for e in rest if e["cut"])
    tails = sum(e["count"] for e in rest if not e["cut"] and "<<<" not in e["text"] and ">>>" not in e["text"])
    broken = sum(e["count"] for e in rest if not e["cut"]) - tails
    assert sum(e["count"] for e in unread) == 126 and sum(e["count"] for e in RECORD) == 509, "TOLERANT-table: 509 replies on record, 126 of them not read by the loop"
    assert (valid, sum(e["count"] for e in rest)) == (112, 14), f"TOLERANT-table: 112 of the 126 read as a valid step, 14 do not; got {valid} and {sum(e['count'] for e in rest)}"
    assert (cut, broken, tails) == (7, 5, 2), (
        f"TOLERANT-table: the 14 are 7 cut at the cap, 5 broken-off blocks, 2 marker-less tails; got {cut}, {broken}, {tails}")


def test_all_383_replies_the_loop_read_read_to_the_same_step_as_before():
    read_before = [e for e in RECORD if e["read"]]
    assert sum(e["count"] for e in read_before) == 383, "TOLERANT-table-same: 383 replies were read by the loop"
    different = [(e["set"], e["text"][:200]) for e in read_before if read_labelled(e["text"], ACTS, known_label(ACTS))[0] != e["step"]]
    assert different == [], f"TOLERANT-table-same: every reply that read before reads to the step the loop took from it; differing: {different}"
