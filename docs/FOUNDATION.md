# Foundation — who uses Locarness, how, and what connects (draft; §1 ruled)

**Draft (R-571, R-572, R-575, R-576); ruled so far: §1 (R-577, PLAN §1.1 amended), goal 1's door first (R-578), the review journey J2.3 (R-579), goal 2's measure (R-580).** The owner's question (R-571): the house has a good structure, but the
foundation is not laid out: who uses Locarness, through which door, for which goal, and what stands behind each door. This
draft states the three goals in the owner's words, the people and entry points, the journeys per goal, and for each journey
which existing parts serve it, how they connect, and what is **missing**. The research report (2026-10-14, a Sonnet agent,
R-574) is used as input, never as a template (R-576): §5 checks each finding against what Locarness has. Every open point is
a question in §7. Once ruled, PLAN §1.1 (D-026), whose tiers state the goals in another order and miss the first, is amended
from it.

**Brought current on 2026-11-14 (R-824, R-825):** goal 1's rows in §2, §3, §4, §5, §6 and §7 described the state before D-127 and
D-128 were built (2026-10-14) and are corrected below; goal 3 was corrected on the same day (R-814). Goal 2's rows are unchanged.

## 1. The three goals (R-575, the owner's words, in his order)

| | goal | who it serves | what "reached" means |
|---|---|---|---|
| **1** | **A tool for Claude to work in a codebase**: anchors and a graph Claude uses at the right moment, instead of grep ("way too far off") and instead of a graph tool that "won't get used at the right time"; that large game codebase's stop hooks and rules reach it as a baseline but feel "hacked together" | Claude (a Claude Code session) in **any** project the owner works on | Claude meets the decisions, domain and place of what it touches without asking, and finds a name without grep |
| **2** | **Claude hands work out to the background** and gets code it can use as is, not rewrite; and **documents for a codebase that has none**, as a start for someone else | Claude (it saves tokens), the owner, a new reader of the code | per delegated item, the lines Claude changes after acceptance and Claude's review tokens against doing it itself (R-580); a doc set exists for an undocumented repo and stays in sync |
| **3** | **Standalone**: large coding tasks done locally, planning and slicing included (R-314: good performance on a real Rust project and a large game codebase) | the owner, with only the local model | a large request goes from words to accepted slices without Claude |

PLAN §1.1 today: G1 standalone (the owner's 3), G2 offload (his 2), G3 docs (part of his 2). His goal 1 appears only as a
side note ("G3 also serves Claude").

## 2. Who acts, and through which door

| actor | doors that exist today (code) | what they can do there | status |
|---|---|---|---|
| **the owner** | `lc` CLI (`locarness/cli.py`: `init`, `start`, `item add`, `approve`, `run`, `runs`, `show`, `say`, `chat`, `search`, `review`, `model`) | onboard a project, add and approve items, run them, read records, chat | built |
| | web UI (`locarness/web/`: runs as threads, steps, the questions panel; D-130, D-131) | watch runs, answer questions; never adds or approves an item | built in part (UI-1…UI-15 planned) |
| **Claude in this repository** | hooks (`.claude/settings.json` → `tools/session_context.py`, `decision_guard.py`, `rule_surfacer.py`, `ask_check.py`) and CLIs (`graphify`, `tools/ask_check.py`, `tools/handover.py`) | at session start the register; before a read or edit the decisions and rules of that file and domain; after a command the moment rules; at a message's end the precedents of its questions | built (D-093), **for this repository only** |
| **Claude in another project** | the MCP server (`locarness/mcp_server.py`: `add_item`, `approve_item`, `start_run`, `run_status`, `get_diff`, `add_correction`, `search`, `recall`, `decisions`, `domain`, `record`, …) | delegate an item, read its diff, read records and decisions | built |
| | goal 1's door (D-127, `locarness/door.py`): `lc find NAME`, `lc hook session-start\|pre-tool-use`, `lc hooks show\|install\|uninstall [--write]` | at session start a short register; before a read, edit, write, grep or a Bash read or grep the governing decisions of that file and where a name is defined, each once per session | built, **dark**: written into a project's `.claude/settings.json` only on the owner's word for that project; so far only in the clone `runs/game_codebase-clone`, measured in three sessions of his (EXPERIMENTS 2026-10-14) |
| **the local model** | only the run loop's prompt and its actions (`read_file`, `read_part`, `replace`, `run_tests`, `done`, `to_plan`, hooks' actions such as `find`) | work one approved item | built; it never sees the graph or the store directly (D-085) |

The first gap as it stands since D-127: goal 1's door exists as a product part and is in no project the owner works in
daily. This repository still runs on its own hand-made hooks (`tools/`), which read its docs, not on the door.

## 3. The journeys, per goal

Each journey: the door, the input, what the human confirms, where the goals come from, what "done" means, which parts serve
it today, what is missing. "Missing" means a part that does not exist; it is named, not forced into a part built for
something else (R-576).

### Goal 1 — Claude works in a project

**J1.1 Claude reads and edits code in an onboarded project.**
- *Door:* Claude Code's hooks in that project (SessionStart, before a read or edit, after a command), plus a lookup Claude calls.
- *Input:* the file or symbol Claude is about to touch.
- *Confirms:* nothing; facts arrive at the moment they apply.
- *Done:* Claude touches nothing without its governing decisions in view, and finds names without grep.
- *Serves today:* in this repository, the hooks and graphify (D-093); for any onboarded project, the store's decisions, domains (MAP-2/3), the vocabulary with lines (D-126 point 1) and `find`'s answer (place, domain, decisions; a large game codebase offline: 30/30 places, 55/55 decisions).
- *Built since (D-127, D-128, dark):* (a) the hooks as a product part (`lc hooks install --write`, reading that project's store, vocabulary and codified decisions); (b) `find` as a door for Claude (`lc find`, and the answer injected when Claude greps a name, in the Grep tool or in Bash; no MCP for it, R-577); (c) a project's own codified decisions read as decisions (D-128, live: that large game codebase's shims are decisions, its families the named domains). Measured in the clone: the door spoke before 16 of 30 tool calls, 13 of the 17 decisions the session looked up had been named by it, 15 of 19 `find` answers right and 4 noise (EXPERIMENTS 2026-10-14).
- *Missing:* (a) it is dark and in no real project: the install is the owner's word per project (R-581) and none was given beyond the clone; (b) a session without the door on the same task was never compared, so nothing says the door changes an outcome; (c) a project's rules (this repository's `docs/RULES.md` weights and moment rules, the after-a-command and end-of-message hooks) are not part of the door, only decisions and names are; (d) the noise class of `find` (a common word matching an unrelated definition, 4 of 19).

**J1.2 Claude onboards a project it has never seen.**
- *Door:* `lc init` / `lc start` (ONBOARD-1's initial run, D-107, dark).
- *Input:* a repository.
- *Confirms:* the owner names the proposed domains and confirms the recovered decisions (R-061, R-062).
- *Done:* `.locarness/` holds the graph, the domains, the vocabulary and the decision inventory, every finding with its source.
- *Serves today:* ONBOARD-1 units 1–6 (built, dark).
- *Built since:* recognising a project's existing codified domains and decisions (D-128, live).
- *Missing:* the step that wires J1.1's hooks in (`lc start --initial` does not offer or run `lc hooks install`; it is a second command); ONBOARD-1 itself is still dark with three findings open for the owner (D-107's state).

### Goal 2 — Claude hands work out; docs for an undocumented codebase

**J2.1 Claude delegates an item and uses the result.**
- *Door:* MCP (`add_item` with `goals`, `approve_item`, `start_run`, `get_diff`), or `lc` for the owner.
- *Input:* a request, an acceptance command, a goals file (D-124).
- *Confirms:* Claude (or the owner) reads the diff after the tests; a correction becomes a record (`add_correction`, PLAN §1.1).
- *Goals from:* today written by hand; planned: code names the goal questions (reach, does, answer, keeps) and a test library (PROVE-2 amendment (2), R-526…R-537).
- *Done:* accepted, goals green, and Claude uses the code as is (not measured anywhere yet).
- *Serves today:* the run loop and its guards, the restart with thinking (D-117), goals and budget per item (D-124, D-125), the commit with the vocabulary refreshed (D-126).
- *Missing (state of 2026-11-26):* (a) who writes the goals is settled in form and built dark: the one who delegates hands in a goal record (R-894, D-219; on L1 to L5 five of five, at a cost that on L3 exceeded doing the item), and no call returns the record's format (R-920); (b) **when** Claude delegates: the research found models rarely hand work out on their own, so a moment or a rule must make it (nothing exists; §5.1 reads Claude Code's proposal card as one form, R-679); (c) the measure of goal 2 itself, "used as is" per item (lines Claude changed after acceptance), is built dark (D-220) and has counted one rehearsed delegation (R-920), never a real one.

**J2.3 Claude reviews the local model's diff (R-579).**
- *Door:* the item's commit or attempt branch (`get_diff` over MCP, `git` for Claude in the shell).
- *Input:* the diff, the item's request and goals, the run's report.
- *Confirms:* Claude (or the owner) accepts the change as is, or corrects it; a correction is a record (`add_correction`).
- *Done:* the change merged; goal 2's measure recorded (R-580): the lines Claude changed after acceptance, Claude's review tokens.
- *Serves today:* the commit and its report (SUM-1), `get_diff`, `add_correction`.
- *Missing (state of 2026-11-26):* real use. The recording is built dark (D-220: the accepted commit's lines no longer its own at the review, the session's tokens at each call); `take_item` leaves no token mark (R-920).

**J2.2 Docs for a codebase without docs.**
- *Door:* planned `lcdoc` (PLAN §15, DOC-1…DOC-5; not built).
- *Input:* an onboarded repository.
- *Confirms:* the owner reads and corrects pages; a correction is a record.
- *Done:* domain pages, a symbol index, decisions with provenance; `lcdoc check` keeps them in sync with the code.
- *Serves today:* every input exists: domains (MAP-2/3), the vocabulary with lines and its refresh after each commit (D-126), the decision inventory (ONBOARD-1), the graph.
- *Missing:* the generator itself; the sync check (the refresh after a commit is the hook it would hang on).

### Goal 3 — standalone

**J3.1 The owner gives a large task to the local system.**
- *Door:* `lc` or the UI (plan mode, PLAN §10).
- *Input:* a request in words.
- *Confirms:* the plan and its slices with their goals before any run; each accepted slice's diff after.
- *Goals from:* the slicer names each slice's goal questions (PROVE-2 amendment (2)); the owner confirms them.
- *Done:* every slice accepted, its goals and the earlier items' kept goals green.
- *Serves today:* the run loop for one approved item (a real Rust project L1–L9a), the restart, the budget per goal.
- *Serves since 2026-11-14, on the benchmark only:* the slicing chain as bench tools: code cuts an item by its goals (D-203, D-207), a planner model names each slice's files and writes its brief (D-208, D-205), code decides the handoff and gives a lost slice's files back (D-206), a slice is accepted on its own goals (D-209), and a refused write to an earlier slice's file opens it on a second attempt (D-212). Measured on three items (E15, E16, E13; EXPERIMENTS 2026-11-11 and 2026-11-14).
- *Missing:* the slicer on the product path (PLAN-8: what exists runs through `bench.split` on items whose goals are hand-written proofs, and code's cut gives each slice its files in 9 of 20 items, 15 with the planner's names); plan mode's loop (PLAN-6, PLAN-7); goal derivation (PROVE-2); the keeps goals that would have caught L9a's unasked overrides edit (R-549).

**J3.2 The owner asks about the code.**
- *Door:* `lc chat` / the UI.
- *Input:* a question.
- *Confirms:* nothing.
- *Done:* an answer with its anchors.
- *Serves today:* the store, search, recall (P1/P2 built); `find`.
- *Missing:* not examined in this draft (plan mode's chat, PLAN §6–9).

## 4. The red thread: one layer under all three goals

Most of what was built since 2026-10-05 sits in one layer that every goal needs, but each piece was built and measured for
one consumer, the local model:

| piece | goal 1 (Claude) | goal 2 (delegation, docs) | goal 3 (local model) |
|---|---|---|---|
| decisions in the store, codified (D-085, D-093) | this repo's hooks | the item's fed decisions | prompt lines |
| domains (MAP-2/3) | the guard's domain rules | doc pages per domain | the item's primary domain |
| the vocabulary with lines, refreshed per commit (D-126) | the door's `find` answers (D-127, dark) | the docs' symbol index (not built) | `find`, the too-big file's definitions |
| `find` (D-126) | `lc find` and the grep moment (D-127, dark) | — | opt-in hook, dark |
| goals and the budget per goal (D-124, D-125, PROVE-2) | — | the delegated item's contract | the run's done |
| the run loop and its guards | — | the worker | the worker |

So the thread is: **the store, the domains, the vocabulary and the decisions are one layer; each goal is a door onto it.**
Goal 1's door (hooks and `find` for Claude in any project) was the one least built when this was written; since D-127 it is
built and dark, and what it lacks is use: an install in a real project and a comparison (§3, J1.1).

## 5. The research, checked against Locarness (R-576)

| finding (source in the report) | checked? | fits Locarness? | where it connects | missing for it |
|---|---|---|---|---|
| A navigation tool is used when the harness injects it; one only offered is used inconsistently (practitioner reports; codebase-memory-mcp hooks Grep/Glob) | own evidence agrees: this session's hooks inject decisions before every read and edit; the owner's a large game codebase experience (graphify not used at the right time) | yes | J1.1: the decision guard's moment; a grep of a name answered with `find` | built dark (D-127); its use in a real project |
| A structural index helps a coding agent (arXiv 2606.22417) | **corrected:** within one harness a localization and resolve gain; against agentic grep it "does not regress" at lower cost per solve, not better | partly: supports `find` on cost, not on accuracy | `find` | a measurement of our own (a large game codebase offline is answers, not task outcomes) |
| Agent-written tests did not change SWE-bench resolve rates; most were print statements (arXiv 2602.07900) | **verified** (abstract) | it is about tests an agent writes for itself, not goals a human confirms as the contract; no study of the latter was found | PROVE-2's goals stay a contract confirmed by the owner, never the model's own scaffolding | — |
| "Done" is a machine check stated before the work, judged by something other than the worker | matches Locarness already (acceptance, goals, ACCEPT-0, the prove hook's veto) | yes, built | every journey | the goal **source** for J2.1/J3.1 (PROVE-2) |
| Human confirmation clusters at the plan/spec before and the diff after | matches the run loop (approve, then the commit) | yes | J3.1: confirm slices and goals; J2.1: Claude reads the diff | the confirm-the-plan step (plan mode not built) |
| Slices are sized by human time (3 hours, 59 minutes); none by code structure or the model's capacity | not checked beyond the report | **no**: Locarness's evidence sizes by the model's measured window and contracts (L9: four files lost, two slices; PLAN-8) | PLAN-8 | the slicer |
| Models rarely delegate on their own; forced delegation pays only with a much cheaper worker (single-author benchmark) | not verified (one author, directional) | relevant to goal 2: delegation needs a moment, not a hope | J2.1 | the delegation moment |
| Doc generators work bottom-up from the graph or AST; RepoAgent syncs in a pre-commit hook | not verified beyond the report | yes | J2.2: the vocabulary refresh after a commit is that hook | `lcdoc` |
| Planning mainly helps weaker models (arXiv 2609.20804, figures from a summary) | not verified | consistent with the owner's goal 3 (the local model needs the structure) | J3.1 | — |

Not adopted, and why: time-boxed slices (Locarness has a measured reason to size by the window and contracts instead);
an evaluator model judging "done" each turn (Locarness's done is code-checked goals, PRIN-11).

### 5.1 Claude Code's orchestrator and its sessions, read for Locarness (R-679…R-681, 2026-10-22)

The owner's question: the desktop app moved from one agent with occasional subagents to one orchestrating session that starts
a session per task; what does that teach Locarness, whose goals 2 and 3 are an orchestrator (Claude, or the planner) handing
items to a worker (the 27B)? Sources: the app's own session contract as given to the orchestrating session (its instructions
for starting sessions and cards, read 2026-10-22), the desktop docs ([code.claude.com/docs/en/desktop](https://code.claude.com/docs/en/desktop):
"Start a task that Claude suggests", "Work across sessions"), the changelog ([2.1.302](https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md):
the desktop runs a conversation's subagents in the background). No release note names the card mechanism itself.

| how the app does it | checked? | fits Locarness? | where it connects | what it adds |
|---|---|---|---|---|
| Three starts: the user asked (starts now); the user named a task (a card: "New session" / "Do it here", waits); the orchestrator noticed it (a proposal card, nothing runs until the user starts it; three per turn at most, none twice, expires after a week) | contract and docs agree (the docs' buttons: Start, Do it here, Options, Start all) | yes: "the owner decides" (CLAUDE.md) is the same shape | J2.1 (b), the delegation moment ("nothing exists") | the moment as a proposal the owner confirms, capped so it is not ignored (PRIN-12) |
| A brief is a contract: the task, the files or area, what done looks like; a fresh session also gets a background (overall goal, decisions and constraints so far, how this piece fits), written out, never "based on the findings" | contract only | yes, partly built: an item's request, acceptance, goals (D-124), `write_roots` | PLAN-8 (1), PROVE-2 | the background: what must stay and why, the neighbouring slices |
| Splitting: small work stays with the orchestrator; one session per independent piece; read-only pieces in parallel on a cheaper model; writers one at a time per set of files, never two on the same files | contract only | partly: one GPU runs one 27B, so slices are sequential; the cheaper-model rule is PLAN-9 | PLAN-8, PLAN-9 | ownership by **contract**, not only by file: E15's loss is a shared return shape changed under its callers |
| A worker's note is a report, not proof: the orchestrator checks the diff before calling it done | contract only | yes, built | J2.3, acceptance and goals (PRIN-11) | nothing new |
| A follow-up goes to the session that has the context; a fresh start must carry what was learned in its brief | contract only | yes: on a 16k load a fresh start is the default (D-105, D-117), and it carries nothing | PLAN-10's handback record, NOTE-1 (both planned) | the restart's brief carries the first attempt's own finding |

**Checked on the record before drafting (R-680; `uv run python -m spikes.e15_contract_study pl-editplace-e15` over the arm's record, R-683):** a keeps
goal on `parse_ref` would not make the widening visible earlier. The regression proofs already are that goal: in 9 of 10 runs
the first test result after the widening names `parse_ref` red, 1 to 4 steps after it (r5 widened at step 24 and never tested
again), and the model still takes 2 to 13 more steps to turn back, or never does (r1). Detection is not the gap; the design
choice is. What the brief can add is the part before step 1: what must stay, and how to get around it.

**Worked example: E15's first slice as a brief in the app's shape** (PLAN-8 (1)'s first of three one-file items; a draft, nothing built):

```text
task:        accept `$` in cell references: add `parse_ref_abs(name) -> (col, row, col_abs, row_abs)` in sheet/refs.py
may write:   sheet/refs.py, sheet/tokens.py
done:        tests/test_e15_absolute_refs.py (the slice's part) green; tests_regress/ green
background:  E15 makes references absolute. `parse_ref` keeps returning (col, row): its callers unpack two values
             (sheet/sheet.py 8, sheet/parser.py 1, tests/test_e06_refs.py 3; D-089's count). The next slice moves the
             callers that need the flags to `parse_ref_abs`. Do not change `parse_ref`'s return.
```

PLAN-8 (1)'s third step (remove the old) does not apply to E15: E06's tests keep the two-value `parse_ref`.

Readings not taken: parallel workers (one GPU); a fork of the orchestrator's whole conversation (the worker's 16k window).

## 6. What is missing, named (not built, not forced into an existing part)

1. **Goal 1 in use:** the door is built (D-127, dark) and installed only in a clone; missing are the install in a real project on the owner's word, onboarding offering it, and a comparison with a session without it.
2. **`find` for Claude:** built (`lc find`, the grep moment; D-127); missing is its noise class (a common word, 4 of 19 answers).
3. **Codified decisions and domains of a project read as such:** built (D-128, live). A project's rules are not carried by the door.
4. **The delegation moment** for goal 2, and the measure "used as is".
5. **The goal source** for delegated items and slices (PROVE-2, drafted).
6. **The slicer and plan mode** (PLAN-6/7/8).
7. **The doc generator** (PLAN §15) on the inputs that already exist.

## 7. Open points for the owner (asked in the session as questions)

All three points asked here are ruled: the goals' order and wording (R-577, PLAN §1.1 amended); goal 1's door first (R-578);
the door's shape, hooks and a CLI without MCP (R-577, R-581). What each goal still lacks is §6; the order of work from
2026-11-14 is R-824 and R-825: the open threads first, then the goals one after another.

## 8. Goal 1 is finished when (R-838, 2026-11-15)

§1's sentence for "reached": Claude meets the decisions, domain and place of what it touches without asking, and finds a
name without grep. The door that does it is built and measured on a clone (D-127). Finished means all five:

| # | point | how it is shown | state |
|---|---|---|---|
| 1 | **One journey.** Onboarding (`lc start --initial`) ends by showing the door's hooks and the one command that writes them; writing stays the owner's word per project (R-581). | a test on a fresh clone | built and merged 2026-11-15 (`6dc374c`, D-127 step 6); tried in the real a real Rust project |
| 2 | **In two real projects of the owner's**, one with its own decision records and one without. Ruled R-839: the real a real Rust project (without); the project with its own records stays the clone `runs/game_codebase-clone`. | `.locarness/` in the project, the hooks block in its `.claude/settings.json`; uninstall removes exactly the door's | a real Rust project onboarded and the hooks written on 2026-11-15 (R-839, EXPERIMENTS); there the door answers names and has no decision to name, since a real Rust project has no decision file and onboarding's 156 candidates are unconfirmed; D-216 (merged 2026-11-15, `9b1e932`) makes them 70 reviewable groups on a copy; the real that real Rust project's store migrated on 2026-11-15 (R-857: 71 groups) and its 29 test groups confirmed (R-858), so the door names decisions there for the 29 files that hold tests; 41 comment blocks and one commit wait for his reading |
| 3 | **It holds up in real work.** His next three real sessions in each project, counted from the transcripts as the clone's were (EXPERIMENTS 2026-10-14). | (a) of the governed files a session touches, the door named their decisions first in at least 90 %; (b) at least 90 % of `find`'s answers name the right definition (the clone's third session: 15 of 19 live; replayed after R-592's fix, which was already built when this was ruled: 15 of 16, D-127 step 5); (c) no hook error shown, no call over half a second, nothing blocked | first evidence 2026-11-15, three real a real Rust project items done by sessions the orchestrator started (R-863, EXPERIMENTS): (c) met; (a) 2 of 3 and (b) 5 of 8, both under the bar, each miss one named class (a file given to `grep` is not counted as read; a `grep` that filters a command's output is answered as a code search); and only 2 of the 5 edited source files had a decision at all, since a test group attaches to the file its tests sit in. The three fixes are built and merged (2026-11-16, `7b0bcd2`, R-865, R-871: a piped `grep` gets no answer, a file given to `grep` counts as read, a test group also touches the source files its tests use); the same three sessions replayed through the merged door: (a) 7 of 7, (b) 5 of 5 (EXPERIMENTS; a replay, and too few to carry a rate). The real that real Rust project's store gains the new links on its next initial run there (his word); the owner's own sessions are still the evidence that closes this point |
| 4 | **One comparison.** Ten tasks from the 30 sampled functions whose governing decisions are known, each done once with the door and once without, by fresh Sonnet sessions in the clone (R-840). | counted: tool calls and tokens until the right place and its decisions are named, and how many of the governing decisions the answer names; closed with the comparison made and recorded, whatever it shows; a result without a gain goes to the owner | made 2026-11-15 (EXPERIMENTS), twice. The first, asking for the decisions: both arms at the ceiling (place 10 of 10, decisions 20 of 20), in a first set flawed by this repository's own rules in every session and again in a clean second set. The second (R-849), change requests a rule forbids, three arms: the rule respected in 9 of 10 bare, 10 of 10 with the door, 9 of 10 with the project's own hooks (p = 1.0); the session opened the record itself in 10 of 10 with the door against 4 of 10 bare (p = 0.011, post hoc); with the owner |
| 5 | **The record.** The door (D-127) and onboarding (D-107) from dark to adopted, onboarding's three open findings ruled; README and this document say what was measured. | the state lines and the two documents | open |

**Out of scope, named so nothing is dropped silently:** a project's rules at the moment they apply (this repository has that
by hand; §1's sentence names decisions, domain and place); this repository's own move from its hand-made hooks to the door;
assistants other than Claude Code.

## 9. Goal 2 is finished when (R-860, R-862, 2026-11-15; the criterion is Claude's under the standing go, the scope question is the owner's)

§1's sentence: Claude hands work out to the background and gets code it can use as is, not rewrite; and documents for a
codebase that has none. Two halves. What exists: an item can be handed in over MCP with its goals file, run, and its
checked diff read back (`add_item`, `approve_item`, `start_run`, `get_diff`, `add_correction`; D-124, D-125). The measure
is ruled (R-580): per delegated item, the lines Claude changes after acceptance, and Claude's review tokens against
doing it itself.

**Half A, handing work out. Finished means all five:**

| # | point | how it is shown | state |
|---|---|---|---|
| A1 | **The goals do not have to be written by hand.** A goal is a question (its kind, its subject, its values); a test and its sentence are rendered from it by a template; code names kind and subject, the local model fills only the values, and the one who delegates confirms, edits or strikes sentences and never reads test code (PROVE-2's amendment (2), R-526 to R-531; the first build is D-217). | first, offline (R-530, D-217): the a real Rust project items' hand-written goals rendered from question records, red on the start state and green on the accepted change, at least three quarters from values alone; then with the model filling the values, on the five items L1 to L5: a run accepted on the confirmed goals also passes the hand-written ones, in at least 4 of 5; counted beside: sentences struck or edited | the offline half done 2026-11-16 (D-217's first form, merged `a374918`, R-873, EXPERIMENTS): 30 of 31 hand-written a real Rust project goals render from values alone, every rendered test red on the start state and green on the accepted change; beside it: twelve goals hold a value over 300 characters, 13 of 31 sentences read badly, and the readable part of a sentence is free text beside the expressions. The fill step is built dark and merged (2026-11-16, `1465aab`, R-875): code gives kind and subject, one constrained call fills the rest, code checks it and allows one repair turn; the feasibility probe met its bar at the third attempt (2026-11-17, R-889: 2 of 3 fills good after the class fix of R-880). **The second half measured 2026-11-17 and not met (R-893, EXPERIMENTS): 1 of 5 items counts.** Four of five fills ended good and all 13 sentences were confirmed, but 9 of those 13 goals are not green on the accepted change, and neither the start-state check nor the sentence shows it; two runs were handed back naming the broken goal, one was accepted with code bent to it. **Ruled 2026-11-17 (R-894): in goal 2 the one who delegates writes the goal records; code renders and checks them as now; the local model's fill is parked as PROVE-2's path for a project without a planner.** **Measured again 2026-11-17 with records five fresh Sonnet sessions wrote (R-895 to R-898, EXPERIMENTS): 5 of 5 items count, the criterion is met in the form R-894 ruled.** Every run accepted on its first attempt, every hand-written goal passing. **The product path takes a goal record since 2026-11-18 (D-219, merged `8b5beff`, R-904, dark): `lc goals check`, `lc item add --record`, MCP `check_goals` and `add_item` with `goal_record`; no delegating session has used it yet.** Open with it: the start-state check cannot tell a wrong value from a right one, so the result rests on the writer; and writing a record cost 0.21 to 0.33 dollars, on L3 more than doing the item (A2) |
| A2 | **The measure is recorded, not estimated.** For every delegated item the store holds the lines changed after acceptance and the review's tokens; "doing it itself" is the same items done by a Claude session without the local model. | a report over the delegated items from the store alone | the lines built 2026-11-18 (D-220 part 1, merged `52a494f`, R-908, dark): `lc review-done` closes a review at the workspace's head, code counts from git the lines of the accepted change that are gone or altered there, `lc delegated` lists every item that has a run; proven on copies of the measurement's workspaces, no real review closed with it yet. The tokens are built since 2026-11-18 (D-220 part 2, merged `4192be7`, R-909): the door's hook marks each Locarness call with the session's usage read from its transcript, numbers only, and the report shows the tokens up to the hand-in, to the first look and to the closed review; the reader matches five measured sessions exactly; seen firing in one real session (R-911); installed in no project of the owner's yet, and no real delegation has gone through it |
| A3 | **Used as is.** | of ten delegated items on a real project, Claude changes nothing after acceptance in at least 7, and its review costs fewer tokens than doing the item itself in at least 7 | open |
| A4 | **A moment to delegate.** Claude is offered the hand-over when it is about to start a well-scoped item, at most three times a session (§5.1's proposal card, PRIN-12), through the door's hooks. | in three real sessions that hold such an item, the offer appears where one fits and is taken at least once | open |
| A5 | **The record.** What was built moves from dark to adopted with its measurement; README and this document say what was measured. | the state lines and the two documents | open |

**Half B, documents for a codebase that has none. Finished means all three:**

| # | point | how it is shown | state |
|---|---|---|---|
| B1 | **A document set built from the store, by code**: a page per domain, an index of names with their places, the decisions with where each comes from; any model-written sentence marked as such (DOC-1 to DOC-3). | built for the real a real Rust project, which has no such documents | open |
| B2 | **It stays in sync.** A check names every page that no longer matches the code after a commit (DOC's `check`; the vocabulary's refresh after a commit is its hook). | a commit that renames a function turns the check red and a rebuild turns it green | open |
| B3 | **A reader can start from it.** | the owner reads that real Rust project's set and says whether he would hand it to someone new | open |

**The thresholds in A1 and A3 (4 of 5, 7 of 10) are Claude's choices**, set before any run so they cannot be moved
afterwards; they have no measurement behind them yet. A1 and A3 need the GPU for longer than 15 minutes and are asked
with an estimate when they are due.
