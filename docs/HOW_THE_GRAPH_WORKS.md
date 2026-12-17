# How the graph works — decisions, code, anchors and hooks, stage by stage

The context mechanism of D-085, followed through its stages with real output from 2026-10-08. Each stage is
deterministic, checked alone, and has a command that shows its choice and why. Nothing is trusted as a whole
before each stage is confirmed alone. Sibling of [HOW_A_RUN_WORKS.md](HOW_A_RUN_WORKS.md).

## The whole in one picture

```
docs/DECISIONS.md ──(1) parse references──▶ Decision(symbols, files, drefs, anchors, plans, state)
        │                                            │
        │                             (2) resolve against the AST index of locarness/ bench/ spikes/ tests/ tools/
        │                                            ▼
        │                     _decision_graph/decisions/d_083.py   (one shim per decision, committed)
        │                       TYPE_CHECKING imports = the edges   ─(3) graphify extract . --code-only─▶ graphify-out/graph.json
        │                                            │
        ▼                                            ▼
 (4) the register: hooks, flags, states ──▶ SessionStart hook     (5) the lookups: decisions for a file or symbol ──▶ PreToolUse hook
                                            docs/RULE_MOMENTS.md ──▶ PostToolUse hook (moment rules)
```

The 27B model sees none of this. For the loop, the same knowledge arrives as code-built prompt content (the
mini-map, MAP-9, not built yet), never as a nudge: that model ignores notices (D-029).

## Stage 1 — references: what a decision names

`locarness/decision_graph.py`, `MarkdownLog.entries()` and `code_refs()`. An entry is `**D-083** · 2026-10-07 · … · *title*`
and everything until the next head. **Backticks are the contract:** a path (`locarness/testreport.py`), a dotted name
(`FileView.keep`: the name itself as a module path, the class, the member), a bare identifier with an underscore or a
capital (`run_tests`, `MarkdownLog`); an all-lowercase word (`done`, `replace`) is prose; a trailing slash is a folder.
Also read: other decisions (`D-072`), anchors (`PRIN-13`, `MAP-9`, `E08`), plan refs (`P2 step 7`, `PLAN.md §10.6`), and
the state marker `*State:* adopted`.

```
$ uv run python -c "from pathlib import Path; from locarness.decision_graph import *; d=[x for x in parse_decisions(MarkdownLog(Path('docs/DECISIONS.md'))) if x.id=='D-083'][0]; print(d.symbols, d.files, d.anchors, d.state)"
['FileView', 'FileView.keep', 'keep', 'result_clip', 'run_tests'] ['locarness/testreport.py'] ['E08', 'E09', 'E16', 'E19', 'PRIN-10', 'PRIN-13'] adopted
```

Check: `tests/test_decision_graph.py::test_backticks_are_the_contract`, and from D-087 on an entry that names no code
must say "no code" (`test_new_decisions_name_their_code_in_backticks_or_say_no_code`).

## Stage 2 — resolution: the three states

`Index` walks the AST of the five roots (every def and class, module-level names, dataclass fields, basenames).
`resolve()` turns each reference into one of three outcomes, deterministically:

| outcome | example | edge |
|---|---|---|
| implemented | `FileView` is a top-level class in `locarness/fileview.py` | `from locarness.fileview import FileView` |
| implemented | `keep` is a method, `result_clip` a dataclass field; `locarness/testreport.py` is a file | `from locarness import fileview`, `from locarness import run_types`, `from locarness import testreport` |
| planned gap | `P2 step 7` | `from _decision_graph.plan_items import P2_step_7` |
| unresolved | `run_tests` (an action name, not a symbol) | reported in the build output, never fatal |

```
$ uv run python tools/decision_graph.py build
86 decisions: 82 code edges, 8 plan edges, 24 with unresolved names, 50 naming no code
states: adopted 15, dark 3, measured 10, unmarked 55, withdrawn 3
  unresolved D-083: run_tests
```

The 50 that name no code are the early and the process decisions; they still link to anchors and other decisions.

## Stage 3 — shims and the graph

One file per decision, generated, committed, never imported at runtime:

```python
"""D-083 (2026-10-07) · amends D-072's result clip; the owner's reading rule"""
from __future__ import annotations
from typing import TYPE_CHECKING

STATE = "adopted"

if TYPE_CHECKING:  # imports are graph edges only; never executed
    from locarness.fileview import FileView
    from locarness import fileview
    from locarness import run_types
    from locarness import testreport
    from _decision_graph.anchors import E08      # … E09, E16, E19, PRIN_10
    from _decision_graph.anchors import PRIN_13
    from _decision_graph.decisions import d_072  # and d_082

class D_083:
    """Decision node D-083. Consumers are the TYPE_CHECKING imports above."""
```

`graphify extract . --code-only` (AST only, no API, one second here: 2,221 nodes, 5,483 edges, 140 communities) reads
them like any code. Where the edges land matters for a lookup: a top-level name becomes an edge of the **class node**
(`D_083 --uses--> FileView`), a module import an edge of the **file node** (`d_083.py --imports_from--> testreport.py`).

```
$ graphify explain "D_083" --graph graphify-out/graph.json
Node: D_083   Source: _decision_graph/decisions/d_083.py L24   Community: 21   Degree: 9
  --> FileView [uses]   --> PRIN_13 [uses]   --> PRIN_10 [uses]   --> E08, E09, E16, E19 [uses]
  <-- d_083.py [contains]   <-- "Decision node D-083 …" [rationale_for]
```

Checks: `uv run python tools/decision_graph.py check` (exit 1 when a shim is stale) and the suite's
`test_the_committed_shims_are_current`. `graphify-out/` is gitignored and absent in a worktree; the shims are not.

## Stage 4 — the register, at session start

`locarness/register.py` derives, from files only: every `@register` hook (from the AST, so a regex in a string is not
a hook), `RunConfig` and `BenchOptions` fields with defaults and line comments, decision states from the shims, the
anchor vocabulary. `tools/session_context.py --hook session-start` injects it. Today's dark list reads:
`dark: D-068, D-070, D-086` (the contract hook, HOOK-1 scripts, GREEN-1). About 4,100 characters, paid once.

## Stage 5 — the lookups and the hooks, at the moment

- **Before a read or an edit** (`tools/decision_guard.py`, PreToolUse): `[DECISIONS for locarness/fileview.py] D-072 adopted · …; D-083 adopted · …; D-084 adopted · …`,
  from `locarness/governing.py`, which reads the shims back. Once per subject per session, 8 per line then a count.
- **After a command** (`tools/rule_surfacer.py`, PostToolUse): the moment rules of `docs/RULE_MOMENTS.md`, e.g.
  VERDICT-READING when a command names `bench.run`, `view_report`, a `store.db`. Once per family per session.
- Both fail open: exit 0, nothing printed on any error. Both verified live on 2026-10-08: the BREAK-VERIFY family
  arrived with a tool result the first time a command named `break_checks.toml`.

## Stage 6 — domains, the join for decisions that name no file (D-093 S8)

Half the decisions (50 of 92 on 2026-10-08) name no code, so stage 5's file lookup can never show them. `docs/DOMAINS.toml`
(MAP-2; the owner names the domains once) maps every module to a code domain by globs, a `# domain: <tag>` line in a file
winning, and carries a table for the decisions that name no code. `locarness/shims.py` renders the whole shim: each decision
imports the domain classes it reaches (`from _decision_graph.domains.dom_01 import DOM_01`), and `_decision_graph/domains/dom_NN.py` holds
one class per domain (one file each, so graphify's file nodes never mix domains) whose imports are its modules, so graphify links file → domain → decision. The guard prints, on the first
touch of a domain per session:

```
[DOMAIN loop · DOM-01] D-012 unmarked · "Turn" is replaced by step / action / exchange / run; D-013 unmarked · One
schema-constrained JSON action per step; D-024 unmarked · Operational rules; … +12 more; `tools/ask_check.py` searches them
```

`uv run python tools/domains.py propose` regenerates MAP-2's proposal from graphify's communities (merged by edge cohesion,
capped so no group swallows the rest); `check` lists modules and decisions without a domain.

## Stage 7 — rules as nodes, weighted by where they bind (D-093 S9)

Every rule in `docs/RULES.md` names its anchor decisions and rulings. `locarness/rules.py` derives its weight per domain from
the decisions citing those anchors (the share of their domain memberships; that large game codebase's R44: derived, never assigned) and
`locarness/shims.py` commits it in `_decision_graph/rules.py` (one class per rule, edges to its anchors and to the domains it
weighs at least 0.15 on). The guard reads the weights back and, with a domain's first touch, prints:

```
[RULES for domain prompt] CLASS fix the class, never two patches (0.31); N7 two failed attempts on one symptom: stop (0.25);
STEPWISE say it, then one step, then the next (0.21); TRIANGLE CLASS · END-TO-END · COUPLE, every change (0.21); …
```

A rule whose heaviest domain is `global`, or which no decision cites yet, is never pushed: it binds everywhere and CLAUDE.md
carries it. The anchors themselves never count as citations; on 2026-10-08 that made 15 of 27 rules global for now.

## What is not built, by design

The product side (P3): the same bridge over the store's `D-###` records (`StoreRecords`), the planner's overview, and the
mini-map line for the local model (symbols chosen by code from the request's backticks and the edited files, read
from `graph.json` and the shims, one bounded line per symbol). Each arrives dark, screened on the item that carries
its class, criterion first (D-085).

## Keeping it current

Since D-093 (S5) the graph keeps itself current for Claude: graphify's git hooks (`graphify hook install`; the merge driver it
also registers is removed, `graph.json` is gitignored) rebuild it after every commit and checkout **in the main checkout** (in a linked
worktree they exit by design, git-dir != common-dir: there `graphify update .` by hand), a session start in a
checkout without a graph builds one (`locarness/graphstate.py`), and the register's last line says how far behind it is. A
stale graph answers wrongly without saying so: on 2026-10-08 the main checkout's graph, six hours old, gave `explain "D_083"`
2 connections where a fresh build gives the 9 shown above.

```bash
uv run python tools/decision_graph.py build     # after editing docs/DECISIONS.md (the suite is red otherwise)
graphify extract . --code-only                  # after code changes; one second
uv run python tools/decision_graph.py check     # what CI would run
```
