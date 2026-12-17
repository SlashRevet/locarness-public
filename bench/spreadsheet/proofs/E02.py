"""PROVE-1 proofs for E02 (parser). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.ast import BinOp, Neg, Num
from sheet.errors import SheetSyntaxError
from sheet.parser import parse


def n(x):
    return Num(D(x))


class ProveE02(unittest.TestCase):
    def test_g1_nodes(self):
        """Num(value: Decimal), Neg(operand), BinOp(op, left, right); parse returns the syntax tree."""
        self.assertEqual(parse("1+2"), BinOp("+", n(1), n(2)))
        self.assertIsInstance(parse("7").value, D)

    def test_g2_precedence(self):
        """Precedence, lowest first: + -, then * /, then ^, then unary, then numbers and parentheses."""
        self.assertEqual(parse("1+2*3"), BinOp("+", n(1), BinOp("*", n(2), n(3))))
        self.assertEqual(parse("2*3^2"), BinOp("*", n(2), BinOp("^", n(3), n(2))))

    def test_g3_associativity(self):
        """+ - and * / are left-associative; ^ is RIGHT-associative."""
        self.assertEqual(parse("1-2-3"), BinOp("-", BinOp("-", n(1), n(2)), n(3)))
        self.assertEqual(parse("8/2/2"), BinOp("/", BinOp("/", n(8), n(2)), n(2)))
        self.assertEqual(parse("2^3^2"), BinOp("^", n(2), BinOp("^", n(3), n(2))))

    def test_g4_unary(self):
        """Unary minus binds tighter than ^: -2^2 is BinOp("^", Neg(Num(2)), Num(2)); unary plus produces no node."""
        self.assertEqual(parse("-2^2"), BinOp("^", Neg(n(2)), n(2)))
        self.assertEqual(parse("+3"), n(3))
        self.assertEqual(parse("--2"), Neg(Neg(n(2))))

    def test_g5_parentheses(self):
        """Parentheses group."""
        self.assertEqual(parse("(1+2)*3"), BinOp("*", BinOp("+", n(1), n(2)), n(3)))

    def test_g6_errors(self):
        """SheetSyntaxError for empty input, unbalanced parentheses, a missing operand, or leftover tokens."""
        for bad in ("", "(1", "2)", "1*", "1 2", "/3"):
            with self.subTest(bad=bad), self.assertRaises(SheetSyntaxError):
                parse(bad)
