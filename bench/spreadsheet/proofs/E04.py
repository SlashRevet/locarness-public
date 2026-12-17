"""PROVE-1 proofs for E04 (error values). Every value below comes from the item's request text."""
import dataclasses
import unittest

from sheet.calc import calc
from sheet.errors import CYCLE, DIV0, NAME, NUM, REF, VALUE, ErrorValue


class ProveE04(unittest.TestCase):
    def test_g1_error_value_and_constants(self):
        """ErrorValue(code) is frozen, its str() is its code; DIV0, NUM, VALUE, NAME, REF, CYCLE are the constants."""
        e = ErrorValue("#DIV/0!")
        self.assertEqual(str(e), "#DIV/0!")
        with self.assertRaises(dataclasses.FrozenInstanceError):
            e.code = "x"
        self.assertEqual((DIV0, NUM, VALUE, NAME, REF, CYCLE), tuple(ErrorValue(c) for c in ("#DIV/0!", "#NUM!", "#VALUE!", "#NAME?", "#REF!", "#CYCLE!")))

    def test_g2_division_by_zero(self):
        """x/0 -> #DIV/0!, returned as a value, never raised."""
        self.assertEqual(calc("1/0"), DIV0)
        self.assertEqual(calc("0/0"), DIV0)

    def test_g3_power_errors(self):
        """A non-integral exponent -> #NUM!; 0^0 -> #NUM!; 0^negative -> #DIV/0!."""
        self.assertEqual(calc("2^0.5"), NUM)
        self.assertEqual(calc("0^0"), NUM)
        self.assertEqual(calc("0^-1"), DIV0)

    def test_g4_propagation_leftmost_wins(self):
        """If an operand is an ErrorValue the result is that ErrorValue; the leftmost operand's error wins."""
        self.assertEqual(calc("1+1/0"), DIV0)
        self.assertEqual(calc("-(1/0)"), DIV0)
        self.assertEqual(calc("1/0+2^0.5"), DIV0)
        self.assertEqual(calc("2^0.5+1/0"), NUM)
        self.assertEqual(calc("(1/0)*0"), DIV0)
