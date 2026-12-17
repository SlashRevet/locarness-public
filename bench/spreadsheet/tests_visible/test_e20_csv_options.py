import unittest
from decimal import Decimal as D

from sheet.sheet import Sheet


class TestE20CsvOptions(unittest.TestCase):
    def test_default_matches_e10(self):
        s = Sheet()
        s.set("A1", "1")
        s.set("B1", "=A1*2")
        s.set("A2", "x")
        self.assertEqual(s.to_csv(), "1,2\nx,\n")

    def test_decimal_comma(self):
        s = Sheet()
        s.set("A1", "1.5")
        self.assertEqual(s.to_csv(decimal=","), '"1,5"\n')

    def test_custom_delimiter(self):
        s = Sheet()
        s.set("A1", "1")
        s.set("B1", "2")
        self.assertEqual(s.to_csv(delimiter=";"), "1;2\n")

    def test_roundtrip_decimal_comma(self):
        s = Sheet.from_csv('"1,5"\n', decimal=",")
        self.assertEqual(s.get("A1"), D("1.5"))
