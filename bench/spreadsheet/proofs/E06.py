"""PROVE-1 proofs for E06 (cell references). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.ast import BinOp, Num, Ref
from sheet.calc import calc
from sheet.errors import ErrorValue, SheetSyntaxError
from sheet.evaluate import evaluate
from sheet.parser import parse
from sheet.refs import parse_ref, ref_name
from sheet.tokens import tokenize


class ProveE06(unittest.TestCase):
    def test_g1_examples_both_ways(self):
        """parse_ref and ref_name are 0-based: "A1" <-> (0, 0), "B3" <-> (1, 2), "Z1" <-> (25, 0), "AA10" <-> (26, 9)."""
        for name, pair in (("A1", (0, 0)), ("B3", (1, 2)), ("Z1", (25, 0)), ("AA10", (26, 9))):
            self.assertEqual(parse_ref(name), pair)
            self.assertEqual(ref_name(*pair), name)

    def test_g2_case_insensitive(self):
        """Columns have 1 to 3 letters, case-insensitive."""
        self.assertEqual(parse_ref("b3"), (1, 2))
        self.assertEqual(parse_ref("aa10"), (26, 9))
        self.assertEqual(parse_ref("ZZZ1")[1], 0)

    def test_g3_invalid_refs_raise(self):
        """Rows start at 1. Anything else (e.g. "A0", "1A", "A", "AAAA1", "") raises SheetSyntaxError."""
        for bad in ("A0", "1A", "A", "AAAA1", ""):
            with self.subTest(bad=bad), self.assertRaises(SheetSyntaxError):
                parse_ref(bad)

    def test_g4_tokenizer_ref_token(self):
        """A word that is a cell reference becomes a REF token with upper-case text (b2 -> B2); any other word raises."""
        self.assertEqual([(t.kind, t.text) for t in tokenize("b2")], [("REF", "B2")])
        with self.assertRaises(SheetSyntaxError):
            tokenize("foo")
        with self.assertRaises(SheetSyntaxError):  # R-188: rows start at 1, so "A0" is a word that is no cell reference
            tokenize("A0")

    def test_g5_parser_ref_node(self):
        """AST: a frozen dataclass Ref(col, row); the parser turns a REF token into Ref."""
        self.assertEqual(parse("c4"), Ref(2, 3))
        self.assertEqual(parse("2*C4"), BinOp("*", Num(D(2)), Ref(2, 3)))

    def test_g6_resolver(self):
        """evaluate(node, resolve=None): resolve(col, row) returns the cell's value, or None for an empty cell, which counts as Decimal(0)."""
        values = {(2, 3): D(4), (0, 1): D(6)}
        self.assertEqual(evaluate(parse("C4*A2"), lambda c, r: values.get((c, r))), D(24))
        self.assertEqual(evaluate(parse("C4+7"), lambda c, r: None), D(7))
        self.assertEqual(evaluate(parse("-C3"), lambda c, r: None), D(0))  # R-188: the empty cell counts as 0 under unary minus too

    def test_g7_without_resolver(self):
        """Without a resolver a reference evaluates to #REF!; calc keeps working without a resolver."""
        self.assertEqual(evaluate(parse("C4")), ErrorValue("#REF!"))
        self.assertEqual(calc("C4*2"), ErrorValue("#REF!"))
        self.assertEqual(calc("3*2"), D(6))
