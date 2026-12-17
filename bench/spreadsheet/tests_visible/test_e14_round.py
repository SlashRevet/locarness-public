import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue


class TestE14Round(unittest.TestCase):
    def test_half_away_from_zero(self):
        self.assertEqual(calc("ROUND(2.5,0)"), D(3))
        self.assertEqual(calc("ROUND(-2.5,0)"), D(-3))

    def test_exact_decimal(self):
        self.assertEqual(calc("ROUND(1.005,2)"), D("1.01"))

    def test_abs(self):
        self.assertEqual(calc("ABS(-3.5)"), D("3.5"))

    def test_non_integral_n(self):
        self.assertEqual(calc("ROUND(1,0.5)"), ErrorValue("#NUM!"))
