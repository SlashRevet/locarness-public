import unittest
from decimal import Decimal as D

from sheet.sheet import Sheet


class TestE10Csv(unittest.TestCase):
    def test_export(self):
        s = Sheet()
        s.set("A1", "1")
        s.set("B1", "=A1*2")
        s.set("A2", "x")
        self.assertEqual(s.to_csv(), "1,2\nx,\n")

    def test_import(self):
        s = Sheet.from_csv("1,2\n,=A1+B1\n")
        self.assertEqual(s.get("B2"), D(3))
