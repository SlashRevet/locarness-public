# How the initial run works (ONBOARD-1, D-107)

The first contact with an existing project is one read-only run, like graphify's first build: it starts no work, makes
no model call, and records what it found, each finding with its source, for the owner to name and confirm. The
planner later takes the project's essence and its facts from these records (R-268), and the 27B model meets the project
through the mini-map and the vocabulary, never through this run's output directly (D-085).

Sibling walkthroughs: [HOW_A_RUN_WORKS.md](HOW_A_RUN_WORKS.md) (a work item's run), [HOW_THE_GRAPH_WORKS.md](HOW_THE_GRAPH_WORKS.md)
(the code graph). Design and criterion: D-107 in [DECISIONS.md](DECISIONS.md); the plan entry: PLAN §11 "ONBOARD-1".

## Running it

```bash
cd /path/to/the/project
lc start --initial        # the initial run; writes .locarness/ and graphify-out/, nothing else
lc start                  # every later start: refuses without an initial run (the rest is not built yet)
```

The run ends by showing goal 1's door (D-127, step 6): which hooks would let Claude Code see this project's decisions where they
apply, and the two commands, one that shows the file and one that writes it. The initial run itself never writes
`.claude/settings.json`: writing is the owner's word, per project. The ending, as printed on a throwaway copy of a small repository
(the report above it is cut), without the hooks and, after `lc hooks install --write`, with them:

```
.locarness/onboard.json written in 0.1 s; name the domains, then confirm or reject the candidates

The door for Claude Code (D-127): hooks that put this project's decisions in front of Claude where they apply. Not in this project yet; they are:
  - SessionStart (when a session starts): a short register of this project: its domains, its decisions, and `lc find`
  - PreToolUse (before Claude uses a tool: Read, Edit, Write, MultiEdit to read or edit a file; Grep, Glob to search; Bash, mcp__terminal__run_in_terminal to run a shell command): the decisions that govern the file Claude is about to touch (once per file per session), and where a searched name is defined
Show .claude/settings.json as it would become:   lc hooks install
Write it (your word, per project):     lc hooks install --write
The initial run itself writes only .locarness/ and graphify-out/.
```

```
.locarness/onboard.json written in 0.1 s; name the domains, then confirm or reject the candidates

The door for Claude Code (D-127) is installed in .claude/settings.json; `lc hooks uninstall --write` removes exactly its hooks.
```

From another directory: `LOCARNESS_WORKSPACE=/path/to/the/project lc start --initial`. A project whose decisions live
in a file of another shape names it before the run in `.locarness/config.toml` (`lc init` writes the defaults):

```toml
[decisions]
file = "docs/DECISION_LOG.md"
head = '^- \*\*(?P<id>D-\d+) · \[[^\]]*\] · [A-Z]+ · (?P<title>[^*]+)\*\*'   # names its (?P<id>…) group
```

## What one run did (a real Rust project, a Rust project, 2026-10-11)

```
files tracked: 148; languages: rust 87
test directories: tests
decision files: none found; commits: 6
project: a real Rust project; description: Offline-first universal log viewer with portable knowledge packs
entry points: a real Rust project; test command: cargo test
docs: 15 file(s), e.g. README.md
domain proposal: 14 groups (ui, config, issues, packs, imports, core, core2, domain, features, viewer, infra, src, src2, ui2); 0 code files uncovered
vocabulary: 1144 public symbols as sym: addresses
decisions from the user's file: 0 (no decision file)
candidates: 110 from tests, 1 of 1 commits with a reason, 45 of 45 comments with a reason

to review:
- name the 14 proposed domains in .locarness/DOMAINS.toml (tags: ui, config, issues, packs, …)
- 40 code modules no finding touches: app/src/domain/highlight/mod.rs, …
- confirm or reject 156 candidates: 110 from tests, 1 from git, 45 from comments (`lc status D-### active|rejected`)
- limit: MAP-9 takes the task's names from backticked words in the request; a real ticket may have none (R-212)
- limit: D-098's edit checks and contracts.py (signatures, callers, the mini-map's second source) read Python only: silent for rust
- limit: the test digest (testreport.py) reads unittest -v output; `cargo test` output reaches the model raw and LOOP-2b's digest will not parse it
- limit: the sandbox image locarness/sandbox:1 has no cargo: the project's tests cannot run in it until an image carries it

.locarness/onboard.json written in 0.9 s; name the domains, then confirm or reject the candidates
```

## Since D-216 (a git clone of a real Rust project, 2026-11-15)

One candidate per unit of meaning: 110 tests in 29 files are 29 candidates, 44 comment lines are 40 blocks, the commit is one.

```
candidates: 29 test files pinning 110 tests, 1 of 1 commits with a reason, 40 of 40 comment blocks with a reason
- confirm or reject 70 candidates: 29 test files, 1 from git, 40 comment blocks (`lc candidates` lists them by group, `lc candidates confirm --source test --write` answers a group at once; `lc status D-### active|rejected` one)
```

```
$ lc candidates
test: 29 candidates (open)
  answer them all: lc candidates confirm|reject --source test [--write]
  app/src/features/config/
    D-001  app/src/features/config/format_detect.rs: pinned by 4 tests: extension_wins_over_content, sniffs_ini_and_env_without_extension, rejects_log_lines, detects_xml_and_yaml
$ lc candidates confirm --source test --write
confirm: 29 candidates -> active
```

and a Read of that file then gets, from the door: `[DECISIONS for app/src/features/config/format_detect.rs] D-001 · [test] pinned by 4 tests: extension_wins_over_content, …`.

A test group also touches the source files its tests use (`uses.py`, R-865): a Rust test file by the module files of its `use` paths and by the files that define or `impl` what it imports, a Python one by its imports of the project's own modules. The door's line at such a file says where the tests are, `D-185 · [test] pinned from tests/viewer.rs by 6 tests: …`, and a second initial run adds the links to a group the store already has (one record event, status and text unchanged).

## The seven units, in order (`locarness/onboard/`)

| unit | module | what it reads | what it writes |
|---|---|---|---|
| 1 | `shape.py`, `profile.py` | the tracked files (`git ls-files`), languages by extension, test directories, decision files, the history's length; the manifest (Cargo.toml, pyproject.toml, package.json), the README's title and lead, entry points, the test command, the docs | two `EV` records |
| 2 | `graph.py` | `graphify update .` when the graph is missing or behind (every language graphify's extractors know) | `graphify-out/graph.json` |
| 3 | `domains.py` | the graph's modules outside the test files, grouped by community and edge cohesion (`domainmap.propose`) | `.locarness/DOMAINS.toml` with `state = "proposed"`, a tag per group from its folder, `name = ""` for the owner; an `EV` record |
| 4 | `vocab.py` | the public symbols: from the graph's nodes (any language), from `contracts.public_signatures` for Python | `.locarness/vocabulary.json`: `sym:<module>.<Name>` addresses with file, kind and proposed domain; an `EV` record |
| 5 | `inventory.py` and `src_user.py`, `src_tests.py`, `src_git.py`, `src_comments.py` | the owner's decision file (confirmed by being written, R-061); every test file as one candidate (D-216; Python tests by AST, Rust by `#[test]` wherever it sits, each test named in the candidate's body); commits whose message carries a reason word (the 500 most recent of them, the total reported); source comments with a reason word, a block of adjacent comment lines as one candidate (the first 2,000 blocks, the total reported) | `D` records: the user's `active`, author `user`; every candidate `open`, author `code`, body `source: <source> · <ref>`; `touches` links to the files |
| 6 | `report.py` | the report's sections | anchored blocks in the `onboard` domain (ANC-1), `evidence_for` links from each block to its records |
| 7 | `review.py` | the proposal, the inventory, the limits (R-212 plus the sandbox's toolchain and the digest's format) | `Q` records for the review items, `EV` records for the limits |

`run.py` calls them in this order and holds the guard: a snapshot of every file outside `.locarness/` and
`graphify-out/` before and after; a write elsewhere raises `OnboardError` naming the file (break check `ONBOARD-readonly`).
`.locarness/onboard.json` is the marker `lc start` looks for.

## What the owner does next

0. Decide about the door: `lc hooks install` shows the project's `.claude/settings.json` as it would become, `lc hooks install --write` writes it,
   `lc hooks uninstall --write` removes exactly the door's hooks (D-127).

1. Name the domains in `.locarness/DOMAINS.toml` and set `state = "named"` (MAP-2: code proposes, the owner names).
2. Confirm or reject candidates (D-216; a candidate binds nothing while `open`, the user's own entries are `active` already):
   `lc candidates` lists them by source, folder and file; `lc candidates confirm --source test` shows what confirming every test
   candidate would change, and `--write` writes it (selectors: `--source test|comment|git`, `--path` a file or folder, `--id D-###`;
   `reject` and `reopen` likewise; `lc status D-### active|rejected|open` still answers one). A second `lc start --initial` keeps
   every answer: a candidate is matched by its source and place, and only what is new arrives `open`.
3. Read the limits: on a project without Python, D-098's checks and the mini-map's second source are silent (the model is
   told so with the project conventions since D-108). For a Rust project D-108 answers the other two: `cargo test` has its
   own digest, and the Rust sandbox image carries cargo once the project's config names it (`[sandbox] image`), the crates
   vendored in the workspace copy and the copy warmed once; the review's limit lines say so since 2026-10-12. The run above
   is the 2026-10-11 record, before D-108.

## What it does not do

No model call, no plan item, no edit: the model's own later choices are `A-###` assumptions (R-061), never decisions.
Refreshing the findings by hash (MAP-4) and the behaviour on a second initial run are later decisions.
