import unittest
from decimal import Decimal as D

from sheet.errors import ErrorValue
from sheet.sheet import Sheet


class TestE07Sheet(unittest.TestCase):
    def test_formula(self):
        s = Sheet()
        s.set("A1", "5")
        s.set("A2", "=A1*2")
        self.assertEqual(s.get("A2"), D(10))

    def test_text(self):
        s = Sheet()
        s.set("B1", "hello")
        self.assertEqual(s.get("B1"), "hello")
        s.set("B2", "=B1+1")
        self.assertEqual(s.get("B2"), ErrorValue("#VALUE!"))

    def test_empty_cell(self):
        self.assertEqual(Sheet().get("C9"), D(0))
