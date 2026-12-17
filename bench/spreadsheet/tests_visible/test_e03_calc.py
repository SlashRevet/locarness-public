import unittest
from decimal import Decimal as D

from sheet.calc import calc


class TestE03Calc(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(calc("1+2*3"), D(7))

    def test_decimal_not_float(self):
        result = calc("0.1+0.2")
        self.assertIsInstance(result, D)
        self.assertEqual(result, D("0.3"))

    def test_power(self):
        self.assertEqual(calc("-2^2"), D(4))
