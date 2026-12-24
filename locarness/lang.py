"""D-108: the language of a run, chosen once from the item's acceptance command: which digest reads a check's output, where the
goals live and how they are read, which commands prove them, and which of the harness's checks are live on this project.

The Python instance is today's behaviour, value for value (the unittest digest, `tests_proof/`, the regression proofs). The Rust
instance is the second: the `cargo test` digest, goals as `tests/goals_*.rs` run by `cargo test --test …`, the project's own tests
as the regression (the acceptance runs them), the edit checks and the contract reader named as silent (`limits_line`, shown with
the project conventions) because they read Python only (D-098, R-212). A behaviour variant is a unit behind this interface, never
a flag branching in several places (the structure rule).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import proofs as _py_proofs
from . import testreport as _py_report
from . import testreport_cargo as _cargo_report
from .goalq.styles import PYTHON_STYLE, RUST_STYLE, TestStyle
from .proofs import Goal


@dataclass(frozen=True)
class Language:
    name: str
    proof_dir: str  # where the goals live in the workspace
    proof_glob: str  # the goals files there
    regress_dir: str | None  # earlier items' proofs (Python); None: the acceptance already runs the project's tests
    regress_cmd: str | None
    digest: Callable[..., str]  # (code, output, label=None, cmd=None, newly=frozenset(), since="") -> text
    failure_lines: Callable[[str], list[str]]
    failure_ids: Callable[[str], list[str]]
    parse_statuses: Callable[[str], dict[str, str]]
    edit_checks_live: bool  # D-098's parse and method checks read the edited file
    contracts_live: bool  # contracts.py and the mini-map's definitions read the code
    limits_line: str  # shown with the project conventions when something is silent on this project; "" when nothing is
    source_suffixes: tuple[str, ...] = (".py",)  # D-116: the language's source files (ranked before assets and docs)
    test_style: TestStyle = PYTHON_STYLE  # D-217: how a goal's question is written as this language's test file

    # `own` (D-125): the item's own goals file, workspace-relative, when the item names one (D-124); then it alone is the
    # goals, and every other goals file is an earlier item's, kept green by the acceptance and frozen, never this item's goal.
    # "" = every goals file in the proof folder (before D-125; the benchmark installs one proof file per item).

    def goals_in(self, ws: Path, own: str = "") -> list[Goal]:
        if own:
            return _py_proofs.goals_of(ws / own)  # GOALS-own: the item's own goals file alone
        return _py_proofs.goals_in(ws, self.proof_dir, self.proof_glob)

    def goal_paths(self, ws: Path, own: str = "") -> list[str]:
        """The goals files, workspace-relative (shown to the model and proven): the item's own, else every one."""
        if own:
            return [own]  # GOALS-own-proven: the proof command runs the item's own goals file alone
        return [p.relative_to(ws).as_posix() for p in sorted((ws / self.proof_dir).glob(self.proof_glob))]

    def show_paths(self, ws: Path, own: str = "") -> list[str]:
        """What the prove hook shows: the item's own goals file; else Python's whole proof folder (as before) and Rust's goals
        files alone (the project's other tests sit in the same folder and are not the goals)."""
        if own:
            return [own]  # GOALS-own-shown: only the item's own goals file is shown whole
        return [self.proof_dir] if self.name == "python" else self.goal_paths(ws)

    def is_frozen(self, path: str, ws: Path) -> bool:
        """An edit the prove hook refuses: under the proof folders (Python) or of any goals file (Rust; an earlier item's
        too, D-125)."""
        if self.name == "python":
            return Path(path).parts[:1] in ((self.proof_dir,), (self.regress_dir,))
        return path in self.goal_paths(ws)

    @property
    def goals_where(self) -> str:
        """Where the frozen goals files are (the frozen line names them all)."""
        return f"{self.proof_dir}/" if self.name == "python" else f"{self.proof_dir}/{self.proof_glob}"

    def goals_label(self, own: str = "") -> str:
        """Where this item's goals are, for the goals heading: its own file, else `goals_where`."""
        return own or self.goals_where

    def spec(self, spec: str) -> str:
        """The project conventions the prompt shows, with this language's limits line when it has one (D-108 unit 5)."""
        return "\n\n".join(s for s in (spec.strip(), self.limits_line) if s)  # LANG-limits: a silent check is named to the model

    def proof_cmd(self, ws: Path, own: str = "") -> str:
        """The command that proves the goals: Python's fixed discover; Rust's `cargo test` of the goals files only (the item's
        own when it names one; the acceptance runs every other test, earlier goals included)."""
        if self.name == "python":
            return _py_proofs.PROOF_CMD
        targets = " ".join(f"--test {Path(p).stem}" for p in self.goal_paths(ws, own))
        return f"cargo test --offline {targets}".rstrip()


def _py_ids(output: str) -> list[str]:
    return [f"{f.where}.{f.name}" for f in _py_report.failures(output)]


PYTHON = Language(
    name="python", proof_dir=_py_proofs.PROOF_DIR, proof_glob="test_*.py", regress_dir=_py_proofs.REGRESS_DIR,
    regress_cmd=_py_proofs.REGRESS_CMD, digest=_py_report.digest, failure_lines=_py_report.failure_lines, failure_ids=_py_ids,
    parse_statuses=_py_proofs.parse_statuses, edit_checks_live=True, contracts_live=True, limits_line="",
)
RUST = Language(
    name="rust", proof_dir="tests", proof_glob="goals_*.rs", regress_dir=None, regress_cmd=None,
    digest=_cargo_report.digest, failure_lines=_cargo_report.failure_lines, failure_ids=_cargo_report.failure_ids,
    parse_statuses=_cargo_report.parse_statuses, edit_checks_live=False, contracts_live=False, source_suffixes=(".rs",), test_style=RUST_STYLE,
    limits_line=("On this project the harness's edit checks and its reader of signatures and callers are silent (they read "
                 "Python only): the compiler is the check, and `cargo test` builds before it tests."),
)
LANGUAGES = {l.name: l for l in (PYTHON, RUST)}


def language_for(accept_cmd: str) -> Language:
    """The run's language from its acceptance command: `cargo …` is Rust, everything else Python (today's default)."""
    return RUST if accept_cmd.strip().startswith("cargo ") else PYTHON  # LANG-choose: a cargo acceptance makes a Rust run


__all__ = ["LANGUAGES", "Language", "PYTHON", "RUST", "language_for"]
