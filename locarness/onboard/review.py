"""ONBOARD-1 unit 7 (D-107, R-212, R-268): the review list, and the known limits as records.

What the owner looks at after the initial run: the domains to name, the code modules no finding touches, the
candidates to confirm or reject by source, and the limits the harness has on this project: R-212's three (the mini-map
takes names from backticks, D-098's checks and the signature reader are Python-only, INV-1's listed folder is `tests/`)
plus the sandbox's toolchain and the test digest's format. Each limit is an `EV` record; each review item a `Q` record,
so the planner later slices with them in view.
"""
from __future__ import annotations

from ..lang import PYTHON, language_for
from ..store import Store
from .domains import DOMAINS_FILE, Proposal
from .inventory import Inventory
from .profile import Profile
from .report import ONBOARD_TAG
from ..sandbox import RUST_SANDBOX_IMAGE, SANDBOX_IMAGE
from .shape import Shape

SANDBOX_TOOLS = {"python3", "node", "npm", "gcc", "make", "git"}  # read from the image on 2026-10-11 (D-107)
TOOL_FOR = {"python": "python3", "rust": "cargo", "go": "go", "java": "javac", "typescript": "node", "javascript": "node",
            "c": "gcc", "c++": "g++", "c#": "dotnet", "kotlin": "kotlinc", "swift": "swiftc", "ruby": "ruby", "lua": "lua"}
LIST_CAP = 20


def limits(shape: Shape, profile: Profile) -> list[str]:
    """The harness's limits on this project, each a sentence naming the mechanism and what it means here."""
    main = shape.main_language
    out = ["MAP-9 takes the task's names from backticked words in the request; a real ticket may have none (R-212)"]
    if main != "python":
        out.append(f"D-098's edit checks and contracts.py (signatures, callers, the mini-map's second source) read Python only: silent for {main or 'this project'}")  # ONBOARD-1 unit 7: the Python-only limit
    cmd = profile.test_command
    if cmd and language_for(cmd) is PYTHON and not cmd.startswith("python3 -m unittest"):  # D-108: cargo has its own digest
        out.append(f"the test digest (testreport.py) reads unittest -v output; `{cmd}` output reaches the model raw and LOOP-2b's digest will not parse it")
    tool = TOOL_FOR.get(main or "", None)
    if tool and tool not in SANDBOX_TOOLS:
        out.append(f"the sandbox image {SANDBOX_IMAGE} has no {tool}: " + (
            f"name {RUST_SANDBOX_IMAGE} under [sandbox] image in .locarness/config.toml, vendor the crates in the workspace copy and warm it (D-108)"
            if tool == "cargo" else "the project's tests cannot run in it until an image carries it"))
    if shape.test_dirs and shape.test_dirs[0] != "tests":
        out.append(f"INV-1's listed folder is tests/ by the bench; here the tests live under {shape.test_dirs[0]}/: set list_roots")
    return out


def untouched_modules(proposal: Proposal, inv: Inventory) -> list[str]:
    touched = {f for finding in inv.findings for f in finding.files}
    return [m for g in proposal.groups for m in g if m not in touched] + [m for m in proposal.uncovered if m not in touched]


def review_lines(proposal: Proposal, inv: Inventory, shape: Shape, profile: Profile, pending: dict[str, int] | None = None) -> list[str]:
    """The review list. `pending` is what the store still holds `open` per source after this run (D-216 part 5: a second run keeps the
    owner's answers, so the count is what waits, not what was found); without it the inventory's own counts."""
    c = inv.counts if pending is None else pending
    untouched = untouched_modules(proposal, inv)
    lines = []
    if proposal.groups:
        lines.append(f"name the {len(proposal.groups)} proposed domains in {DOMAINS_FILE} (tags: {', '.join(proposal.tags)})")
    if proposal.uncovered:
        lines.append(f"{len(proposal.uncovered)} code files are in no proposed domain (not in the graph): {', '.join(proposal.uncovered[:LIST_CAP])}")
    lines.append(f"{len(untouched)} code modules no finding touches" + (f": {', '.join(untouched[:LIST_CAP])}" if untouched else ""))
    waiting = sum(v for k, v in c.items() if k not in ("user", "codified"))
    lines.append(f"confirm or reject {waiting} candidates: {c.get('test', 0)} test files, {c.get('git', 0)} from git, {c.get('comment', 0)} comment blocks "
                 f"(`lc candidates` lists them by group, `lc candidates confirm --source test --write` answers a group at once; `lc status D-### active|rejected` one)"
                 if waiting else "no candidates wait for an answer (the answers of an earlier run are kept, D-216)")
    return lines + [f"limit: {x}" for x in limits(shape, profile)]


def write_review(store: Store, lines: list[str]) -> list[str]:
    """Review items as open `Q` records, limits as active `EV` records; the ids in order."""
    ids = []
    for line in lines:
        if line.startswith("limit: "):
            ids.append(store.add_record("EV", line[7:][:200], line[7:], domains=[ONBOARD_TAG], author="code", status="active"))
        else:
            ids.append(store.add_record("Q", line[:200], line, domains=[ONBOARD_TAG], author="code", status="open"))
    return ids


__all__ = ["LIST_CAP", "SANDBOX_IMAGE", "SANDBOX_TOOLS", "TOOL_FOR", "limits", "review_lines", "untouched_modules", "write_review"]
