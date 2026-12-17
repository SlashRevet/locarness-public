# Rules — every binding rule, with its anchor, its reach, and what enforces it

The RULE corner of the record set (R-012): **decision** = why it is like this (`docs/DECISIONS.md`), **rule** = what to do
(this file; the always-loaded subset is in `CLAUDE.md`), **check** = did it actually happen (the `*Codified:*` line: a test,
a break check, a hook, or `NOT ENFORCEABLE`, said honestly). A rule's anchors are the decisions and rulings it comes from;
its reach over the domains is derived from the decisions citing those anchors (S9, `locarness/rules.py`): the share of their
domain memberships per domain, committed in `_decision_graph/rules.py`. On the first touch of a domain the guard names the
non-global rules weighing at least 0.15 there; a rule whose heaviest domain is `global` is never pushed (it is always loaded).
Only decisions citing a rule's anchors count, never the anchors themselves (that large game codebase's R44); a rule nobody cites yet has no
reach and counts as global until a decision cites it.

Format (parsed by `locarness/rules.py`, the one parser; ids are permanent, a retired rule keeps its id):

```
**ID** · title · *anchors:* D-###, R-### · *enforceability:* GATE | DERIVED | BEHAVIOURAL
the rule, in Locarness terms
*Codified:* tests/x.py::test_y, break check X, hook tools/x.py, NOT ENFORCEABLE (and why)
```

GATE: a test or check fails when it is broken. DERIVED: code surfaces it at its moment, nothing fails. BEHAVIOURAL: no diff
shows it; it lives by being applied (the honest list of what runs on attention alone).

## The owner and the work

**OWNER** · the owner decides, Claude drafts; a standing go inside a ruled line · *anchors:* R-001, D-093, R-725, R-853 · *enforceability:* GATE
The owner's, each with his explicit go, recorded as an `R-###` with his words (the list as R-853 shortened it, 2026-11-15):
anything public; anything in or about his real projects outside this repository (an install, an onboarding, a write
there); a GPU run over 15 minutes; starting or stopping a line of work; spending money; a stronger sub-session model; a
change to this rule. There Claude researches, drafts and recommends; a draft says `*State:* draft`, and one go covers one
step.
The standing go (R-725, widened by R-853): everything else Claude decides and goes on, a design, an adoption into a
default or a removal, a criterion or threshold, another rule, and a cleanup that changes behaviour included; as before the
next step, offline work, merging sub-session work it has verified, pushing to the private remote, and a GPU run of at most
15 minutes, its [the owner's words, not published]. Each such decision is an `R-###` with `—` for the question and an answer starting `Claude (R-725):`, so he
can overturn it. Before acting on a decision of its own, and at each new piece of work, Claude says so in a status note and
goes on without waiting. Nothing runs on the GPU while another session holds it. In a worktree nothing is committed or
merged into `main` without his word, except a handover's fast-forward (R-255), a sub-session's commits in its own worktree
(R-704) and its work once the orchestrator has verified it.
*Codified:* tests/test_rulings.py::test_decisions_from_d093_cite_a_ruling_or_say_draft, break check RULING-1

**STEPWISE** · say it, then one step, then the next · *anchors:* D-065, D-072, D-043, D-054 · *enforceability:* BEHAVIOURAL
Say what you will add before adding it; one step at a time; commit each step (in a worktree only on the owner's word; a
sub-session commits in its own, R-704); ask before a GPU run over 15 minutes with a
time estimate, and state the estimate before a shorter one (R-725); no subagents without an explicit go that names the
model, chosen for the task (R-717), and verify a subagent's
output yourself (D-043: its report claimed only test commands ran, the transcript showed otherwise); fix the keep criteria
before a run, in a commit, never after reading it; an override of a criterion is the owner's call and is recorded as one
(D-054 was one, and its own follow-up check disproved it).
*Codified:* NOT ENFORCEABLE (no diff shows that a step was announced or a criterion fixed first)

**ASK** · search before asking, re-ask what was not answered · *anchors:* R-007, D-093 · *enforceability:* DERIVED
Before a question reaches the owner, `uv run python tools/ask_check.py "<question>"`: if a decision or ruling settles it, ask
as a confirmation that cites it (ASK-2). A question he did not answer is not "you decide": re-ask it, numbered, with the
recommendation marked. Questions go in one `**Questions**` block at the end of the message text; the app's wrap-up box
carries the recap alone, never a question or buttons (R-619).
*Codified:* hook tools/ask_check.py, tests/test_askcheck.py::test_a_question_two_owner_turns_left_unanswered_is_named, break check ASK-2-open; the box: tests/test_askcheck.py::test_a_wrap_up_that_showed_the_question_box_is_named, break check ASK-box (R-621)

**HANDOVER** · "handover" ends the session · *anchors:* R-004, D-093 · *enforceability:* GATE
On "handover": rewrite `docs/HANDOVER.md` from `docs/handover/TEMPLATE_HANDOVER.md`, every open question into section 1
(with a recommendation) and into `docs/RULINGS.md` as open, `tools/handover.py write` and `check`, then reply with the
fixed pointer only. No questions after it.
*Codified:* tests/test_handover.py::test_a_filled_handover_passes_and_each_hole_is_named, break check HAND-1

**ORCHESTRATE** · one orchestrator session, one sub-session doing the work · *anchors:* R-703, R-704 · *enforceability:* BEHAVIOURAL
The session the owner talks to is the orchestrator: it keeps the plan, the rulings, the decisions and the handover, asks the
owner, and hands [the owner's words, not published] to one sub-session (`start_session`) with a brief (the task, the files, what done is,
the background). The sub-session does the work; the orchestrator reads its result and diff before reporting it (a note is
a report, not proof), and starts the next piece itself where OWNER leaves the step to Claude (R-853), else on the owner's go. Every other rule holds in both: the owner decides
what OWNER leaves him, one step at a time. The sub-session runs on Sonnet in its own worktree and commits there
(R-704); `main` takes its work once the orchestrator has verified it (R-725), and a stronger model needs a stated reason
and his approval.
*Codified:* NOT ENFORCEABLE (no diff shows which session did a piece of work)

## How a change is built

**TRIANGLE** · CLASS · END-TO-END · COUPLE, every change · *anchors:* R-012, D-072, D-087 · *enforceability:* BEHAVIOURAL
Every fix, feature, plan item or review passes three corners that keep each other in check: CLASS (fix the class, not the
instance, CLASS below), END-TO-END (input → every consumer → the next real states it will hit; every flag, CLI and default
wired in the same change, N1), COUPLE (name what it touches and the planned measure it builds, PLAN-FIRST; the plan and
docs move in the same change). A change that cannot satisfy all three stops and goes to the owner. Both misses on record
held one corner and lost another: D-088's store-true flag (class right, not end to end), INV-1 beside MAP-9 (not coupled).
*Codified:* NOT ENFORCEABLE as a whole; END-TO-END's derivable slice is tests/test_wiring.py (WIRING-1), COUPLE's is PLAN-FIRST's register

**CLASS** · fix the class, never two patches · *anchors:* D-072 · *enforceability:* BEHAVIOURAL
When a failure shows up in more than one place, find why it triggers and fix the class. If the cause cannot be found,
rewrite the piece new, step by step, isolated. A proposal with two fixes in it is looked at again.
*Codified:* NOT ENFORCEABLE (no diff shows class against instance); its moment is N7

**PLAN-FIRST** · never patch where a plan exists · *anchors:* D-087 · *enforceability:* DERIVED
Before adding a mechanism for a failure class, check the planned register (SessionStart; the guard on the first library
edit): build the planned measure, dark and screened on its item, never a narrower patch beside it; the decision names the
planned measure it builds or says none, listing what was checked.
*Codified:* tests/test_register.py::test_planned_measures_are_derived_from_the_plan_and_the_decisions, hook tools/decision_guard.py

**STRUCTURE** · library and scripts, one job each · *anchors:* D-047 · *enforceability:* GATE
`locarness/` is the library (one job per function, no argument parsing, no printing); scripts are thin; variants are units,
not flags; loop extensions go through moment hooks; reuse first. Functions over 60 lines and modules over 400 fail unless
allowlisted; the allowlist only shrinks.
*Codified:* tests/test_structure.py::test_no_new_god_functions_or_modules, tests/test_structure.py::test_allowlist_only_shrinks

**BREAK** · a test is real only when it can go red · *anchors:* D-051, R-025 · *enforceability:* GATE
A new guard arrives with an entry in `tests/break_checks.toml` and a test naming it in its assertion message; before
committing a change to a guarded file, `uv run python tests/breakcheck.py` must report every entry red for the right reason.
Since R-025 every new test is held to it, guard or not: a test no entry names fails the registry, except those that
existed on 2026-10-08 without one and still have none (`tests/break_exempt.txt`, shrink-only: 170 then, 144 after R-378).
*Codified:* tests/test_break_registry.py::test_every_required_guard_has_an_entry, tests/test_break_registry.py::test_entries_are_not_stale, tests/test_break_registry.py::test_every_test_can_go_red_or_is_on_the_shrinking_exempt_list, break check RATCHET-1

**MODEL-SEES** · the model only sees what it must interpret · *anchors:* D-047, D-037 · *enforceability:* BEHAVIOURAL
Code-owned bookkeeping (stamps, provenance, step ids, hashes, timestamps) is removed before a prompt is built and
re-attached by code afterwards; ids the model acts on or cites stay visible. The model never sees graphify (D-085).
*Codified:* NOT ENFORCEABLE as a whole; tests/test_prompt_snapshot.py pins today's prompt shape

**RUNS** · GPU runs: short, isolated, watched once, reported once · *anchors:* D-027, D-084, D-088 · *enforceability:* BEHAVIOURAL
Moved from the handover's "How to work with the owner (binding)" (D-093 gap 6), the owner's words kept. The owner prefers
**short runs (~15 min)**; offer a single screening run when it fits, labelled provisional; never queue thinking-on runs
(D-027). **Fix one item's class on that item alone** (owner, 2026-10-07): when one item carries the failure being fixed,
screen the fix with `bench.run --items Exx` × 3 (about a minute per run), read the raw record, and only then spend the
60-minute probe set. **One message per run, not per item** (owner, 2026-10-08): the readout of a run is a table of the
misses with their causes from the raw record, nothing else. **A run monitor fires once, when the run ends**: watch the
process (`kill -0 <pid>`) or the run's last item line, never a text pattern that can match the monitor's own command line;
start runs detached (`setsid nohup … &`), the tool's 10-minute cap would cut a probe-set run. Never edit code while a GPU
run is running: each `bench.run` imports the current code. **Time bars compare per item** (owner R-065, 2026-10-08): the median
of each item's median seconds over the items both arms accepted; a median over all accepted runs shifts with which items are
accepted (`pl-input`: 82.1 s against 82 while per item as fast or faster).
*Codified:* NOT ENFORCEABLE (a run's conduct leaves no diff); the arm is checked through `bench.run.build_parser` (tests/test_wiring.py)

## How a finding is made

**EVIDENCE** · never "the model failed" from a step list · *anchors:* D-083, D-086, D-088 · *enforceability:* DERIVED
Before a cause is assigned to the model, read the run's raw record (every step's `output` and the `prompt` it saw, in the
run store's `steps` table), compare with a run where the same item passed, check what the harness showed and offered. Say
why it failed in this instance and not the others, or report the cause as open.
*Codified:* hook tools/rule_surfacer.py (VERDICT-READING), NOT ENFORCEABLE beyond the reminder (R-010: no deny)

## Salvaged from a large game codebase (R-007; restated for Locarness)

**N1** · build it right, not fast · *anchors:* R-007 · *enforceability:* DERIVED
Default to the full build. Every shortcut is named with its trade-off and the owner chooses; every partial is listed in the
handover's section 4.
*Codified:* tests/test_handover.py::test_a_filled_handover_passes_and_each_hole_is_named (section 4 never empty)

**N2** · source first: read, then graphify, then grep · *anchors:* R-007, R-010, R-038 · *enforceability:* BEHAVIOURAL
A run is read through its raw record, a file by opening it; `graphify explain / affected / path` for where-is, who-calls and
which-decision; grep to locate a symbol, never to learn what something says. The owner (R-038): "use graphify for search function, grep is
only after the structure is clear"; the handover's fixed pointer says it to every new session.
*Codified:* NOT ENFORCEABLE (R-010 keeps it a reminder); hook tools/decision_guard.py adds the graphify hint

**N3** · a result is read in full · *anchors:* R-007, D-083 · *enforceability:* BEHAVIOURAL
`pytest`, `breakcheck`, `bench.check`, `summary.json` are read whole before a sentence is written about them; a piped
`tail` hides the exit code.
*Codified:* hook tools/rule_surfacer.py (VERDICT-READING, BREAK-VERIFY)

**N4** · an empty search is evidence about the query · *anchors:* R-007 · *enforceability:* BEHAVIOURAL
"There is no X" only after the other name and the rendered artifact (the real prompt, the real file) were checked.
*Codified:* NOT ENFORCEABLE; `ask_check` says what it searched (LOOKUP-1)

**N5** · a gap found is reported, even when fixed · *anchors:* R-007, R-001 · *enforceability:* BEHAVIOURAL
Every gap goes to the owner: what it was, whether it is closed, the suggested close. Fixing it does not discharge the
report; whether it should have existed is his question.
*Codified:* NOT ENFORCEABLE; the handover's section 4 is where it lands

**N6** · show the failure is reachable before the fix · *anchors:* R-007, D-087 · *enforceability:* BEHAVIOURAL
Before a guard, show the failure on its item (the failing item × 3) or the decision says why it cannot occur.
*Codified:* NOT ENFORCEABLE; the decision's criterion line

**N7** · two failed attempts on one symptom: stop · *anchors:* R-007, D-072 · *enforceability:* BEHAVIOURAL
The third attempt is the signal: stop, look at the class, tell the owner.
*Codified:* NOT ENFORCEABLE

**N8** · a second system beside an existing one names where else it applies · *anchors:* R-007, D-087 · *enforceability:* DERIVED
Before building a mechanism beside an existing one, name every place the same shape sits.
*Codified:* hook tools/decision_guard.py (the planned register on the first library edit)

**N9** · the test must fit what was built · *anchors:* R-007, D-051 · *enforceability:* GATE
"A test exists" is not the bar: it fails if the change is wrong, and a guard's test is break-verified.
*Codified:* tests/test_break_registry.py::test_entries_are_not_stale, the slow half tests/breakcheck.py (every entry red for the right reason)

**N10** · what the model sees arrives in a format: check the shape before the words · *anchors:* R-007, D-088 · *enforceability:* BEHAVIOURAL
Every new prompt line (mini-map, notices, digests) is read in the rendered step-1 prompt before any GPU run; tune words only
after the shape is right.
*Codified:* tests/test_prompt_snapshot.py (today's shape), NOT ENFORCEABLE for new lines beyond the decision's criterion

**N11** · a collision of decisions is the owner's · *anchors:* R-007, R-001 · *enforceability:* BEHAVIOURAL
Two decisions that disagree go to the owner with both texts; never resolved by recency or preference.
*Codified:* NOT ENFORCEABLE; `ask_check` shows both

**N12** · every number states its method and what it does not say · *anchors:* R-007 · *enforceability:* DERIVED
In EXPERIMENTS and the handover: the number, how it was produced, what it cannot support.
*Codified:* NOT ENFORCEABLE as a check of the numbers; docs/handover/TEMPLATE_HANDOVER.md section 3 carries the table every handover fills

**N13** · re-ask what was not answered · *anchors:* R-007 · *enforceability:* DERIVED
An unanswered question is never "you decide".
*Codified:* hook tools/ask_check.py, break check ASK-2-open

**N14** · an approved concept gets a home in that turn · *anchors:* R-007 · *enforceability:* BEHAVIOURAL
A ruled idea goes into a document of record (RULINGS, a decision, the plan) in the turn it is ruled; "do not start" is not storage.
*Codified:* NOT ENFORCEABLE; RULING-1 catches the decision side

**N15** · never claim a check that does not exist · *anchors:* R-007, D-051 · *enforceability:* GATE
A `*Codified:*` line names only checks that exist; a gate that cannot fire looks like a gate with nothing to do.
*Codified:* tests/test_codified.py (S6, CODIFY-1)

**N16** · the always-loaded slot is for rules missed more than once · *anchors:* R-007 · *enforceability:* BEHAVIOURAL
CLAUDE.md carries the rules whose record shows a miss; the rest live here and surface at their moment and domain (S9).
*Codified:* NOT ENFORCEABLE
