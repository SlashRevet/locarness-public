import unittest
from decimal import Decimal as D

from sheet.errors import ErrorValue
from sheet.sheet import Sheet


class TestE16Copy(unittest.TestCase):
    def test_copy_shifts_relative_ref(self):
        s = Sheet()
        s.set("A1", "5")
        s.set("A2", "=A1*2")
        s.copy("A2", "B2")
        self.assertEqual(s.get("B2"), D(0))  # B1 is empty

    def test_absolute_part_stays(self):
        s = Sheet()
        s.set("A1", "5")
        s.set("A2", "=$A$1+1")
        s.copy("A2", "B2")
        self.assertEqual(s.get("B2"), D(6))

    def test_out_of_bounds_becomes_ref_error(self):
        s = Sheet()
        s.set("A2", "=A1")
        s.copy("A2", "A1")
        self.assertEqual(s.get("A1"), ErrorValue("#REF!"))

    def test_non_formula_copied_unchanged(self):
        s = Sheet()
        s.set("A1", "hello")
        s.copy("A1", "B1")
        self.assertEqual(s.raw("B1"), "hello")
