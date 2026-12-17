"""Benchmark kit: staged reference builds, item workspaces, and hidden-test scoring (PLAN.md §24).

The reference implementation is one source tree with stage markers, so every start state is
generated rather than copied by hand:

    #@ file-since E05          first line: the file exists from stage E05 on
    #@ when since E06          the block is active from E06 on
    #@ when until E06          active before E06 (lines are written as '#|' comments)
    #@ when range E06 E09      active from E06 up to, not including, E09
    #@ end

Lines prefixed '#|' are blocks that are inactive in the final stage; the build uncomments them
when they are active.

Blocks do NOT nest: a `when` must be closed by `end` before the next `when`. Nesting would need a
stack; instead the renderer refuses it with the file and line (D-038 A), because a flat flag would
silently render wrong code. Express an inner condition as its own `range`. `check_reference()` proves every hidden test passes on its own stage and
fails on the stage before, so no test is vacuous.
"""
from __future__ import annotations

import ast
import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path

from locarness.sandbox import run_in_sandbox

BENCH_ROOT = Path(__file__).parent
TEST_CMD = "python3 -m unittest discover -s tests -t ."
_HIDDEN_CMD = "python3 -m unittest discover -s tests_hidden -t . -v"
_MARK = re.compile(r"^#@ (file-since|when|end)\b ?(.*)$")
# unittest -v line: "test_x (tests_hidden.test_e01_tokens_hidden.TestTokens.test_x) ... ok"
# (test methods must not have docstrings, or -v prints them on the line instead)
_RESULT = re.compile(r"^(test\w+) \(([\w.]+)\) \.\.\. (ok|FAIL|ERROR|skipped.*)$", re.M)


@dataclass(frozen=True)
class Item:
    id: str
    domain: str
    title: str
    request: str
    visible: str  # file name in tests_visible/
    hidden: str  # file name in tests_hidden/
    set: str = ""  # "regression" (stays green: shows side effects of a change) or "probe" (hard, tagged)
    probes: str = ""  # for probe items: the weakness it probes, from a failure read in full
    # D-082: earlier goals this request overrides ("E01:test_g4_other_characters_raise"); they leave the
    # regression proofs from this item on. Declared from the request text, so the regression set stays fair.
    supersedes: tuple[str, ...] = ()
    profile: str = ""  # D-112: the record's verdict for this item ("arm" | "think"); "" = the rule on its shape decides under --profiles

    @property
    def n(self) -> int:
        return stage_no(self.id)


HIDDEN_ABSENT = ("the hidden tests are not part of this repository: this score is the visible tests, the goals and the regression proofs, "
                 "and no run here is scored fully right (D-214)")


def hidden_text(entry: dict) -> str:
    """What a printed line says of the hidden tests: `hidden 9/9`, or, when this repository has none, that they are absent."""
    if entry.get("hidden_total") is None:
        return "hidden tests: not part of this repository"
    return f"hidden {entry['hidden_passed']}/{entry['hidden_total']}"


def count_tests(path: Path) -> int:
    """Number of test methods in a unittest file."""
    tree = ast.parse(path.read_text())
    return sum(
        1
        for cls in tree.body
        if isinstance(cls, ast.ClassDef)
        for fn in cls.body
        if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test")
    )


def stage_no(stage: str) -> int:
    return int(stage.lstrip("E"))


class Project:
    """One benchmark project: bench/<name>/ with SPEC.md, items.toml, ref/, tests_*/."""

    def __init__(self, name: str = "spreadsheet"):
        self.root = BENCH_ROOT / name
        self.spec = (self.root / "SPEC.md").read_text()
        data = tomllib.loads((self.root / "items.toml").read_text())
        self.items = [Item(**{**it, "supersedes": tuple(it.get("supersedes", ()))}) for it in data["item"]]
        self.by_id = {it.id: it for it in self.items}

    # -- reference builds ----------------------------------------------------------------------
    def build_stage(self, stage: int, dest: Path) -> None:
        """Write the reference package as it is after item `stage` (0 = before the first item)."""
        src = self.root / "ref"
        for path in sorted(src.rglob("*.py")):
            text = _render(path.read_text(), stage, str(path.relative_to(src)))
            if text is None:
                continue
            out = dest / path.relative_to(src)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text)

    # -- workspaces ----------------------------------------------------------------------------
    def make_workspace(self, item: Item, dest: Path) -> None:
        """Start state for `item`: the reference after the previous item + visible tests so far."""
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        self.build_stage(item.n - 1, dest)
        tests = dest / "tests"
        tests.mkdir()
        (tests / "__init__.py").write_text("")
        for it in self.items:
            if it.n <= item.n:
                shutil.copy(self.root / "tests_visible" / it.visible, tests / it.visible)

    @property
    def has_hidden_tests(self) -> bool:
        """False in the public tree (D-214): the hidden tests are never exported."""
        return (self.root / "tests_hidden").is_dir()

    def score(self, item: Item, workspace: Path, scratch: Path) -> dict:
        """Run the hidden tests of `item` and of all earlier items against a copy of `workspace`. Without a `tests_hidden/` folder
        (the public tree) there is nothing to run: the counts are None and the score says so (`hidden_note`)."""
        if not self.has_hidden_tests:
            return {"hidden_total": None, "hidden_passed": None, "regressions": [], "timed_out": False, "crashed": False,
                    "output_tail": "", "hidden_note": HIDDEN_ABSENT}
        if scratch.exists():
            shutil.rmtree(scratch)
        shutil.copytree(workspace, scratch)
        hidden = scratch / "tests_hidden"
        hidden.mkdir()
        (hidden / "__init__.py").write_text("")
        for it in self.items:
            if it.n <= item.n:
                shutil.copy(self.root / "tests_hidden" / it.hidden, hidden / it.hidden)
        res = run_in_sandbox(_HIDDEN_CMD, scratch, timeout=120)
        own = Path(item.hidden).stem
        results = _RESULT.findall(res.output)
        mine = [r for r in results if own in r[1].split(".")]
        earlier = [r for r in results if own not in r[1].split(".")]
        # The total comes from the test file itself, so a module that fails to import scores 0/N.
        return {
            "hidden_total": count_tests(self.root / "tests_hidden" / item.hidden),
            "hidden_passed": sum(1 for r in mine if r[2] == "ok"),
            "regressions": sorted(f"{r[1]}.{r[0]}" for r in earlier if r[2] != "ok"),
            "timed_out": res.timed_out,
            "crashed": not results,  # import error or timeout: nothing ran
            "output_tail": res.output[-3000:],
        }

    def _visible_only(self, item: Item, ws: Path) -> list[str]:
        """The self-check of a tree without hidden tests: the visible tests pass on the reference after the item."""
        shutil.rmtree(ws / "sheet")
        self.build_stage(item.n, ws)
        vis = run_in_sandbox(TEST_CMD, ws, timeout=120)
        return [] if vis.exit_code == 0 else [f"{item.id}: visible tests fail on the reference\n{vis.output[-1500:]}"]

    # -- self-check ----------------------------------------------------------------------------
    def check_reference(self, work: Path) -> list[str]:
        """Return a list of problems; empty means the kit is sound."""
        problems = []
        for item in self.items:
            ws = work / f"{item.id}-ws"
            self.make_workspace(item, ws)
            start = self.score(item, ws, work / f"{item.id}-before")
            if not self.has_hidden_tests:
                problems += self._visible_only(item, ws)
                continue
            if start["hidden_passed"] == start["hidden_total"]:
                problems.append(f"{item.id}: hidden tests already pass on the start state")
            elif start["hidden_passed"]:
                # not a problem: partial credit is possible; reported so weak tests are visible
                print(f"note: {item.id}: {start['hidden_passed']}/{start['hidden_total']} hidden tests pass before the item")
            if start["regressions"]:
                problems.append(f"{item.id}: start state fails earlier hidden tests {start['regressions']}")
            # the solved state: the reference after this item
            shutil.rmtree(ws / "sheet")
            self.build_stage(item.n, ws)
            vis = run_in_sandbox(TEST_CMD, ws, timeout=120)
            if vis.exit_code != 0:
                problems.append(f"{item.id}: visible tests fail on the reference\n{vis.output[-1500:]}")
            done = self.score(item, ws, work / f"{item.id}-after")
            if done["hidden_passed"] != done["hidden_total"] or done["regressions"]:
                problems.append(f"{item.id}: reference fails hidden tests\n{done['output_tail']}")
        return problems


def _render(text: str, stage: int, name: str = "<ref>") -> str | None:
    """Apply the stage markers; None if the file does not exist yet at `stage`.

    Raises ValueError on a nested or unclosed `when` block, or an `end` without one (D-038 A).
    """
    out: list[str] = []
    active = True
    open_at: int | None = None  # line number of the `when` that is still open
    for lineno, line in enumerate(text.splitlines(keepends=True), start=1):
        m = _MARK.match(line.rstrip("\n"))
        if not m:
            if active:
                out.append(line[2:] if line.startswith("#|") else line)
            continue
        kind, arg = m.groups()
        if kind == "file-since":
            if stage < stage_no(arg):
                return None
        elif kind == "when":
            if open_at is not None:
                raise ValueError(f"{name}:{lineno}: nested `when` (the block opened at line {open_at} is not closed); markers do not nest")
            open_at = lineno
            parts = arg.split()
            if parts[0] == "since":
                active = stage >= stage_no(parts[1])
            elif parts[0] == "until":
                active = stage < stage_no(parts[1])
            elif parts[0] == "range":
                active = stage_no(parts[1]) <= stage < stage_no(parts[2])
            else:
                raise ValueError(f"bad marker: {line!r}")
        else:  # end
            if open_at is None:
                raise ValueError(f"{name}:{lineno}: `end` without an open `when`")
            open_at = None
            active = True
    if open_at is not None:
        raise ValueError(f"{name}:{open_at}: `when` block is never closed")
    return "".join(out)
