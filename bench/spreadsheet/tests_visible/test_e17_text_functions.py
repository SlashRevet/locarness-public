import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue


class TestE17TextFunctions(unittest.TestCase):
    def test_len(self):
        self.assertEqual(calc('LEN("hello")'), D(5))

    def test_len_number_formatted(self):
        self.assertEqual(calc("LEN(12.50)"), D(4))

    def test_upper_lower(self):
        self.assertEqual(calc('UPPER("abC")'), "ABC")
        self.assertEqual(calc('LOWER("abC")'), "abc")

    def test_concat(self):
        self.assertEqual(calc('CONCAT("a",1,"b")'), "a1b")

    def test_sum_still_rejects_direct_text(self):
        self.assertEqual(calc('SUM("x")'), ErrorValue("#VALUE!"))
