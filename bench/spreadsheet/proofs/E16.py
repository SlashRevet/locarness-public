"""PROVE-1 proofs for E16 (Sheet.copy). Every value below comes from the item's request text.
Copied formula text is checked through its value, not its exact text (the sheet may re-render it)."""
import unittest
from decimal import Decimal as D

from sheet.ast import ErrorLit
from sheet.calc import calc
from sheet.errors import ErrorValue, SheetSyntaxError
from sheet.parser import parse
from sheet.sheet import Sheet
from sheet.tokens import tokenize

REF = ErrorValue("#REF!")


class ProveE16(unittest.TestCase):
    def test_g1_non_formula_unchanged(self):
        """A non-formula input (a number literal or text) is copied unchanged."""
        s = Sheet()
        s.set("A1", "5")
        s.copy("A1", "C3")
        self.assertEqual(s.raw("C3"), "5")
        self.assertEqual(s.get("C3"), D(5))

    def test_g2_empty_source_clears(self):
        """An empty source cell clears the destination."""
        s = Sheet()
        s.set("B1", "7")
        s.copy("Z9", "B1")
        self.assertEqual(s.raw("B1"), "")

    def test_g3_relative_parts_shift(self):
        """A formula's text is copied with every RELATIVE row/column part shifted by the offset dst - src."""
        s = Sheet()
        s.set("A1", "5")
        s.set("B2", "7")
        s.set("A2", "=A1*2")
        s.copy("A2", "B3")
        self.assertEqual(s.get("B3"), D(14))

    def test_g4_absolute_parts_stay(self):
        """Absolute parts ($, E15) stay unchanged."""
        s = Sheet()
        s.set("A1", "5")
        s.set("B2", "7")
        s.set("A2", "=$A$1+A1")
        s.copy("A2", "B3")
        self.assertEqual(s.get("B3"), D(12))

    def test_g5_out_of_bounds_reference(self):
        """A shifted plain reference that would move before column A or row 1 becomes the literal #REF! in its place."""
        s = Sheet()
        s.set("A2", "=A1+1")
        s.copy("A2", "A1")
        self.assertEqual(s.get("A1"), REF)
        s.set("B1", "=A1")
        s.copy("B1", "A1")
        self.assertEqual(s.get("A1"), REF)

    def test_g6_range_endpoints(self):
        """A Range's endpoints shift independently; if EITHER would be out of bounds the WHOLE range becomes #REF!."""
        s = Sheet()
        for ref, v in (("A1", "1"), ("B1", "2"), ("A2", "3"), ("B2", "4"), ("C3", "10")):
            s.set(ref, v)
        s.set("A5", "=SUM(A1:B2)")
        s.copy("A5", "B6")  # shifts to B2:C3 = 4 + 10
        self.assertEqual(s.get("B6"), D(14))
        s.set("B5", "=SUM(A1:B2)")
        s.copy("B5", "A5")  # A1 would move before column A
        self.assertEqual(s.get("A5"), REF)

    def test_g9_literal_ref_in_the_copied_text(self):
        """The out-of-bounds reference becomes the literal #REF! in the copied formula TEXT, in that reference's place; a range with an out-of-bounds endpoint becomes the literal #REF! as a whole."""
        s = Sheet()
        s.set("A2", "=A1+1")
        s.copy("A2", "A1")
        text = s.raw("A1").replace(" ", "")
        self.assertIn("#REF!", text)
        self.assertNotIn("A0", text)
        s.set("B5", "=SUM(A1:B2)")
        s.copy("B5", "A5")
        whole = s.raw("A5").replace(" ", "")
        self.assertIn("SUM(#REF!)", whole)
        self.assertNotIn("A1", whole)

    def test_g10_shift_is_the_offset_dst_minus_src(self):
        """Every relative part shifts by the offset dst - src, in both directions and by more than one cell."""
        s = Sheet()
        s.set("C3", "9")
        s.set("A2", "=A1")
        s.copy("A2", "C4")  # +2 columns, +2 rows: A1 -> C3
        self.assertEqual(s.get("C4"), D(9))
        s.set("D5", "=D4*2")
        s.set("B2", "7")
        s.copy("D5", "B3")  # -2 columns, -2 rows: D4 -> B2
        self.assertEqual(s.get("B3"), D(14))

    def test_g7_error_token(self):
        """The exact literal #REF! becomes an ERROR token; a bare `#`, or `#` followed by anything else, still raises."""
        self.assertEqual([(t.kind, t.text) for t in tokenize("#REF!")], [("ERROR", "#REF!")])
        for bad in ("#", "#REF", "#REF!!"):
            with self.subTest(bad=bad), self.assertRaises(SheetSyntaxError):
                tokenize(bad)

    def test_g8_error_literal_node(self):
        """AST: ErrorLit(code); the parser turns an ERROR token into it; it evaluates to ErrorValue(code) and propagates."""
        self.assertEqual(parse("#REF!"), ErrorLit("#REF!"))
        self.assertEqual(calc("#REF!"), REF)
        self.assertEqual(calc("#REF!+1"), REF)
