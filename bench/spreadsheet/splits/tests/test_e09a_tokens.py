import unittest

from sheet.errors import SheetSyntaxError
from sheet.tokens import tokenize


def kt(src):
    return [(t.kind, t.text) for t in tokenize(src)]


class TestE09aTokens(unittest.TestCase):
    def test_call_with_range(self):
        kinds = [k for k, _ in kt("SUM(A1:B2, 3)")]
        self.assertEqual(kinds, ["NAME", "LPAREN", "REF", "COLON", "REF", "COMMA", "NUMBER", "RPAREN"])

    def test_names_are_upper_case(self):
        self.assertEqual(kt("sum(1)")[0], ("NAME", "SUM"))
        self.assertEqual(kt("max (A1)")[0], ("NAME", "MAX"))
        self.assertEqual(kt("LOG10(1)")[0], ("NAME", "LOG10"))

    def test_refs_and_errors_unchanged(self):
        self.assertEqual(kt("a1"), [("REF", "A1")])
        with self.assertRaises(SheetSyntaxError):
            tokenize("x")
