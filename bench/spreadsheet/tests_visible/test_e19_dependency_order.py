import unittest

from sheet.sheet import Sheet


class TestE19DependencyOrder(unittest.TestCase):
    def test_dependents_direct(self):
        s = Sheet()
        s.set("A1", "1")
        s.set("A2", "=A1+1")
        self.assertEqual(s.dependents("A1"), {"A2"})

    def test_dependents_empty(self):
        s = Sheet()
        s.set("A1", "1")
        self.assertEqual(s.dependents("A1"), set())

    def test_recalc_order_simple_chain(self):
        s = Sheet()
        s.set("A1", "1")
        s.set("A2", "=A1+1")
        s.set("A3", "=A2+1")
        self.assertEqual(s.recalc_order(), ["A2", "A3"])

    def test_cycle_excluded(self):
        s = Sheet()
        s.set("A1", "=B1")
        s.set("B1", "=A1")
        self.assertEqual(s.recalc_order(), [])
