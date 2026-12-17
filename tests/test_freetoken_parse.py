"""R-643, R-650: the readers of the FreeToken feasibility calls (spikes/freetoken_forms.py)."""
from locarness.actions import Action
from spikes.freetoken_forms import (first_json_object, read_reply, read_template, read_template2, repair_messages,
                                    template2_messages, template_messages)

ACTIONS = [Action("replace", "", {"path": "string", "old": "string", "new": "string"}), Action("run_tests", "", {})]

TEMPLATE_REPLY = """NOTE: Pass the flags on.
ACTION: replace
PATH:
<<<
sheet/parser.py
>>>
OLD:
<<<
    x = "a\\b"
>>>
NEW:
<<<
>>>
    x = "a\\b"  # unescaped
>>>
"""


def test_first_json_object_skips_prose_and_marks_it_unclean():
    data, clean = first_json_object('Sure! {"note": "n", "call": {"action": "run_tests", "args": {}}} done')
    assert data == {"note": "n", "call": {"action": "run_tests", "args": {}}}, "JSON-FIRST: the object after prose"
    assert clean is False, "JSON-FIRST: text around the object is not clean"


def test_first_json_object_alone_is_clean():
    data, clean = first_json_object('{"note": "n", "call": {"action": "run_tests", "args": {}}}\n')
    assert data is not None and clean, "JSON-FIRST: a reply that is only the object is clean"
    _, trailing = first_json_object('{"note": "n", "call": {"action": "run_tests", "args": {}}} and more')
    assert trailing is False, "JSON-FIRST: text after the object is not clean"


def test_template_reads_blocks_verbatim_and_validates():
    data, clean = read_template(TEMPLATE_REPLY, ACTIONS)
    args = data["call"]["args"]
    assert args["old"] == '    x = "a\\b"', "TEMPLATE-READ: a block is taken as written, no unescaping"
    assert args["new"] == '>>>\n    x = "a\\b"  # unescaped', "TEMPLATE-READ: a >>> inside code stays text"
    assert clean, "TEMPLATE-READ: the labelled form alone is clean"
    r = read_reply("template", TEMPLATE_REPLY, ACTIONS)
    assert r["valid"] and r["action"] == "replace", "TEMPLATE-READ: the read reply passes the loop's validate"


def test_template_inline_argument_is_tolerated_but_unclean():
    data, clean = read_template("NOTE: n\nACTION: replace\nPATH: a.py\nOLD:\n<<<\nx\n>>>\nNEW:\n<<<\ny\n>>>", ACTIONS)
    assert data["call"]["args"]["path"] == "a.py", "TEMPLATE-READ: an inline argument is still read"
    assert clean is False, "TEMPLATE-READ: an argument outside a block is not clean"


def test_template_messages_replace_the_json_line():
    msgs = [{"role": "system", "content": "Intro.\n\nReply with exactly ONE JSON object: {...}\n\nActions:"},
            {"role": "user", "content": "task"}]
    out = template_messages(msgs)
    assert "JSON object" not in out[0]["content"] and "<<<" in out[0]["content"], "TEMPLATE-PROMPT: the rule replaces the JSON line"
    assert out[1] == msgs[1], "TEMPLATE-PROMPT: the user message is unchanged"


def test_template_label_without_a_block_gives_no_value():
    """Changed by D-210 (R-775): `OLD:` followed by plain text and a `>>>` is now read (T1); what still gives no value is a label with
    nothing after it, here directly followed by the next label."""
    reply = "NOTE: n\nACTION: replace\nPATH:\n<<<\na.py\n>>>\nOLD:\nNEW:\n<<<\ny\n>>>"
    data, clean = read_template(reply, ACTIONS)
    assert "old" not in data["call"]["args"], "TEMPLATE-EMPTY: a label without its <<< block is not an empty argument"
    r = read_reply("template", reply, ACTIONS)
    assert not r["valid"] and not clean, "TEMPLATE-EMPTY: such a reply is not a valid step"


def test_template_second_action_is_not_read():
    reply = "NOTE: n\nACTION: run_tests\nACTION: replace\nPATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx\n>>>\nNEW:\n<<<\ny\n>>>"
    data, clean = read_template(reply, ACTIONS)
    assert data["call"]["action"] == "run_tests", "TEMPLATE-FIRST: the first action is the step"
    assert clean is False, "TEMPLATE-FIRST: a second action makes the reply unclean"


DONE = [Action("done", "", {"summary": "string"}), Action("replace", "", {"path": "string", "old": "string", "new": "string"})]


def test_template2_reads_a_known_label_in_any_case():
    r = read_reply("template2", "NOTE: n\nACTION: done\nsummary: All tests pass.", DONE)
    assert r["valid"] and r["action"] == "done", "TEMPLATE2-CASE: `summary:` in lower case is the SUMMARY argument"
    assert not read_reply("template", "NOTE: n\nACTION: done\nsummary: All tests pass.", DONE)["valid"], (
        "TEMPLATE2-CASE: the strict template still refuses it")


def test_template2_never_takes_code_for_a_label():
    reply = "NOTE: n\nACTION: replace\nPATH:\n<<<\nsheet/ast.py\n>>>\nOLD:\nclass Ref:\n    col: int\n>>>\nNEW:\n<<<\nx\n>>>"
    r = read_reply("template2", reply, DONE)
    assert r["valid"] and not r["clean"], f"changed by D-210 (T1): a block without <<< is read, and is not clean: {r}"
    assert read_template2(reply, DONE)[0]["call"]["args"]["old"] == "class Ref:\n    col: int", "the code of the block is text, never a label"
    code = "NOTE: n\nACTION: replace\nPATH:\n<<<\na.py\n>>>\nOLD:\n<<<\nx\n>>>\nNEW:\n<<<\n>>>\ncol: int = 0\n>>>"
    data, _ = read_template2(code, DONE)
    assert data["call"]["args"]["new"] == ">>>\ncol: int = 0", (
        "TEMPLATE2-KNOWN: only offered argument names are labels, so code after a >>> line stays in the block")


def test_template2_prompt_shows_the_done_example():
    msgs = [{"role": "system", "content": "Reply with exactly ONE JSON object: {...}\n"}, {"role": "user", "content": "t"}]
    system = template2_messages(msgs)[0]["content"]
    assert "ACTION: done\nSUMMARY:\n<<<" in system and "ACTION: replace" in system, (
        "TEMPLATE2-PROMPT: the rule shows a done with its SUMMARY block beside the replace example")


def test_repair_turn_sends_the_failed_reply_and_its_error():
    sent = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    out = repair_messages(sent, "NOTE: n\nACTION: replace", "replace: missing args ['old', 'new']")
    assert out[:2] == sent and out[2] == {"role": "assistant", "content": "NOTE: n\nACTION: replace"}, (
        "REPAIR-TURN: the prompt as sent, then the failed reply as the assistant's message")
    assert out[3]["role"] == "user" and "missing args ['old', 'new']" in out[3]["content"] and "<<<" in out[3]["content"], (
        "REPAIR-TURN: the parse error and the rule go back to the model")
