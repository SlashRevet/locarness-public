# domain: proof  (MAP-2: a goal's question is the proof's source)
"""D-217: a goal as a question record, and the test and the sentence rendered from it.

`question.py` the record (TOML, one file per item) and its check without running anything; `kinds.py` one unit per kind (answer, does, reach,
keeps) behind one interface; `styles.py` one unit per language (Rust `#[test]`, Python unittest) that `lang.Language` carries; `render.py` joins
them: one record gives the test and the sentence a person confirms. The fill step (dark): `reply.py` the reply's schema and reader, `prompt.py` what the
model is told, `definitions.py` the signatures and types it is shown, `checks.py` the check command's result and its readers, `conventions.py` what each field becomes in a rendered file, `requests.py` an item's request from its document, `tree.py` the start state's sources from a commit, `dump.py` a record as TOML, `fill.py` the call, the checks and the one repair. The rendered file is a proof file as PROVE-1 reads them (`proofs.goals_of`).
"""
from .question import Expect, Question, QuestionFile, Value, check, load, parse
from .render import Rendered, render, render_for
from .fill import FillConfig, FillResult, fill
from .reply import Stub

__all__ = ["FillConfig", "FillResult", "Stub", "fill", "Expect", "Question", "QuestionFile", "Rendered", "Value", "check", "load", "parse", "render", "render_for"]
