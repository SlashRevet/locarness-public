import unittest
from decimal import Decimal as D

from sheet import errors
from sheet.calc import calc
from sheet.sheet import Sheet


class TestE09dEvaluate(unittest.TestCase):
    def setUp(self):
        self.s = Sheet()
        self.s.set("A1", "1")
        self.s.set("A2", "text")
        self.s.set("A4", "4")

    def get(self, formula):
        self.s.set("Z1", formula)
        return self.s.get("Z1")

    def test_literal_calls(self):
        self.assertEqual(calc("SUM(1,2,3)"), D(6))
        self.assertEqual(calc("SUM(A1:A2)"), errors.REF)

    def test_ranges_skip_text_and_empty(self):
        self.assertEqual(self.get("=SUM(A1:A4)"), D(5))
        self.assertEqual(self.get("=COUNT(A1:A4)"), D(2))

    def test_value_errors(self):
        self.assertEqual(self.get("=A1:A4"), errors.VALUE)
        self.assertEqual(self.get("=SUM(A2)"), errors.VALUE)
