import unittest
from decimal import Decimal as D

from sheet.ast import BinOp, Num, Ref
from sheet.calc import calc
from sheet.errors import ErrorValue
from sheet.parser import parse
from sheet.refs import parse_ref, ref_name
from sheet.tokens import tokenize


class TestE06Refs(unittest.TestCase):
    def test_parse_ref(self):
        self.assertEqual(parse_ref("A1"), (0, 0))
        self.assertEqual(parse_ref("AA10"), (26, 9))

    def test_ref_name(self):
        self.assertEqual(ref_name(27, 0), "AB1")

    def test_tokens(self):
        self.assertEqual([(t.kind, t.text) for t in tokenize("a1+B2")], [("REF", "A1"), ("OP", "+"), ("REF", "B2")])

    def test_parse(self):
        self.assertEqual(parse("A1*2"), BinOp("*", Ref(0, 0), Num(D(2))))

    def test_no_resolver(self):
        self.assertEqual(calc("A1+1"), ErrorValue("#REF!"))
