import unittest
from decimal import Decimal as D

from sheet.errors import ErrorValue
from sheet.format import format_value


class TestE05Format(unittest.TestCase):
    def test_trailing_zeros(self):
        self.assertEqual(format_value(D("3.50")), "3.5")

    def test_no_scientific_notation(self):
        self.assertEqual(format_value(D("1E+3")), "1000")

    def test_error(self):
        self.assertEqual(format_value(ErrorValue("#DIV/0!")), "#DIV/0!")
