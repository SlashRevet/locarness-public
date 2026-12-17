import unittest

from sheet.errors import SheetSyntaxError
from sheet.tokens import tokenize


def kt(src):
    return [(t.kind, t.text) for t in tokenize(src)]


class TestE15aTokens(unittest.TestCase):
    def test_three_absolute_shapes_are_one_ref_each(self):
        self.assertEqual(kt("$A$1"), [("REF", "$A$1")])
        self.assertEqual(kt("$A1"), [("REF", "$A1")])
        self.assertEqual(kt("A$1"), [("REF", "A$1")])

    def test_dollars_kept_letters_upper_cased(self):
        self.assertEqual(kt("$b$2+c$3"), [("REF", "$B$2"), ("OP", "+"), ("REF", "C$3")])

    def test_plain_refs_unchanged(self):
        self.assertEqual(kt("a1"), [("REF", "A1")])

    def test_a_dollar_outside_the_shapes_still_raises(self):
        for src in ("$", "$1", "1+$"):
            with self.assertRaises(SheetSyntaxError, msg=src):
                tokenize(src)
