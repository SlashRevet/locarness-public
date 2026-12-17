"""PROVE-1 proofs for E09 (functions and ranges). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.ast import Call, Num, Range, Ref
from sheet.calc import calc
from sheet.errors import ErrorValue
from sheet.parser import parse
from sheet.sheet import Sheet
from sheet.tokens import tokenize


class ProveE09(unittest.TestCase):
    def setUp(self):
        self.s = Sheet()
        self.s.set("A1", "1")
        self.s.set("A2", "x")
        self.s.set("A3", "3")

    def test_g1_tokens(self):
        """A word directly followed by `(` (spaces allowed) is a NAME token, upper-cased; `,` is COMMA and `:` is COLON."""
        self.assertEqual([(t.kind, t.text) for t in tokenize("sum (1)")], [("NAME", "SUM"), ("LPAREN", "("), ("NUMBER", "1"), ("RPAREN", ")")])
        self.assertEqual([t.kind for t in tokenize("A1:B2,3")], ["REF", "COLON", "REF", "COMMA", "NUMBER"])

    def test_g2_ast_and_parser(self):
        """Range(start: Ref, end: Ref) and Call(name, args: tuple); A1:B3 is a Range; NAME(arg, ...) is a Call with zero or more args."""
        self.assertEqual(parse("A1:B3"), Range(Ref(0, 0), Ref(1, 2)))
        self.assertEqual(parse("SUM(1, 2)"), Call("SUM", (Num(D(1)), Num(D(2)))))
        self.assertEqual(parse("SUM()"), Call("SUM", ()))

    def test_g3_range_expansion(self):
        """A range argument expands to its cells (corners in any order); empty and text cells in a range are skipped; COUNT counts numbers."""
        self.s.set("B1", "=SUM(A3:A1)")
        self.assertEqual(self.s.get("B1"), D(4))
        self.s.set("B2", "=COUNT(A1:A4)")
        self.assertEqual(self.s.get("B2"), D(2))

    def test_g4_direct_text_argument(self):
        """A direct argument that is text gives #VALUE!."""
        self.s.set("B1", "=SUM(A2)")
        self.assertEqual(self.s.get("B1"), ErrorValue("#VALUE!"))

    def test_g5_errors_and_unknown_function(self):
        """Any ErrorValue among the values -> that error (also from a cell inside a range, and from a nested call); an unknown function -> #NAME? (checked first); names are case-insensitive."""
        self.assertEqual(calc("SUM(1, 1/0)"), ErrorValue("#DIV/0!"))
        self.assertEqual(calc("FOO(1/0)"), ErrorValue("#NAME?"))
        self.assertEqual(calc("SUM(1, FOO(1))"), ErrorValue("#NAME?"))
        self.assertEqual(calc("MIN(2^0.5, 1/0)"), ErrorValue("#NUM!"))
        self.assertEqual(calc("sum(1, 2)"), D(3))
        self.s.set("A2", "=1/0")
        self.s.set("B1", "=SUM(A1:A3)")
        self.assertEqual(self.s.get("B1"), ErrorValue("#DIV/0!"))
        self.s.set("B2", "=COUNT(A1:A3)")
        self.assertEqual(self.s.get("B2"), ErrorValue("#DIV/0!"))

    def test_g6_empty_calls(self):
        """SUM of nothing = 0; MIN/MAX of nothing = 0; AVERAGE of nothing = #DIV/0!; COUNT of nothing = 0."""
        for src, want in (("SUM()", D(0)), ("MIN()", D(0)), ("MAX()", D(0)), ("COUNT()", D(0)), ("AVERAGE()", ErrorValue("#DIV/0!"))):
            with self.subTest(src=src):
                self.assertEqual(calc(src), want)

    def test_g7_range_outside_a_call(self):
        """A range outside a function call evaluates to #VALUE!; a range without a resolver gives #REF!."""
        self.s.set("B1", "=A1:A3")
        self.assertEqual(self.s.get("B1"), ErrorValue("#VALUE!"))
        self.assertEqual(calc("SUM(A1:A3)"), ErrorValue("#REF!"))

    def test_g8_precedents_of_a_range(self):
        """Sheet.precedents includes every cell of a range."""
        self.s.set("B1", "=SUM(A1:A3)")
        self.assertEqual(self.s.precedents("B1"), {"A1", "A2", "A3"})
