"""PROVE-1 proofs for E05 (display formatting). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.errors import ErrorValue
from sheet.format import format_value


class ProveE05(unittest.TestCase):
    def test_g1_plain_notation_no_trailing_zeros(self):
        """Decimal: plain notation, never scientific; no trailing zeros: 3.50 -> "3.5", 1E+3 -> "1000", 1E-7 -> "0.0000001"."""
        self.assertEqual(format_value(D("3.50")), "3.5")
        self.assertEqual(format_value(D("1E+3")), "1000")
        self.assertEqual(format_value(D("1E-7")), "0.0000001")

    def test_g2_no_trailing_dot(self):
        """No trailing `.`: 2.0 -> "2"; integers stay as they are."""
        self.assertEqual(format_value(D("2.0")), "2")
        self.assertEqual(format_value(D("100")), "100")
        self.assertEqual(format_value(D("-1.50")), "-1.5")

    def test_g3_zero_forms(self):
        """Zero (also -0, 0.000) is "0"."""
        for z in ("0", "-0", "0.000", "0E+2"):
            with self.subTest(z=z):
                self.assertEqual(format_value(D(z)), "0")

    def test_g4_error_value_is_its_code(self):
        """ErrorValue: its code, e.g. "#DIV/0!"."""
        self.assertEqual(format_value(ErrorValue("#DIV/0!")), "#DIV/0!")
        self.assertEqual(format_value(ErrorValue("#NUM!")), "#NUM!")

    def test_g5_str_unchanged(self):
        """str: returned unchanged."""
        self.assertEqual(format_value("hello"), "hello")
        self.assertEqual(format_value(""), "")
