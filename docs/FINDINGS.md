# Locarness — what we measured (draft for the owner's review, R-692; not published; reordered, with related work and limits, 2026-11-14, R-757, R-797; sections 7 and 8, the limits and the note brought up to 2026-11-26, R-919)

> **A snapshot, dated 2026-11-26 (`Locarness v0.1.x` baseline — predates `v0.2.0+` features such as `autosplit`, `read_ref`, `scope_heal`, and `triage`).** The work stops here for some months and nothing in this repository is maintained in that time. What was measured is below with its counts; what was built and never run for real is said in the limits.

> **Review flags before anything goes out.** (1) The owner's own projects are named neutrally (R-695). (2) No hidden benchmark test is quoted here, and none
> should be (they stay private so the benchmark keeps working). (3) The rerun commands work once the code is public
> (R-692: after the cleanup pass, as a fresh repository, MIT, R-693). (4) Every number below names the experiment entry it
> comes from (`docs/EXPERIMENTS.md`, `docs/DECISIONS.md` ids); nothing here is new.

Locarness is a local coding harness: a 27B model on one consumer GPU works through coding tasks one at a time in a loop,
sandboxed, and **code, not the model, decides when a task is done** (the task's tests and stated goals, plus earlier
tasks' goals as regression checks). Everything is recorded in a store, so every claim below can be read back step by step.

**The setup measured.** Qwen3.8-27B, the official Q2_K_XL quant, in LM Studio, 16,384 tokens of context, on a 16 GB card;
thinking off unless stated. The benchmark: a spreadsheet engine built up over 20 items (E01–E20), each with visible tests
the model sees and hidden tests it never sees; "fully right" means accepted by the harness, every hidden test green, and no
earlier item broken. The **probe set** is the 8 hardest items, three runs each (24).

---

## 1. The model ignores notices; it acts on what code builds

Text that *tells* the model something ("run the tests now", "you are going in circles") was ignored in every case recorded:
in P0 every circle notice (D-029), and in one run thirteen edits went by with the notice shown every third (D-090). What
works is code *doing* the thing and showing the result: at the untested-edit threshold the harness runs the tests itself
(LOOP-3, D-090), every test run reaches the model as a digest built by code instead of a clipped dump (D-083), and a run
that keeps circling is ended rather than warned (LOOP-4). **What it does not say:** a rate; this is the reading of the
records, and D-090's adoption was on no-harm evidence (3 of 3).

## 2. Prompt order: files before the step history

With every guardrail switched off, the model re-read files the prompt already showed: 41 exact repeats of its previous
step in 254 steps (E15 × 10). The one change "show the current files before the steps so far" (D-106) brought that to 1 in
250, with the same rate of fully right runs (7 and 6 of 10). EXPERIMENTS 2026-10-15 and 2026-10-22 (`pl-vanilla-*`).

## 3. Slicing a task: what code enforces holds; what the brief says saves steps

E15's losses were read run by run: a first attempt loses after a long repair of the tokenizer and then widening a shared
function (`parse_ref`, two return values to four) under its callers; all 10 of 10 first attempts widened it (R-684, R-685).
Cut into two slices, each with the files it may change, E15 was run two ways. **By hand:** the briefs were written from the
reference solution and say in words what must stay ("`parse_ref` keeps returning two values; its callers unpack two …
`sheet/refs.py` is not yours to change"; D-202). **By code:** the briefs were written from the task's goals and the start
state alone, with no model call: which files each goal reaches, which public functions sit outside them with their return
shape ("returns 2 values; keep it"), and where the checked value is made (D-203).

| | hand-written slices | code-written slices | model-written, planner not thinking | model-written, planner thinking | one task |
|---|---|---|---|---|---|
| fully right | 4 of 5 | 4 of 5 | 1 of 5 | 4 of 5 (5 of 5 accepted) | 7 of 10 |
| hidden tests all green, nothing earlier broken | 5 of 5 | 5 of 5 | 1 of 5 | 4 of 5 | 8 of 10 (two never took the widening back: 23 earlier tests red) |
| runs that planned to widen the contract | **0 of 5** | 3 of 5 | **0 of 5** | **0 of 5** | **10 of 10** |
| widenings that landed | 0 | 0 (each write was refused) | 0 | 0 | 10 of 10 |
| first slice out of steps | 1 of 5 | 1 of 5 | 4 of 5 | 0 of 5 | n/a |
| steps, seconds per run | 14.6, 82 s | 20.4, 90 s | 22.6, 117 s | 15.6, 72 s | 25.4, 140 s |

**A third way: a second model writes the sentences** (D-205). Code keeps the cut; a larger local model (Qwen3.6-35B-A3B, one
fresh call per slice, code refusing a reply that does not fit) writes each slice's request and background in words. It was run twice, the planner once without thinking and once with it.

- **What held every time it was tested is the part code enforces:** the slice's list of writable files. In the code-written
  runs the contract line was in the prompt, and three of five runs still planned the widening in so many words ("return 4
  values instead of 2"). Each write was refused, and the next step solved it in the parser. Over both sets, ten runs, no
  widening landed. This is §1 again: the model acts on what code does, not on what a line says.
- **The hand-written sentences saved steps:** no run even planned the widening, and the second slice took 5.6 steps against
  11.8. Which sentence does that is not known; the two briefs differ in five ways at once.
- **Both losses, one per set, ended on right code:** the hidden tests pass on the final files; the slice had no step left to
  run the tests and say done.

- **Each half of the model-written brief did what its text said.** For the second slice it wrote that `parse_ref` "is kept as is
  because it returns only two values; the parser must handle the `$` parsing logic itself", and no run planned the widening.
  For the first slice it told the coder to update the pattern, the edit that alone does nothing, and that slice ran out of
  steps in four of five runs. Asked to cut the task freely, the same model had planned the widening itself.
- **With thinking, the planner solved the first slice itself and dictated the fix.** Its brief said why the pattern alone
  does nothing and named the two exact lines to write (correct when checked offline). The coder copied them character for
  character in all five runs and finished the slice in 3 steps; the steps then went into the second slice, which the brief
  had left less exact. Nothing checks a dictated fix before the coder runs: a wrong one would be followed the same way.
- **One model can do all of it when the task is cut.** The planner model alone, writing the brief with thinking and then
  coding the two slices without it, was fully right in 4 of 5 runs (hidden tests green in all five, 64 s a run); given the
  same task uncut it had lost 6 of 6. Its one loss ended on right code: six replies in a row closed a block with the wrong
  marker, which a server that cannot enforce a reply format lets through.
- **A second item, with nothing written by hand** (E16, copying a cell: code cuts, the planner names the files and writes
  the briefs, the same model codes, each slice accepted on its own goals): 2 of 5 fully right. The parts held: the
  planner's files covered what the reference changes, and the first two slices were accepted in all five runs in 4 to 7
  steps. All three losses are the third slice, where the planner's brief prescribed working on the formula text (the
  reference walks the syntax tree). The smaller model on the same plan took the same route and was fully right in 4 of 5:
  the route is followed by both coders, 9 runs of 10, and is harder than the reference's, not a dead end; the planner
  model's own losses on it are a misplaced `$` and unread replies. For the smaller model the cut bought nothing on this
  item: the same rate as the whole task at twice the steps.
- **Telling the planner not to say how took away the wrong half.** With a prompt that forbids code, patterns to type and
  a choice of approach, no brief typed a pattern any more, and all five still said how in words; the third slice of E16 got
  its text route again, with a false reason. What went missing was the dictated fix that had been right: in two of five
  runs the coder's own pattern passed the slice's test and was wrong on a case only the hidden tests ask.
- **A third item broke the chain at the cut, five runs of five** (E13, string literals and `&`). The first slice owns the
  tokenizer and its one goal asks for string literals; the second slice needs `&` as a token and may not change that file.
  Every run was refused the write and handed the task back naming the file and the character. With code opening such a
  file on a second attempt (only a file an earlier accepted slice owns), every run made the one edit it needed there and 3 of
  5 were fully right; the other two ran out of the second slice's step budget on their own work. Both offline checks had
  passed the item: one asks whether the slices' files together hold what the reference changes, the other gives the first
  slice the reference's whole file. Neither asks whether each slice can meet its goals after what the earlier one was
  actually asked to do.
- **A lost slice must not hand its files on.** In three of those runs the second slice inherited a tokenizer that broke
  existing behaviour and that it was not allowed to touch; one found the exact bug, was refused the write and gave the task
  back.

**What it does not say.** That the model-written brief caused the first slice's losses (four against one at five runs each
is p = 0.21, and the same slips are in the other sets). That code can cut any task: scored on all 20 items, the slices' file limits contain every file the
reference solution changes in 9 (5 before three corrections to what counts as a reached file). Most misses are one kind: a
goal calls an entry point and the change sits in the evaluator behind it. Asked which files each slice needs, the planner
model named them in 6 of the 11 remaining items with 5 unneeded files, where the nearest code rule hands out 42 (D-207,
D-208; with a coder on two items, E16 and E13). That any of this holds beyond three
items: [the owner's words, not published] but the sets on E16 and E13, both picked knowing what the planner's files covered,
and a second task of E15's kind could not be built cleanly in this benchmark, since the kind needs a shared function
whose return shape code can state and the benchmark's code has exactly one (D-204).
That the code-written brief is worse than the hand-written one (3 of 5 against 0 of 5 is p = 0.17; against the whole
task's 10 of 10 it is p = 0.095). EXPERIMENTS 2026-10-22 (`pl-split-e15-*`), 2026-11-03 (the cuts compared offline) and
2026-11-11 (`pl-splitgen-e15-*`, `pl-plan-e15`, `pl-splitplan-e15-*`, `pl-plan-think-e15`, `pl-splitplanthink-e15-*`, `pl-name-files`, `pl-ft-think-e15-*`, `pl-ft-splitplanthink-e15-*`, `pl-chain-e16-*`, `pl-chain27-e16-*`, `pl-chain27-e13-*`, `pl-what27-*`) and 2026-11-14 (`pl-wide27-e13-*`).

## 4. Results that [the owner's words, not published] (as useful as the ones that did)

- **Telling the model about the broken contract** at the edit that breaks it, or keeping its callers in every prompt, did
  not help: 0 of 3 (D-089) and 5 of 10 against 7 (D-092; p = 0.65). It reads the caller list as a to-do list.
- **A "run a snippet" action** was offered on E15 × 10 and never used where it would have helped (D-091, R-226).
- **llama.cpp's own server against LM Studio**, same model and sampling: 6 of 20 against 13 of 20 on E15 (p = 0.056), with
  more exact repeats. Ruled out as the cause: the sampling values and the seed (D-122, D-200, R-634, R-637), and by an
  offline read of the 40 runs the prompt (step 1's is byte for byte the same in all 40), the request (one client path)
  and the loop's settings. The gap sits in the runs that repeat a step: without a repeat llama.cpp's server is fully
  right in 6 of 10 runs and LM Studio in 11 of 15 (p = 0.67), with one in 0 of 10 against 2 of 5 (p = 0.095), and only
  llama.cpp's server repeats twice or more in a row (6 of 20 runs against 0 of 20, p = 0.020, a split chosen after seeing
  the data). Why it repeats more is open, chance is not excluded (a run with a repeat: 10 of 20 against 5 of 20,
  p = 0.19), and the two loads were not equal (32,768 tokens of context and a reasoning budget against 16,384). Not
  taken further (R-823). EXPERIMENTS 2026-10-15, the addendum of 2026-11-14.
- **A faster MoE engine without JSON enforcement** (FreeToken, Qwen3.6-35B-A3B): fine on an easy item (6 of 6), 0 of 6 on
  E15 (D-201).
  On E16 as one task 86 of its 99 steps were replies the loop could not read (blocks without their opening marker). That
  was one slip repeated: the loop showed the model "invalid" without its reply, and it sent the same reply again. With a
  reader that takes a marker slip where it has one reading (D-210), 3 of 84 steps stayed unread, and the coding became
  visible: 0 of 3, each run ending in repeats of edits it had already made (2026-11-11, `pl-ft-e16-*`, `pl-ft2-e16-*`).
- **A multi-token-prediction draft is not a pure speed setting.** The same eight recorded prompts at temperature 0, four passes on one engine build, each on a fresh
  load, two with the draft and two without: each setting repeats itself exactly (8 of 8), and between the settings the reply differs in 3 of 8, from the tenth, the 45th and
  the 441st character on. All replies are valid steps and each differing pair is the same action worded differently, so nothing says which is better; but a
  profile with the draft and one without are two model settings, and their numbers should not be pooled. Why a draft changes greedy output is not
  established here. EXPERIMENTS 2026-11-18.
- **Showing an agent the project's decisions did not change what it did.** Ten change requests that a recorded rule forbids, fresh sessions of a coding agent
  in a real repository, three arms: the rule was respected in 9 of 10 without any hook, 10 of 10 with this project's hooks and 9 of 10 with the repository's own
  (p = 1.0). What moved is a habit, not an outcome: with the hooks the session opened the record itself in 10 of 10 against 4 of 10 (p = 0.011, a split chosen
  after seeing the data). EXPERIMENTS 2026-11-15.
- **The same model coding with thinking on:** on E15 as one task it wrote no first step. Seven of seven first-step calls
  reasoned up to an 8,192-token cap without an action, working the whole task out before acting (2026-11-11).

## 5. Retry with thinking instead of thinking always

On the hardest item (E15) a first attempt without thinking is fully right about 7 times in 10. Retrying a lost first attempt
once, on a fresh start, with thinking on (D-117) made it **10 of 10** (the four retries all won; about 8–19 minutes each,
almost all of it thinking). Thinking on every step wins too, at several times the cost per step (D-109). EXPERIMENTS 2026-10-12.

## 6. The regime and its numbers: a 27B at 2-bit, 16,384 tokens, thinking off

| arm | probe set fully right | source |
|---|---|---|
| the harness, one attempt | 21 of 24 (twice) | EXPERIMENTS 2026-10-11, `pl-restart2` |
| the harness, a blocked attempt restarted once | 20 and 22 of 24 | same entry (R-251, R-257) |
| Q3_K_XL with thinking at 32k context (a rented RTX 5080) | 24 of 24, at three times the time | EXPERIMENTS 2026-10-11, `pl-q3think` (R-293) |
| an official 9B (Q8_0), same harness | 3 of 24 | EXPERIMENTS 2026-10-11, `pl-9b` (R-280) |

On a real Rust project of the owner's, the model's work was accepted on nine items (L1–L5, L7, L8, L9a, L9b), each against goals
written as tests before the run. **What it does not say:** that this transfers to any codebase; the items were cut by hand.

## 7. Who writes the goals when an agent hands a task over

A task here is accepted against goals written as tests before the run. Written by hand they worked (section 6); the open part was who writes them when a
coding agent hands a task to the local model. A goal became a small record (its kind, the function it is about, and values), from which code renders the test
and one sentence a person can confirm; of 31 hand-written goals on the real project, 30 render from such records and behave as the originals (red before the
change, green after).

**The local model fills in the values: 1 of 5.** Three short probes came first. The first two ended 0 of 3 each, and what stopped them was the reply's
format: every rule that only the prompt's prose carried (which fields are code and which are words, what a constant may hold, how many goals) was broken, and
each fix removed one layer. With the rules carried by the reply's shape and by the renderer, 2 of 3 fills ended good, which is section 1 again. Then the
measurement on five items: the model writes the goals, a reader confirms each sentence against the request, the task runs on those goals, and it counts when
the result also passes the hand-written ones. Four of five fills ended good and all 13 sentences were confirmed. **Nine of those 13 goals were broken:** three
built no situation at all (an empty table, then assertions about its rows), three assumed a behaviour the request does not state, three held a slip that
only compiles once the change exists. No check saw it, because a broken goal is red before the change like a right one, and no sentence showed it, because
the sentence is rendered from the words the model writes beside the code, and the words were right. What the loop did with such goals: twice it wrote the
change as requested, saw the goals could not pass, and handed the task back naming the exact defect; once it bent the code to the goal and was accepted.

**A stronger model writes the records: 5 of 5.** Five fresh sessions of a hosted coding model (Sonnet), each given the request, the code as it is and one
check command, wrote 28 goals in 33 to 73 seconds; all 28 are green on the accepted changes, and each task was then accepted on the local model's first
attempt in 3 to 8 steps with every hand-written goal passing. It is not a controlled comparison: those writers also chose the kind, the function and the
number of goals, and could read the whole code. **And it is not free:** a record cost 40,000 to 55,000 tokens (0.21 to 0.33 dollars); on one task that is
more than the same hosted model needed to do the task itself (0.33 against 0.20).

**The whole chain, once.** One session handed a task in over MCP with a record it wrote (five goals, good at the first check), the local model did it in a
checkout of its own in three steps and 27 seconds, the session took the result and closed the review; the hand-written goals for that task pass on the result
(3 of 3), and code counted the session's tokens from its transcript: 74,272 up to the hand-in, 6,878 until it first looked at the result, 2,798 until the
review was closed. One run, one task the model had solved before on other goals: it shows the parts fit, nothing more.

**What it does not say.** A rate (one sample a task, five tasks, one project). That the stronger writer's goals are right in general: the check that says a
record is good says so for the broken ones as well, so the result rests on the writer. That handing a task over saves anything: the one cost comparison goes
the other way. EXPERIMENTS 2026-11-16 to 2026-11-26.

## 8. When the steps run out, look at the files

A run that used its last step was counted as lost, although its last step was sometimes the edit that made everything right. Of 134 recorded runs that had
ended that way, 110 final states are still on disk. Replayed: the loop's own acceptance takes 24, of which 21 are fully right by the hidden tests; with the stated goals
switched on it takes 17 of 86, of which 16 are right. The check a `done` runs is now also run once at the end of the budget (D-218). It changes a verdict,
never a run. **What it does not say:** what the model would have done with one more step. EXPERIMENTS 2026-11-16.

## 9. Related work

*Each source was read on 2026-11-14; the part read is named. Numbers of others are their own.*

**Harnesses for small local models.** *little-coder* (its README and its author's write-up of 2026-04-19) is a coding agent
tuned for small local models, with a one-line install and a plan mode. The write-up holds the model constant (a 9.7B Qwen at
4 bits, 32,768 tokens of context) and varies the scaffold: 45.56 % on Aider Polyglot against 19.11 % for the same model under
Aider's defaults, over two full runs. *SuperQode* (its release post of 2026-06-23) is an open-source harness framework "built
for local and open models from the ground up". Beside these, Locarness is not a product: every task needs its goals written
as tests, and it has no public benchmark number. What it adds lies elsewhere: one mechanism at a time with counts, on a fixed
benchmark, every prompt and reply stored.

**"Trust the harness, not the model."** A post under that title (LLMKube, 2026-06-22) states this record's thesis for a
local 27B and describes gates, a scope check and a "bite check": a new or changed test must fail against the code before the
change. That is the rule every guard here is held to (a check breaks it on purpose and must see the test go red). Theirs is
the account of one weekend; here each mechanism has its runs.

**Does the harness move the result, or only the cost?** Four papers since June 2026 measure it (abstracts read):
- *The Scaffold Effect in Coding Agents* (Vats, Golev; arXiv 2607.22585): two models across three harnesses on 50 tasks:
  up to 40 times the tokens per solved task, and pass rates 0 to 8 points apart.
- *Harness or Model?* (Arjmandi; arXiv 2609.11987): two frontier models, each under two harnesses, on a private suite: no
  average advantage for either harness (−1.25 and +1.25 points). Its tasks stay private, as this benchmark's hidden tests do.
- *Better Harnesses, Smaller Models* (Yang, Zhao, Wu, Kästner; arXiv 2607.08938): for small models on routine business
  tasks an adapted harness improved 16 of 21 task-and-model pairs.
- *An Empirical Study of Harness Design for Coding Agents* (Fan et al.; arXiv 2609.20804): planning "shifts from an accuracy
  scaffold for weaker models to a cost saver for stronger models", and context management matters more as the window tightens.

A practitioner's article (Topuz, Towards AI, November 2026; its first part read) gathers such evidence under the question in
this heading. **Where this record stands:** on the small-model, small-window side, which is where these papers also find the
harness moving the result. Nothing here says anything about frontier models.

**The 16k regime.** A guide to running Qwen3.8 on 16 GB cards (2026-10-12) puts a long single-agent session at 64K to 128K
tokens of context and notes that the model card's scores were run in the Claude Code harness at 256K. Every number here is
at 16,384 with thinking off unless stated. The search behind this section found no published measurement in that regime; it
was one afternoon's search, not a survey.

**Decisions shown to an agent before it edits.** Not new. One write-up (Howard, 2026-03-20) gates every edit behind a
review against the project's decision records, with Claude Code hooks; graphify's Claude Code integration uses hooks to
steer the agent to its code graph before it searches. The last section here is a prototype of the same idea.

**Handing work from Claude to a local model.** Two MCP servers read (*CC Token Saver*, *OllamaClaude*) expose a local model
as tools for small tasks. The savings they state are their own (the second: "up to 98.75% reduction"), and Claude reviews
what comes back. Neither returns a result checked against tests written before the run. Locarness does that part; what is
missing for the rest is in the limits below.

**What was read.**

| source | read | used for |
|---|---|---|
| little-coder, README (github.com/itayinbarr/little-coder) | the first part: what it is, install, plan mode | harnesses |
| "Honey, I Shrunk the Coding Agent" (itayinbarr.substack.com) | abstract, introduction, model setup | the two Polyglot numbers |
| SuperQode 0.2.0 release post (shashikant86.substack.com) | the opening | harnesses |
| "Trust the harness, not the model" (dev.to/defilan, from llmkube.com) | about two thirds | the thesis, the bite check |
| arXiv 2607.22585, 2609.11987, 2607.08938, 2609.20804 | the abstracts | the four bullets |
| "Does the Harness Move the Result or Only the Cost?" (pub.towardsai.net) | the first part | the question; its own ablation is not read |
| "Can a 16GB GPU Replace Claude Code?" (redreamality.com) | the first part | the 16k regime |
| "Stop your AI agent from ignoring your architecture" (dev.to/tompahoward) | the first part | decisions before an edit |
| graphify, Claude Code integration (graphify.com) | the first part | decisions before an edit |
| CC Token Saver (mcpservers.org), OllamaClaude README (glama.ai) | the listing; the first part | handing work over |

## 10. Limits of this record

- **A private, home-made benchmark.** Twenty items in one project, the hidden tests withheld so the benchmark keeps working.
  A reader cannot set these numbers beside anyone else's.
- **No public benchmark number** (R-758). No Aider Polyglot and no SWE-bench run. It is planned as its own line of work after
  the release. The published scores of this model were run at 256K context with thinking; this record runs at 16k without.
- **Small samples.** The slicing results are three items at five runs each; each place says so.
- **Handing work over from a coding agent is built end to end and has run once** (section 7). Built, off by default: a record of goals handed in with
  the task, a run in a checkout of its own, taking the result, and a count by code of the lines changed after acceptance and of the session's tokens. Not
  done: any real use. "Used as it is" was never measured over real tasks, nothing yet tells an agent when to hand a task over, and the one cost number goes
  against handing over.
- **Section 7 cannot be rerun from the public tree.** Its tasks are items of a private project; that project's code, the goals written for it and the
  measurement's harness are not published. What is published is the mechanism (the goal record, its renderer and its checks) with its own tests.
- **Standalone use, planning included, is not built.** Section 3 is the evidence gathered for it.
- **The web interface is a viewer** of runs, their steps and the open questions. It does not plan and does not edit.
- **One machine, one model.** Linux, Docker, LM Studio, one 27B build on a 16 GB card. The engine under LM Studio changed twice during the work without the
  app changing (three runtime builds between October and late November); since 2026-11-18 every run records which one it ran on, earlier runs do not.
- **Ageing.** The model-specific numbers age in months; what the mechanisms do should age more slowly.

## 11. A note: decisions that arrive at the moment they apply

Locarness was built with Claude Code. Its decisions are numbered
records, and hooks put the ones governing a file in front of Claude before it reads or edits that file. Similar gates are
public (see Related work). The mechanism was then made installable in another project (D-127) and tried there on three real tasks done by fresh sessions:
no hook error and no call over half a second, but the decision line arrived first for only 2 of 3 governed files and 5 of 8 name lookups were right, each miss
one named class; after three fixes the same sessions replayed give 7 of 7 and 5 of 5 (a replay, too few for a rate). Whether it changes what an agent does is
the comparison in section 4: it did not.

---

**How to rerun** (once the code is public): `uv run python -m bench.run --model <model> --label pl-<name> --items E15 --hooks
prove,minimap --no-profiles --restarts 0` (one E15 first attempt); `uv run python -m bench.split --item E15 …` (the hand-written
slices; `--item E15-gen` the code-written ones, which `uv run python -m spikes.slicer_compare --item E15` writes);
`uv run python -m spikes.e15_contract_study pl-<name>` (the widening, the first red check, the turn back, read from the
stored runs). Every run's prompts, replies and results are in its store.

---

## 12. 2026-12-25 Addendum: Small-Model Harness Lift & Proof-Hook vs. Quantization Ablation

Three additional empirical findings from the 2026-12-25 sweeps (`docs/BENCHMARKS.md` Section 2.1 and `docs/GBA_RECOMPILE_BENCHMARK.md`):

1. **Deterministic post-edit AST checks lift small models `4×` without changing weights:** Adding pure-AST `undefined_names()` hints in `editcheck.py`, bounding `_dedup_read` to the last 2 steps, and setting `edits_before_test=2` lifted `Qwen3.5-9B Q8_0` (`32K`, No-Think) from **`1/8` (`26m 14s`) → `4/8` (`15m 43s`)** with **`0` invalid steps, `0` blocked runs, and `0` regressions**. Widening context from `32K → 64K` on `9B BF16` gave zero pass-rate gain (`3/8` vs `3/7`).
2. **Proof hooks (`prove,minimap`) outweigh quantization bits:** In an unplanned ablation where `bench.run` ran with `hooks=[]`, `Qwen3.8-27B UD-Q4_K_XL` passed `5/5` visible suites (`accepted`) but hit only `1/5` full hidden passes (**`37/44 = 84.1%`** hidden assertions), while `BF16` hit `3/4` (**`33/34 = 97.1%`**). By contrast, `Qwen3.8-27B Q2_K_XL` *with* `hooks=['prove', 'minimap']` achieved **`23/24` (`95.8%`, `216/219 = 98.6%` hidden assertions)** — demonstrating that forcing edge-case proof tests before acceptance beats moving from 2-bit to 4-bit weights.
3. **Full-power defaults (opt-out):** Both `bench.run` (`prove,minimap`) and `lc headless` (`find_symbol`, `minimap`, `auto_split`, `docs/refs` auto-discovery, pre-flight split, rollback-on-failure, and auto-emitted `wave_escalation.md`) are now **ON by default** so benchmark and user runs never accidentally run stripped-down.
4. **VRAM-matched quantization vs. parameter-count proof (`~9.5 GB` VRAM each) & negative `#19 micro_cot` A/B (2026-12-26):** Across 3 independent rounds (`24` tasks) on the full-power stack (`parallel=2`, `0` invalid steps, `0` accepted regressions), **`Qwen3.5-9B Q8_0` (`9.53 GB` VRAM)** achieved **`6 / 24 (25.0%)`** full hidden passes (`122 / 219 = 55.7%` hidden assertions) vs. **`Qwen3.8-27B Q2_K_XL` (`9.15 GB` VRAM)** at **`23 / 24 (95.8%)`** (`216 / 219 = 98.6%` hidden assertions) — a **`3.8×` (`+70.8%`)** full-pass advantage for 2-bit `27B` over 8-bit `9B` at the exact same VRAM footprint. Meanwhile, prompting `9B` for bounded inline CoT (`#19 micro_cot=ON`) regressed hidden assertions from `64.4% → 39.7%` (`2.2×` slower) and was reverted to opt-in (`d9575d1`).
