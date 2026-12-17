"""PROVE-1 proofs for E01 (tokenizer). Every value below comes from the item's request text."""
import dataclasses
import unittest

from sheet.errors import SheetSyntaxError
from sheet.tokens import Token, tokenize


def kt(src):
    return [(t.kind, t.text) for t in tokenize(src)]


class ProveE01(unittest.TestCase):
    def test_g1_number_forms(self):
        """NUMBER: digits with an optional decimal part: 12, 3.14, .5, 5."""
        for src in ("12", "3.14", ".5", "5."):
            with self.subTest(src=src):
                self.assertEqual(kt(src), [("NUMBER", src)])

    def test_g2_operators_and_parens(self):
        """OP: one of + - * / ^; LPAREN ( and RPAREN )."""
        self.assertEqual([k for k, _ in kt("1+2-3*4/5^6")], ["NUMBER", "OP"] * 5 + ["NUMBER"])
        self.assertEqual(kt("(7)"), [("LPAREN", "("), ("NUMBER", "7"), ("RPAREN", ")")])

    def test_g3_whitespace_and_positions(self):
        """Whitespace is skipped; pos is the index of the token's first character."""
        self.assertEqual([t.pos for t in tokenize("  7 * (2)")], [2, 4, 6, 7, 8])
        self.assertEqual(kt("  7 * (2)"), [("NUMBER", "7"), ("OP", "*"), ("LPAREN", "("), ("NUMBER", "2"), ("RPAREN", ")")])

    def test_g4_other_characters_raise(self):
        """Any other character raises SheetSyntaxError."""
        for bad in ("1 & 2", "a", "3 ! 4"):
            with self.subTest(bad=bad), self.assertRaises(SheetSyntaxError):
                tokenize(bad)

    def test_g5_empty_and_blank(self):
        """An empty or blank string gives an empty list."""
        self.assertEqual(tokenize(""), [])
        self.assertEqual(tokenize("   \t"), [])

    def test_g6_token_and_error_types(self):
        """Token(kind, text, pos) is a frozen dataclass; SheetSyntaxError is a ValueError."""
        t = Token("NUMBER", "1", 0)
        with self.assertRaises(dataclasses.FrozenInstanceError):
            t.text = "2"
        self.assertTrue(issubclass(SheetSyntaxError, ValueError))
