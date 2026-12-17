import unittest
from decimal import Decimal as D

from sheet.sheet import Sheet


class TestE18UndoRedo(unittest.TestCase):
    def test_undo_reverts_set(self):
        s = Sheet()
        s.set("A1", "1")
        s.set("A1", "2")
        self.assertTrue(s.undo())
        self.assertEqual(s.get("A1"), D(1))

    def test_redo_reapplies(self):
        s = Sheet()
        s.set("A1", "1")
        s.undo()
        self.assertTrue(s.redo())
        self.assertEqual(s.get("A1"), D(1))

    def test_undo_nothing_returns_false(self):
        self.assertFalse(Sheet().undo())

    def test_new_set_clears_redo(self):
        s = Sheet()
        s.set("A1", "1")
        s.undo()
        s.set("A1", "9")
        self.assertFalse(s.redo())
