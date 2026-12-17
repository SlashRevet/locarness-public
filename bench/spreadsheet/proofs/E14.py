"""PROVE-1 proofs for E14 (ROUND and ABS). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue
from sheet.sheet import Sheet

NUM = ErrorValue("#NUM!")
VALUE = ErrorValue("#VALUE!")
DIV0 = ErrorValue("#DIV/0!")


class ProveE14(unittest.TestCase):
    def test_g1_half_away_from_zero_exact(self):
        """ROUND(x, n) rounds half away from zero with exact Decimal arithmetic: ROUND(2.5,0)=3, ROUND(-2.5,0)=-3, ROUND(1.005,2)=1.01."""
        self.assertEqual(calc("ROUND(2.5,0)"), D(3))
        self.assertEqual(calc("ROUND(-2.5,0)"), D(-3))
        self.assertEqual(calc("ROUND(1.005,2)"), D("1.01"))
        self.assertEqual(calc("ROUND(0.125,2)"), D("0.13"))

    def test_g2_negative_n(self):
        """n may be negative, rounding to the left of the decimal point: ROUND(1234,-2) = 1200."""
        self.assertEqual(calc("ROUND(1234,-2)"), D(1200))
        self.assertEqual(calc("ROUND(1250,-2)"), D(1300))

    def test_g3_non_integral_n(self):
        """A non-integral n gives #NUM!; 2.0 counts as integral."""
        self.assertEqual(calc("ROUND(1,0.5)"), NUM)
        self.assertEqual(calc("ROUND(1.2345,2.0)"), D("1.23"))

    def test_g4_abs(self):
        """ABS(x): the absolute value."""
        self.assertEqual(calc("ABS(-3.5)"), D("3.5"))
        self.assertEqual(calc("ABS(2)"), D(2))

    def test_g5_arity(self):
        """ROUND takes exactly 2 arguments and ABS exactly 1, else #VALUE!."""
        for src in ("ROUND(1)", "ROUND(1,2,3)", "ABS()", "ABS(1,2)"):
            with self.subTest(src=src):
                self.assertEqual(calc(src), VALUE)

    def test_g6_errors_and_text(self):
        """An ErrorValue argument propagates (the leftmost if both are bad); a text argument gives #VALUE!."""
        self.assertEqual(calc("ROUND(1/0, 2^0.5)"), DIV0)
        self.assertEqual(calc("ROUND(2^0.5, 1/0)"), NUM)
        self.assertEqual(calc("ABS(1/0)"), DIV0)
        s = Sheet()
        s.set("A1", "x")
        s.set("B1", "=ABS(A1)")
        s.set("B2", "=ROUND(A1,1)")
        self.assertEqual(s.get("B1"), VALUE)
        self.assertEqual(s.get("B2"), VALUE)
