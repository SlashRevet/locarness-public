"""D-119 (R-366, R-367): an edit that did not land is answered with where it points, as located facts."""
from locarness.editplace import closest_place, named_places, note_names

R1_FILE = '''import re

_REF = re.compile(r"\\$?[A-Za-z]{1,3}\\$?[1-9]\\d*")
_REF_START = re.compile(r"(\\$?)([A-Za-z]{1,3})(\\$?)([1-9]\\d*)")


def tokenize(src):
    i = 0
    while i < len(src):
        # Try to match a reference starting at position i.
        if src[i] == '$' or src[i].isalpha():
            m = _REF.fullmatch(src[i:])
        n = _NUMBER.match(src, i)
'''
R1_OLD = '_REF = re.compile(r"\\$?[A-Za-z]{1,3}\\$?[1-9]\\d*")\n_REF_START = re.compile(r"(\\$?)([A-Za-z]{1,3})(\\$?)([1-9]\\d*)")'
R1_NOTE = ("The tokenizer's REF matching uses fullmatch which requires the entire remaining string to be a ref. I need to use "
           "match (anchored at position i) instead of fullmatch, and also handle 'A$1' style refs.")
R3_FILE = '''_WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")
_REF = re.compile(r"\\$?[A-Za-z]{1,3}\\$?[1-9]\\d*")
# Matches absolute references: $ before column letters and/or row number
_ABS_REF = re.compile(r"\\$?([A-Za-z]{1,3})\\$?([1-9]\\d*)")
_SINGLE = {"+": "OP"}
'''
R3_OLD = '_REF = re.compile(r"\\$?[A-Za-z]{1,3}\\$?[1-9]\\d*")\n_ABS_REF = re.compile(r"\\$?([A-Za-z]{1,3})\\$?([1-9]\\d*)")'


def test_a_noop_is_answered_with_the_line_its_note_names_outside_its_old():
    """r1 step 18 (pl-think2-e15-r1, first attempt): `new == old` on the two constants, the note names `fullmatch`."""
    assert "fullmatch" in note_names(R1_NOTE, R1_FILE) and "the" not in note_names(R1_NOTE, R1_FILE), (
        "D-119: a plain word of the note counts as a name when the file uses it as code")
    found = named_places(R1_FILE, R1_OLD, R1_NOTE, "sheet/tokens.py")
    assert found and "`fullmatch`: line 12 of sheet/tokens.py (`m = _REF.fullmatch(src[i:])`), outside your `old` (lines 3–4)" in found.text, (
        "D-119: a no-op is answered with where the note's names are")
    assert "`match`: line 13" in found.text, "a word in a comment line yields to its code line"


def test_a_missed_old_is_answered_with_the_closest_place_and_what_differs():
    """r3 step 9: the `old` leaves out line 3, a comment the model wrote; and the record's other kinds."""
    found = closest_place(R3_FILE, R3_OLD, "sheet/tokens.py")
    assert found and found.text.startswith("Lines 2–4 of sheet/tokens.py match your `old` except line 3 (`# Matches absolute"), (
        "D-119: a missed old is answered with the closest place and the line it leaves out")
    two = "\n".join(R3_FILE.splitlines()[:2])  # two adjacent lines, sent with a literal backslash-n between them
    assert "two characters `\\n`" in closest_place(R3_FILE, two.replace("\n", "\\n"), "p").text
    assert "spaces at the ends of lines" in closest_place(R3_FILE, '_SINGLE = {"+": "OP"}   ', "p").text
    other = closest_place(R3_FILE, '_WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")\n_REF = 1', "p")
    assert other and "at line 2 the file has" in other.text
    assert closest_place(R3_FILE, "nothing like this", "p") is None


def test_an_old_carrying_read_part_line_numbers_is_answered_with_where_its_text_is():
    """D-121: a numbered `read_part` answer's gutter copied into `old` misses; the answer names it and the place without it."""
    text = "a = 1\nb = 2\n    c = 3\nd = 4\n"
    found = closest_place(text, "2│ b = 2\n3│     c = 3", "x.py")
    assert found is not None and "numbers of a `read_part` answer (`2│ `)" in found.text, "D-121: an old with the gutter is named as such"
    assert found.text.endswith("without them it matches x.py from line 2."), "D-121: the gutter's answer names where the bare text is"
    plain = closest_place(text, "b = 2  \n    c = 3", "x.py")
    assert plain is not None and "numbers" not in plain.text, "D-121: an old without the gutter keeps its earlier answer"
