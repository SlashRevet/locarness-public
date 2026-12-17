"""PROVE-1 proofs for E07 (Sheet). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.errors import ErrorValue, SheetSyntaxError
from sheet.sheet import Sheet


class ProveE07(unittest.TestCase):
    def test_g1_formula_and_case_insensitive_ref(self):
        """raw starting with = is a formula (the text after = is parsed); ref is case-insensitive."""
        s = Sheet()
        s.set("a1", "5")
        s.set("A2", "=A1*2")
        self.assertEqual(s.get("A2"), D(10))
        self.assertEqual(s.get("a2"), D(10))

    def test_g2_number_literal_rules(self):
        """A number literal: optional spaces, optional sign, digits with an optional decimal part (" -3.5 "); no exponent, so "1e5" is text."""
        s = Sheet()
        s.set("A1", " -3.5 ")
        s.set("A2", "1e5")
        s.set("A3", "+2")
        s.set("A4", ".5")
        self.assertEqual(s.get("A1"), D("-3.5"))
        self.assertEqual(s.get("A2"), "1e5")
        self.assertEqual(s.get("A3"), D(2))
        self.assertEqual(s.get("A4"), D("0.5"))

    def test_g3_text_empty_and_raw(self):
        """Anything else is text; "" clears the cell; raw(ref) is the input as set, "" for empty; an empty cell's value is Decimal(0)."""
        s = Sheet()
        s.set("B1", "hello")
        self.assertEqual(s.get("B1"), "hello")
        self.assertEqual(s.raw("B1"), "hello")
        s.set("B1", "")
        self.assertEqual(s.raw("B1"), "")
        self.assertEqual(s.get("B1"), D(0))
        self.assertEqual(s.raw("Z9"), "")
        self.assertEqual(s.get("Z9"), D(0))

    def test_g4_syntax_error_leaves_cell_unchanged(self):
        """A formula with a syntax error raises SheetSyntaxError and leaves the cell unchanged."""
        s = Sheet()
        s.set("A1", "1")
        with self.assertRaises(SheetSyntaxError):
            s.set("A1", "=1+")
        self.assertEqual(s.raw("A1"), "1")

    def test_g5_evaluated_on_every_get(self):
        """Formulas are evaluated on every get, so changes to referenced cells show up immediately."""
        s = Sheet()
        s.set("A1", "1")
        s.set("A2", "=A1+1")
        self.assertEqual(s.get("A2"), D(2))
        s.set("A1", "5")
        self.assertEqual(s.get("A2"), D(6))

    def test_g6_text_in_arithmetic(self):
        """Text in arithmetic (including unary minus) gives #VALUE!, but the leftmost ErrorValue among the operands wins; a bare reference to a text cell returns the text."""
        s = Sheet()
        s.set("B1", "x")
        s.set("C1", "=B1+1")
        s.set("C2", "=-B1")
        s.set("C3", "=1/0+B1")
        s.set("C4", "=B1+1/0")
        s.set("C5", "=B1")
        self.assertEqual(s.get("C1"), ErrorValue("#VALUE!"))
        self.assertEqual(s.get("C2"), ErrorValue("#VALUE!"))
        self.assertEqual(s.get("C3"), ErrorValue("#DIV/0!"))
        self.assertEqual(s.get("C4"), ErrorValue("#DIV/0!"))
        self.assertEqual(s.get("C5"), "x")
