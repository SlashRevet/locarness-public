import unittest

from sheet.errors import ErrorValue
from sheet.sheet import Sheet

CYCLE = ErrorValue("#CYCLE!")


class TestE08Cycles(unittest.TestCase):
    def test_two_cell_cycle(self):
        s = Sheet()
        s.set("A1", "=B1")
        s.set("B1", "=A1")
        self.assertEqual(s.get("A1"), CYCLE)
        self.assertEqual(s.get("B1"), CYCLE)

    def test_self_reference(self):
        s = Sheet()
        s.set("A1", "=A1+1")
        self.assertEqual(s.get("A1"), CYCLE)

    def test_precedents(self):
        s = Sheet()
        s.set("C1", "=A1+B2*2")
        self.assertEqual(s.precedents("C1"), {"A1", "B2"})
