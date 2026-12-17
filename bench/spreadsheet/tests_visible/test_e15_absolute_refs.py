import unittest
from decimal import Decimal as D

from sheet.ast import Ref
from sheet.parser import parse
from sheet.sheet import Sheet


class TestE15AbsoluteRefs(unittest.TestCase):
    def test_both_absolute(self):
        self.assertEqual(parse("$A$1"), Ref(0, 0, True, True))

    def test_col_absolute_only(self):
        self.assertEqual(parse("$A1"), Ref(0, 0, True, False))

    def test_row_absolute_only(self):
        self.assertEqual(parse("A$1"), Ref(0, 0, False, True))

    def test_evaluates_like_plain_ref(self):
        s = Sheet()
        s.set("A1", "5")
        s.set("B1", "=$A$1*2")
        self.assertEqual(s.get("B1"), D(10))
