"""PROVE-1 proofs for E08 (cycles and precedents). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.errors import ErrorValue
from sheet.sheet import Sheet

CYCLE = ErrorValue("#CYCLE!")


class ProveE08(unittest.TestCase):
    def test_g1_direct_cycle(self):
        """A cell whose formula depends on itself directly evaluates to #CYCLE!."""
        s = Sheet()
        s.set("B2", "=B2*2")
        self.assertEqual(s.get("B2"), CYCLE)

    def test_g2_indirect_cycle_but_not_a_diamond(self):
        """A cell whose formula depends on itself through other cells evaluates to #CYCLE!; a cell referenced twice without a cycle (A1 -> B1 -> D1 and A1 -> C1 -> D1) is NOT a cycle."""
        s = Sheet()
        s.set("A1", "=B1+1")
        s.set("B1", "=C1+1")
        s.set("C1", "=A1+1")
        for ref in ("A1", "B1", "C1"):
            self.assertEqual(s.get(ref), CYCLE)
        d = Sheet()
        d.set("D1", "1")
        d.set("B1", "=D1+1")
        d.set("C1", "=D1+2")
        d.set("A1", "=B1+C1")
        self.assertEqual(d.get("A1"), D(5))

    def test_g3_users_of_a_cycle_cell(self):
        """Cells that use such a cell get #CYCLE! through normal error propagation."""
        s = Sheet()
        s.set("A1", "=B1")
        s.set("B1", "=A1")
        s.set("C1", "=A1*2+1")
        self.assertEqual(s.get("C1"), CYCLE)

    def test_g4_precedents(self):
        """precedents(ref): the names of the cells the formula refers to directly; empty for a number, text, or empty cell."""
        s = Sheet()
        s.set("C1", "=A2*B3")
        s.set("A2", "1")
        s.set("B3", "hello")
        self.assertEqual(s.precedents("C1"), {"A2", "B3"})
        self.assertEqual(s.precedents("A2"), set())
        self.assertEqual(s.precedents("B3"), set())
        self.assertEqual(s.precedents("Z9"), set())
