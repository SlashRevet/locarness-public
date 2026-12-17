"""PROVE-1 proofs for E15 (absolute references). Every value below comes from the item's request text."""
import unittest
from decimal import Decimal as D

from sheet.ast import Ref
from sheet.errors import SheetSyntaxError
from sheet.parser import parse
from sheet.sheet import Sheet
from sheet.tokens import tokenize


class ProveE15(unittest.TestCase):
    def test_g1_three_absolute_shapes(self):
        """$A$1, $A1, A$1: a `$` before the column letters and/or before the row number marks that part absolute."""
        self.assertEqual(parse("$B$2"), Ref(1, 1, True, True))
        self.assertEqual(parse("$B2"), Ref(1, 1, True, False))
        self.assertEqual(parse("B$2"), Ref(1, 1, False, True))

    def test_g2_evaluates_like_plain(self):
        """They evaluate exactly like the equivalent plain reference."""
        s = Sheet()
        s.set("A1", "5")
        s.set("B1", "=A$1+$A1")
        self.assertEqual(s.get("B1"), D(10))

    def test_g3_ref_defaults(self):
        """Ref gains col_abs and row_abs with default False; a plain reference still parses to Ref(0, 0)."""
        self.assertEqual(Ref(0, 0), Ref(0, 0, False, False))
        self.assertEqual(parse("A1"), Ref(0, 0))
        self.assertFalse(parse("A1").col_abs or parse("A1").row_abs)

    def test_g4_token_keeps_dollars_other_shapes_still_raise(self):
        """A REF token's text keeps any `$` signs verbatim, upper-casing only the letters ($a$1 -> $A$1); a `$` that does not form one of the three absolute shapes still raises SheetSyntaxError (a lone `$`, or `$` before more than 3 column letters)."""
        self.assertEqual([(t.kind, t.text) for t in tokenize("$a$1")], [("REF", "$A$1")])
        self.assertEqual(tokenize("a$1")[0].text, "A$1")
        for bad in ("$", "$AAAA1", "$1"):
            with self.subTest(bad=bad), self.assertRaises(SheetSyntaxError):
                tokenize(bad)
