"""PROVE-1 proofs for E11 (comparison operators). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.ast import BinOp, Num
from sheet.calc import calc
from sheet.errors import ErrorValue
from sheet.parser import parse
from sheet.sheet import Sheet
from sheet.tokens import tokenize


class ProveE11(unittest.TestCase):
    def test_g1_tokens(self):
        """`<=`, `>=`, `<>` are one OP token each (checked before single characters); `=`, `<`, `>` are OP tokens."""
        for src, op in (("1<=2", "<="), ("1>=2", ">="), ("1<>2", "<>"), ("1=2", "="), ("1<2", "<"), ("1>2", ">")):
            with self.subTest(src=src):
                self.assertEqual([(t.kind, t.text) for t in tokenize(src)][1], ("OP", op))

    def test_g2_lowest_precedence(self):
        """Comparisons are the LOWEST precedence, below `+ -`."""
        self.assertEqual(parse("2*3>5"), BinOp(">", BinOp("*", Num(D(2)), Num(D(3))), Num(D(5))))
        self.assertEqual(calc("2=1+1"), D(1))
        self.assertEqual(calc("5-1<=3"), D(0))

    def test_g3_left_associative(self):
        """Comparisons are left-associative."""
        self.assertEqual(parse("3>2>1"), BinOp(">", BinOp(">", Num(D(3)), Num(D(2))), Num(D(1))))
        self.assertEqual(calc("3>2>1"), D(0))

    def test_g4_nested_comparisons(self):
        """A parenthesized expression, or a function argument, may itself be a comparison, e.g. SUM(1, 2>1)."""
        self.assertEqual(calc("(1<2)+1"), D(2))
        self.assertEqual(calc("SUM(1, 2>1)"), D(2))

    def test_g5_truth_values(self):
        """Comparing two Decimals gives Decimal(1) if the comparison holds, else Decimal(0)."""
        self.assertEqual(calc("2>=2"), D(1))
        self.assertEqual(calc("2<>2"), D(0))
        self.assertEqual(calc("2<=1"), D(0))

    def test_g6_errors_and_text(self):
        """Errors propagate like for `+ - * /` (the leftmost ErrorValue wins); a text operand gives #VALUE!."""
        self.assertEqual(calc("1/0>=2"), ErrorValue("#DIV/0!"))
        s = Sheet()
        s.set("A1", "x")
        s.set("B1", "=A1<1")
        self.assertEqual(s.get("B1"), ErrorValue("#VALUE!"))
