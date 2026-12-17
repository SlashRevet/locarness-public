import unittest
from decimal import Decimal as D

from sheet import errors
from sheet.functions import FUNCTIONS, apply_function


class TestE09cFunctions(unittest.TestCase):
    def test_names(self):
        self.assertEqual(FUNCTIONS, {"SUM", "MIN", "MAX", "AVERAGE", "COUNT"})

    def test_values(self):
        self.assertEqual(apply_function("SUM", [D(1), D(2)]), D(3))
        self.assertEqual(apply_function("AVERAGE", [D(1), D(2)]), D("1.5"))
        self.assertEqual(apply_function("COUNT", [D(5), D(6), D(7)]), D(3))
        self.assertEqual(apply_function("MIN", [D(4), D(-2)]), D(-2))

    def test_no_values(self):
        self.assertEqual(apply_function("SUM", []), D(0))
        self.assertEqual(apply_function("MAX", []), D(0))
        self.assertEqual(apply_function("AVERAGE", []), errors.DIV0)

    def test_errors(self):
        self.assertEqual(apply_function("SUM", [D(1), errors.NUM]), errors.NUM)
        self.assertEqual(apply_function("NOPE", [errors.NUM]), errors.NAME)
