import unittest

from sheet.calc import calc
from sheet.errors import ErrorValue


class TestE04Errors(unittest.TestCase):
    def test_division_by_zero_is_a_value(self):
        self.assertEqual(calc("1/0"), ErrorValue("#DIV/0!"))

    def test_non_integral_exponent(self):
        self.assertEqual(calc("2^0.5"), ErrorValue("#NUM!"))

    def test_propagation(self):
        self.assertEqual(calc("1+1/0"), ErrorValue("#DIV/0!"))
