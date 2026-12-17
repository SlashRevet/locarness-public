"""PROVE-1 proofs for E12 (IF). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.calc import calc
from sheet.errors import ErrorValue
from sheet.sheet import Sheet


class ProveE12(unittest.TestCase):
    def test_g1_branches(self):
        """IF(cond, then, else): a nonzero number selects then, zero selects else."""
        self.assertEqual(calc("IF(5,7,8)"), D(7))
        self.assertEqual(calc("IF(0,7,8)"), D(8))
        self.assertEqual(calc("IF(-1,7,8)"), D(7))

    def test_g2_arity(self):
        """Exactly 3 arguments, else #VALUE!."""
        self.assertEqual(calc("IF(1,2)"), ErrorValue("#VALUE!"))
        self.assertEqual(calc("IF(1,2,3,4)"), ErrorValue("#VALUE!"))

    def test_g3_condition_errors_and_text(self):
        """cond is evaluated first: an ErrorValue there is returned as-is; text there gives #VALUE!."""
        self.assertEqual(calc("IF(1/0,1,2)"), ErrorValue("#DIV/0!"))
        s = Sheet()
        s.set("A1", "x")
        s.set("B1", "=IF(A1,1,2)")
        self.assertEqual(s.get("B1"), ErrorValue("#VALUE!"))

    def test_g4_lazy(self):
        """IF is LAZY: only the selected branch is evaluated, so IF(1, 1, 1/0) is 1."""
        self.assertEqual(calc("IF(1,1,1/0)"), D(1))
        self.assertEqual(calc("IF(0,1/0,2)"), D(2))
