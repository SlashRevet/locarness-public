"""PROVE-1 proofs for E20 (CSV delimiter and decimal separator). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.sheet import Sheet


class ProveE20(unittest.TestCase):
    def test_g1_delimiter(self):
        """delimiter is the field separator passed to the csv module, so a field containing it is quoted; the defaults reproduce E10 exactly."""
        s = Sheet()
        s.set("A1", "1")
        s.set("B1", "2")
        self.assertEqual(s.to_csv(delimiter="|"), "1|2\n")
        self.assertEqual(s.to_csv(delimiter=",", decimal="."), s.to_csv())
        t = Sheet()
        t.set("A1", "a|b")
        self.assertEqual(t.to_csv(delimiter="|"), '"a|b"\n')

    def test_g2_decimal_only_touches_numbers(self):
        """With decimal other than ".", a cell whose computed value is a number is written with decimal in place of the point; text and error codes are written unchanged."""
        s = Sheet()
        s.set("A1", "1.5")
        s.set("B1", "x.y")
        s.set("C1", "=1/0")
        self.assertEqual(s.to_csv(decimal=","), '"1,5",x.y,#DIV/0!\n')
        self.assertEqual(s.to_csv(delimiter=";", decimal=","), "1,5;x.y;#DIV/0!\n")

    def test_g3_from_csv_with_options(self):
        """from_csv reads a field as a number if replacing decimal with "." matches a number literal; otherwise (including any =... formula) it is used unchanged."""
        s = Sheet.from_csv("1,5;=A1*2\n", delimiter=";", decimal=",")
        self.assertEqual(s.get("A1"), D("1.5"))
        self.assertEqual(s.raw("B1"), "=A1*2")
        self.assertEqual(s.get("B1"), D(3))
        t = Sheet.from_csv("a,b\n", delimiter=";", decimal=",")
        self.assertEqual(t.raw("A1"), "a,b")
