import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue


class TestE11Comparisons(unittest.TestCase):
    def test_true_and_false(self):
        self.assertEqual(calc("1<2"), D(1))
        self.assertEqual(calc("2<1"), D(0))

    def test_equal_and_not_equal(self):
        self.assertEqual(calc("3=3"), D(1))
        self.assertEqual(calc("3<>3"), D(0))

    def test_lowest_precedence(self):
        self.assertEqual(calc("1+1=2"), D(1))

    def test_error_propagates(self):
        self.assertEqual(calc("1/0<2"), ErrorValue("#DIV/0!"))
