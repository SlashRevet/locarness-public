"""PROVE-1 proofs for E19 (dependents and recalculation order). Every value below comes from the item's request text."""
import unittest

from sheet.sheet import Sheet


class ProveE19(unittest.TestCase):
    def test_g1_dependents(self):
        """dependents(ref): cells whose formula refers to ref directly, as a plain reference or as part of a Range; empty set otherwise."""
        s = Sheet()
        s.set("A1", "1")
        s.set("A2", "=A1+1")
        s.set("A3", "=SUM(A1:A2)")
        self.assertEqual(s.dependents("A1"), {"A2", "A3"})
        self.assertEqual(s.dependents("A3"), set())

    def test_g2_only_formula_cells(self):
        """recalc_order lists every cell that holds a formula, and nothing else."""
        s = Sheet()
        s.set("A1", "1")
        s.set("A2", "=A1")
        self.assertEqual(s.recalc_order(), ["A2"])

    def test_g3_after_every_formula_it_depends_on(self):
        """Each cell comes after every OTHER formula cell its formula directly or transitively depends on."""
        s = Sheet()
        s.set("C3", "1")
        s.set("B2", "=C3+1")
        s.set("A1", "=B2+1")
        self.assertEqual(s.recalc_order(), ["B2", "A1"])

    def test_g4_cycles_left_out(self):
        """A formula cell in a dependency cycle, or depending on one, is left out of the list entirely."""
        s = Sheet()
        s.set("A1", "=B1")
        s.set("B1", "=A1")
        s.set("C1", "=A1+1")
        s.set("D1", "=5*2")
        self.assertEqual(s.recalc_order(), ["D1"])

    def test_g5_self_reference_is_a_cycle(self):
        """A cell whose formula depends on itself directly is a cycle (E08), so it is left out."""
        s = Sheet()
        s.set("A1", "=A1*2")
        s.set("B1", "=2+2")
        self.assertEqual(s.recalc_order(), ["B1"])

    def test_g6_ties_by_row_then_column(self):
        """Among cells with no ordering constraint, ties are broken by row, then by column (A1 before B1 before A2)."""
        s = Sheet()
        s.set("B1", "=1")
        s.set("A2", "=2")
        s.set("A1", "=3")
        self.assertEqual(s.recalc_order(), ["A1", "B1", "A2"])
