import unittest
from decimal import Decimal as D

from sheet.ast import BinOp, Call, Num, Range, Ref, cells_in, refs_in
from sheet.errors import SheetSyntaxError
from sheet.parser import parse


class TestE09bParser(unittest.TestCase):
    def test_calls(self):
        self.assertEqual(parse("SUM(1, 2)"), Call("SUM", (Num(D(1)), Num(D(2)))))
        self.assertEqual(parse("SUM()"), Call("SUM", ()))
        self.assertEqual(parse("MAX(A1:B2)+1"), BinOp("+", Call("MAX", (Range(Ref(0, 0), Ref(1, 1)),)), Num(D(1))))

    def test_range(self):
        self.assertEqual(parse("A1:B2"), Range(Ref(0, 0), Ref(1, 1)))

    def test_cells_in(self):
        self.assertEqual(list(cells_in(Range(Ref(1, 1), Ref(0, 0)))), [(0, 0), (1, 0), (0, 1), (1, 1)])

    def test_refs_in(self):
        self.assertEqual(set(refs_in(parse("SUM(A1:A2)+B1"))), {(0, 0), (0, 1), (1, 0)})

    def test_malformed_calls(self):
        for bad in ("SUM(1,", "SUM(1 2)", "SUM(1"):
            with self.subTest(bad=bad), self.assertRaises(SheetSyntaxError):
                parse(bad)
