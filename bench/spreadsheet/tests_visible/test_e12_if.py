import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue


class TestE12If(unittest.TestCase):
    def test_true_branch(self):
        self.assertEqual(calc("IF(1,10,20)"), D(10))

    def test_false_branch(self):
        self.assertEqual(calc("IF(0,10,20)"), D(20))

    def test_lazy_else(self):
        self.assertEqual(calc("IF(1,1,1/0)"), D(1))

    def test_wrong_arity(self):
        self.assertEqual(calc("IF(1,2)"), ErrorValue("#VALUE!"))
