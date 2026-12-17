import unittest

from sheet.errors import SheetSyntaxError
from sheet.tokens import tokenize


def kt(src):
    return [(t.kind, t.text) for t in tokenize(src)]


class TestE01Tokens(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(kt("1+2"), [("NUMBER", "1"), ("OP", "+"), ("NUMBER", "2")])

    def test_spaces_and_parens(self):
        self.assertEqual(
            kt(" ( 3.5 * 2 ) "),
            [("LPAREN", "("), ("NUMBER", "3.5"), ("OP", "*"), ("NUMBER", "2"), ("RPAREN", ")")],
        )

    def test_invalid_character(self):
        with self.assertRaises(SheetSyntaxError):
            tokenize("1 $ 2")
