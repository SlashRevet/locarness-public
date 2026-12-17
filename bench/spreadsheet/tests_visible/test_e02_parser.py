import unittest
from decimal import Decimal as D

from sheet.ast import BinOp, Neg, Num
from sheet.errors import SheetSyntaxError
from sheet.parser import parse


class TestE02Parser(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(parse("1+2*3"), BinOp("+", Num(D(1)), BinOp("*", Num(D(2)), Num(D(3)))))

    def test_parentheses(self):
        self.assertEqual(parse("(1+2)*3"), BinOp("*", BinOp("+", Num(D(1)), Num(D(2))), Num(D(3))))

    def test_unary_minus_binds_tighter_than_power(self):
        self.assertEqual(parse("-2^2"), BinOp("^", Neg(Num(D(2))), Num(D(2))))

    def test_missing_operand(self):
        with self.assertRaises(SheetSyntaxError):
            parse("1+")
