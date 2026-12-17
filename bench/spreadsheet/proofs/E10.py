"""PROVE-1 proofs for E10 (CSV export and import). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.sheet import Sheet


class ProveE10(unittest.TestCase):
    def test_g1_export_rectangle_formatted(self):
        """to_csv: the rectangle A1 to the last used row and column, one line per row, each used cell its computed value with format_value, empty cells empty fields."""
        s = Sheet()
        s.set("A1", "1.50")
        s.set("C1", "=A1*2")
        s.set("A3", "y")
        self.assertEqual(s.to_csv(), "1.5,,3\n,,\ny,,\n")

    def test_g2_quoting_by_csv_module(self):
        """Quoting by the csv module: a field containing the delimiter is quoted."""
        s = Sheet()
        s.set("A1", "a,b")
        self.assertEqual(s.to_csv(), '"a,b"\n')

    def test_g3_empty_sheet(self):
        """An empty sheet gives ""."""
        self.assertEqual(Sheet().to_csv(), "")

    def test_g4_import(self):
        """from_csv: each non-empty field is set as cell input, so =... fields become formulas; empty fields stay empty."""
        s = Sheet.from_csv("2,=A1*3\n,5\n")
        self.assertEqual(s.get("B1"), D(6))
        self.assertEqual(s.raw("B1"), "=A1*3")
        self.assertEqual(s.raw("A2"), "")
        self.assertEqual(s.get("B2"), D(5))

    def test_g5_error_values_exported_as_codes(self):
        """A cell's computed value is written with format_value, so an error is its code."""
        s = Sheet()
        s.set("A1", "=1/0")
        self.assertEqual(s.to_csv(), "#DIV/0!\n")
