"""PROVE-1 proofs for E17 (text functions). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue
from sheet.sheet import Sheet

VALUE = ErrorValue("#VALUE!")
DIV0 = ErrorValue("#DIV/0!")


class ProveE17(unittest.TestCase):
    def test_g1_len(self):
        """LEN(x): the length of x as text; a number is formatted with format_value first (LEN(12.50) = 4); names are case-insensitive."""
        self.assertEqual(calc('LEN("abc")'), D(3))
        self.assertEqual(calc("LEN(12.50)"), D(4))
        self.assertEqual(calc('len("ab")'), D(2))

    def test_g2_upper_lower(self):
        """UPPER(x), LOWER(x): x as text (same formatting rule as LEN), upper/lower-cased."""
        self.assertEqual(calc('UPPER("abC")'), "ABC")
        self.assertEqual(calc('LOWER("AbC")'), "abc")
        self.assertEqual(calc("UPPER(1.50)"), "1.5")

    def test_g3_concat(self):
        """CONCAT(...) concatenates all arguments' text in order (numbers formatted); zero arguments give ""."""
        self.assertEqual(calc('CONCAT("a",1,"b")'), "a1b")
        self.assertEqual(calc("CONCAT()"), "")
        self.assertEqual(calc("CONCAT(1.50, 2)"), "1.52")

    def test_g4_concat_range(self):
        """A Range argument expands to its cells row by row; EMPTY cells are skipped but TEXT cells are NOT."""
        s = Sheet()
        s.set("A1", "x")
        s.set("A3", "2.0")
        s.set("B1", "=CONCAT(A1:A3)")
        self.assertEqual(s.get("B1"), "x2")
        s.set("A2", "y")
        self.assertEqual(s.get("B1"), "xy2")

    def test_g5_direct_text_accepted_sum_still_rejects(self):
        """A direct text argument to these four functions is fine; SUM/MIN/MAX/AVERAGE/COUNT keep giving #VALUE! for one."""
        self.assertEqual(calc('LEN("x")'), D(1))
        self.assertEqual(calc('CONCAT("x")'), "x")
        self.assertEqual(calc('SUM("x")'), VALUE)

    def test_g6_arity(self):
        """LEN/UPPER/LOWER take exactly 1 argument, else #VALUE!; CONCAT takes any number."""
        for src in ("LEN()", 'LEN("a","b")', 'UPPER("a","b")', "LOWER()"):
            with self.subTest(src=src):
                self.assertEqual(calc(src), VALUE)

    def test_g7_errors_propagate(self):
        """Any ErrorValue among the arguments (including inside a range) is returned as that error."""
        self.assertEqual(calc("LEN(1/0)"), DIV0)
        self.assertEqual(calc('CONCAT("a", 1/0)'), DIV0)
        s = Sheet()
        s.set("A1", "=1/0")
        s.set("B1", "=CONCAT(A1:A2)")
        self.assertEqual(s.get("B1"), DIV0)
