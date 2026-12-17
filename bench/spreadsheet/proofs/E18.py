"""PROVE-1 proofs for E18 (undo and redo). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.errors import SheetSyntaxError
from sheet.sheet import Sheet


class ProveE18(unittest.TestCase):
    def test_g1_undo_reverts_set_including_clear(self):
        """undo() reverts the most recent not-yet-undone set (including one that cleared a cell), restoring the cell to what it held before."""
        s = Sheet()
        s.set("A1", "1")
        s.set("A1", "2")
        self.assertTrue(s.undo())
        self.assertEqual(s.get("A1"), D(1))
        s.set("A1", "")
        self.assertTrue(s.undo())
        self.assertEqual(s.raw("A1"), "1")

    def test_g2_copy_is_one_step(self):
        """A copy call is exactly one undo step."""
        s = Sheet()
        s.set("A1", "5")
        s.copy("A1", "B1")
        self.assertTrue(s.undo())
        self.assertEqual(s.raw("B1"), "")
        self.assertEqual(s.raw("A1"), "5")

    def test_g3_nothing_to_undo(self):
        """undo() returns False and changes nothing if there is no change left to undo."""
        self.assertFalse(Sheet().undo())
        s = Sheet()
        s.set("A1", "1")
        s.undo()
        self.assertFalse(s.undo())
        self.assertEqual(s.raw("A1"), "")

    def test_g4_redo(self):
        """redo() re-applies the most recently undone change; False if there is nothing to redo."""
        s = Sheet()
        s.set("A1", "1")
        s.undo()
        self.assertTrue(s.redo())
        self.assertEqual(s.get("A1"), D(1))
        self.assertFalse(s.redo())

    def test_g5_failed_set_not_recorded(self):
        """A set that raises SheetSyntaxError creates no undo step and does not affect what a later undo() reverts."""
        s = Sheet()
        s.set("A1", "1")
        with self.assertRaises(SheetSyntaxError):
            s.set("A1", "=1+")
        self.assertTrue(s.undo())
        self.assertEqual(s.raw("A1"), "")

    def test_g6_new_change_discards_redo(self):
        """set or copy on ANY cell after undo() discards the entire redo history."""
        s = Sheet()
        s.set("A1", "1")
        s.undo()
        s.set("B1", "9")
        self.assertFalse(s.redo())
        s.set("A1", "1")
        s.undo()
        s.copy("B1", "C1")
        self.assertFalse(s.redo())
