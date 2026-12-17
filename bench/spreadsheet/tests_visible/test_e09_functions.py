import unittest
from decimal import Decimal as D

from sheet.errors import ErrorValue
from sheet.sheet import Sheet
from sheet.tokens import tokenize


class TestE09Functions(unittest.TestCase):
    def setUp(self):
        self.s = Sheet()
        for ref, v in (("A1", "1"), ("A2", "2"), ("A3", "3")):
            self.s.set(ref, v)

    def test_sum_range(self):
        self.s.set("B1", "=SUM(A1:A3)")
        self.assertEqual(self.s.get("B1"), D(6))

    def test_average(self):
        self.s.set("B1", "=AVERAGE(A1:A3)")
        self.assertEqual(self.s.get("B1"), D(2))

    def test_tokens(self):
        kinds = [t.kind for t in tokenize("SUM(A1:B2, 3)")]
        self.assertEqual(kinds, ["NAME", "LPAREN", "REF", "COLON", "REF", "COMMA", "NUMBER", "RPAREN"])

    def test_unknown_function(self):
        self.s.set("B1", "=FOO(1)")
        self.assertEqual(self.s.get("B1"), ErrorValue("#NAME?"))
