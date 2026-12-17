"""PROVE-1 proofs for E13 (string literals and concatenation). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.ast import BinOp, Num, Str
from sheet.calc import calc
from sheet.errors import ErrorValue, SheetSyntaxError
from sheet.parser import parse
from sheet.tokens import tokenize


class ProveE13(unittest.TestCase):
    def test_g1_string_tokens(self):
        """A "..." literal is a STRING token; a doubled quote is one quote character; an unterminated string raises."""
        self.assertEqual([(t.kind, t.text) for t in tokenize('"ab"')], [("STRING", "ab")])
        self.assertEqual(tokenize('"say ""hi"" there"')[0].text, 'say "hi" there')
        with self.assertRaises(SheetSyntaxError):
            tokenize('"abc')

    def test_g2_str_node(self):
        """AST: a frozen dataclass Str(value); the parser turns a STRING token into Str."""
        self.assertEqual(parse('"x"'), Str("x"))

    def test_g3_concat_precedence(self):
        """`&` binds TIGHTER than comparisons but LOOSER than `+ -`: 1+2&3 is "33"; "a"&"b"="a"&"b" compares the two concatenations."""
        self.assertEqual(calc("1+2&3"), "33")
        self.assertEqual(calc('"a"&"b"="a"&"b"'), D(1))
        self.assertEqual(parse("1&2+3"), BinOp("&", Num(D(1)), BinOp("+", Num(D(2)), Num(D(3)))))
        self.assertEqual(parse("1&2=3"), BinOp("=", BinOp("&", Num(D(1)), Num(D(2))), Num(D(3))))

    def test_g4_concat_formats_numbers(self):
        """`&` concatenates its operands as text; a Decimal operand is formatted with format_value first (1&2 is "12")."""
        self.assertEqual(calc("1&2"), "12")
        self.assertEqual(calc('"n="&7'), "n=7")

    def test_g5_concat_errors_propagate(self):
        """Errors propagate through `&` (the leftmost ErrorValue wins)."""
        self.assertEqual(calc('1/0&"a"'), ErrorValue("#DIV/0!"))

    def test_g6_text_equality_exact(self):
        """`=` and `<>` accept two TEXT operands and compare exactly and case-sensitively ("A"="a" is Decimal(0))."""
        self.assertEqual(calc('"A"="a"'), D(0))
        self.assertEqual(calc('"a"="a"'), D(1))
        self.assertEqual(calc('"a"<>"b"'), D(1))

    def test_g7_other_text_comparisons_are_value_errors(self):
        """`< <= > >=` with a text operand give #VALUE!; text on one side and a number on the other gives #VALUE! for ANY operator."""
        self.assertEqual(calc('"a"<"b"'), ErrorValue("#VALUE!"))
        self.assertEqual(calc('"1"=1'), ErrorValue("#VALUE!"))
        self.assertEqual(calc('"1"<>1'), ErrorValue("#VALUE!"))
