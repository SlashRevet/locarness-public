"""PROVE-1 proofs for E03 (evaluator). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.ast import Num
from sheet.calc import calc
from sheet.evaluate import evaluate
from sheet.parser import parse


class ProveE03(unittest.TestCase):
    def test_g1_decimal_arithmetic(self):
        """+ - * / use Decimal arithmetic; results must be Decimal: calc("0.1+0.2") == Decimal("0.3")."""
        self.assertEqual(calc("0.1+0.2"), D("0.3"))
        self.assertEqual(calc("1+2*3-4"), D(3))
        self.assertIsInstance(calc("7/2"), D)
        self.assertEqual(calc("7/2"), D("3.5"))

    def test_g2_power(self):
        """a ^ b needs an integral exponent (2.0 counts) and may be negative: 2^-1 = 0.5."""
        self.assertEqual(calc("2^10"), D(1024))
        self.assertEqual(calc("2^2.0"), D(4))
        self.assertEqual(calc("2^-1"), D("0.5"))

    def test_g3_unary_and_parentheses(self):
        """Evaluation follows the parser's tree: -(1+2)*2 = -6 and -2^2 = 4."""
        self.assertEqual(calc("-(1+2)*2"), D(-6))
        self.assertEqual(calc("-2^2"), D(4))

    def test_g4_evaluate_and_calc(self):
        """evaluate(node) computes a tree; calc(src) = evaluate(parse(src))."""
        self.assertEqual(evaluate(Num(D(5))), D(5))
        self.assertEqual(evaluate(parse("1+1")), calc("1+1"))
