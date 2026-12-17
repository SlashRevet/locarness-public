import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue


class TestE13Strings(unittest.TestCase):
    def test_string_literal(self):
        self.assertEqual(calc('"hello"'), "hello")

    def test_doubled_quote(self):
        self.assertEqual(calc('"say ""hi"""'), 'say "hi"')

    def test_concat(self):
        self.assertEqual(calc('"a"&"b"'), "ab")

    def test_concat_number_is_formatted(self):
        self.assertEqual(calc('"x"&1'), "x1")

    def test_concat_error_propagates(self):
        self.assertEqual(calc('"a"&1/0'), ErrorValue("#DIV/0!"))
