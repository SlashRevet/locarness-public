# How a run works: one benchmark item, step by step

Example: **E13 "String literals and concatenation"**, run through the product loop
(`runs/p0/pl-read2-r1/E13-work/`, 2026-10-05). Everything below was read from that run's store.

## 1. Before the first step: the item and its workspace

- **The task** is the item's `request` from `bench/spreadsheet/items.toml`: a precise spec (STRING tokens with `""`
  escapes, a `Str` AST node, the `&` operator with its precedence, how `=`/`<>` compare text, …).
- **The workspace** (`E13-work/ws/`) is the reference solution after E12 (`sheet/`: 11 files) plus the **visible**
  tests of E01–E13 (`tests/`). The model may write only `sheet/`; `tests/` is protected.
- **Two kinds of tests:**

  | | File | Tests | Who sees them |
  |---|---|---|---|
  | visible (the acceptance) | `tests_visible/test_e13_strings.py` | 5 | the model, in its prompt and via `run_tests` |
  | hidden (the score) | `tests_hidden/test_e13_strings_hidden.py` | 10 | **nobody during the run**; only the scorer afterwards |

  The visible tests are a subset, so passing them doesn't guarantee passing the hidden ones: that gap is
  what E06 showed. Hidden tests may only check what the request states.
- **The plan item:** the runner turns the request into an approved plan item (P-001) whose acceptance is
  `python3 -m unittest discover -s tests -t .` (every visible test, E01–E13), with a budget of 20 steps.

## 2. Step 1: the first prompt

Two messages, built fresh by code (nothing is kept in the model between steps, D-012):

- **system** (1.3k chars): who it is, the reply format (exactly one JSON action), the 7 actions (`read_file`,
  `write_file`, `append_file`, `replace`, `run_tests`, `done`, `to_plan`), and the rules (change only writable
  files, never tests; prefer `replace`; run the tests before `done`; decisions are binding).
- **user** (20k chars, about 5.9k tokens), stable parts first so the server can reuse its cache (FEED-5):
  1. `# Project conventions`: the project spec (Decimal numbers, error values, module layout, …)
  2. `# Task P-001: …`: the request, then "Acceptance: `…` must pass."
  3. `# Steps so far`: "(none yet)"
  4. `# Current files`: every file of `sheet/` in full, plus the item's visible test `tests/test_e13_strings.py`
  5. "Return the next action as one JSON object."

The model answers with one action, constrained by a JSON schema (it can't answer anything else). In this run:

```json
{"note": "Add a frozen Str dataclass to the AST and include it in the Node union.",
 "call": {"action": "replace", "args": {"path": "sheet/ast.py", "old": "...", "new": "..."}}}
```

**The reply form (D-201).** That is the default form, `json`. A server that cannot force a format (FreeToken refuses
`response_format`, R-601) runs with `reply_form = "template"` (`[model]` in the project config, or the bench's `--cfg`):
the system message asks for the owner's labelled form instead, no schema is sent, and code reads the reply into the same
step:

```
NOTE: Add a frozen Str dataclass to the AST and include it in the Node union.
ACTION: replace
PATH:
<<<
sheet/ast.py
>>>
OLD:
<<<
...
>>>
NEW:
<<<
...
>>>
```

A block's text is taken as written (no escaping). With `repair_turns = 1` a reply that does not read goes back to the
model once inside the same step, with the error; the first reply is kept as an EV record and the step carries a
`repair_turn` metric. The store keeps the raw reply in `steps.output` and the read step in `steps.call`, which resume,
the web step log and the bench read (`store.stored_step`). A bench run on FreeToken (the server started by hand):

```bash
uv run python -m bench.run --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-ft-tpl-r1 \
    --items E08 --no-profiles --restarts 0 --cfg reply_form=template --cfg repair_turns=1
```

**The continue turn and the model profile (D-215, dark).** A model that reasons on every step (gpt-oss-20b) can spend the whole
output cap inside its reasoning and return nothing. With `step_turns = "continue"` (`[model]`, or the bench's `--cfg`) such a reply
is continued once inside the same step: the same messages, then the reasoning as the assistant's content, then one fixed line asking
for the step. The step's record is the follow-up's conversation, both calls' reasoning and the summed tokens and seconds, with
`continue_turn` and the first call's numbers as metrics; a follow-up that is cut too is the cut-off of today. A repair turn, when
configured, comes after it. The model's context, slot count, step cap, reasoning level and sampling are one named entry of
`backend.PROFILES` (`gpt-oss-20b`), read by the load (`lc model up gpt-oss-20b`), the preflight and the step call; the bench takes it
with `--model-profile`. **What a load and a run record about the engine (D-213's amendment, R-882, R-902):** LM Studio's llama.cpp runtime updates apart from the app, and the draft setting (`--spec-type`) changes what the model writes at temperature 0, so `lc model up` and `lc model status` print one line (`engine: <runtime package> <version>, draft off | draft on (<type>), …`), read without a model call from the running `llama-server` whose model file the load log names (only an allow-list of its flags is read; the API key in its command line never is) or, for our own server, from the configured binary and flags. `lc model up`, every run's start (an EV record linked to the item, in the `model_load` domain) and a bench set's `summary.json` (`config.engine`) keep it, and say in one line when the package, version or draft setting differs from the last recorded one. It is recorded, not enforced: PRE-1's verdict does not change, and an engine that cannot be read (no process, or two) is recorded as unknown with its reason.

```bash
uv run python -m bench.run --model locarness --label pl-gptoss-cont-e08-r1 --items E08 --hooks prove,minimap \
    --no-profiles --restarts 0 --model-profile gpt-oss-20b --cfg step_turns=continue
```

## 3. Every following step

The harness executes the action (applies the edit, runs the tests in the Docker sandbox, …), records the
step in the store (prompt, output, result), and builds the **next prompt from scratch**: the same prefix,
the history grown by one entry (`[1] note … action … result …`), the current files rebuilt. Guards add
notices to a result (LOOP-1 "the files are back to an earlier state", LOOP-2 "edited 3 times without tests"),
refuse what isn't allowed (writing `tests/`), or end the run (STEP-1, LOOP-4).

## 4. The end

- `done`: the acceptance runs; if it passes, the run is **accepted**, otherwise the failure is the result and
  the run continues;
- `to_plan`: the model hands the item back with a reason (e.g. a conflict it can't resolve);
- **blocked** (LOOP-4: the second circle), **budget** (20 steps), or **error** (STEP-1, a model failure).
- **the budget's last step is checked by code (D-218):** a run that has used its last step is not simply `budget`. Once, code runs what a
  `done` runs (`Run.check_done`: the acceptance, then every hook's `after_accept`, so the proofs and the earlier rules with `prove`) on the state
  that is there. A state that passes ends the run as **accepted**, marked: the summary block says `Done by: code at the budget's end (D-218)`, the
  report's `guards.budget_done` is 1 (GREEN-1's `green_done` is the other member of the class: code said done, not the model), an EV record
  `final check at the budget's end` holds what the check returned, and the last step has a `final_check` metric. A state that does not pass ends as
  `budget`, as before, and the restart follows. The model is shown nothing and gets no step; `RunConfig.final_check = false` (`--cfg
  final_check=false`) restores the old ending for a set that must be compared with an older one. Counted before it was built on the 110 final
  states still on disk of 134 budget endings: 24 taken, 21 fully right (EXPERIMENTS 2026-11-16), and the built path took the same 24.

**budget** counts steps, not tokens (and a run at its budget gets the final check above, so `budget` now means: the steps ran out on a state a `done` would not have accepted): 20 plus 2 per proof goal (BUDGET-1; E15 28, E13 34; on a project, `lc item add --goals`
sets it from the item's own goals file, D-124: L9a 20 + 2 × 4 = 28). No run on record lost to the
context window; the arm's budget endings are E15's contract change under callers (EXPERIMENTS.md, 2026-10-12).

**A lost attempt runs once more (D-105, D-117).** An attempt that ends in one of the escalation's endings starts again on
the item's start state with a fresh history and budget, at most `restarts` times (1). `same` (D-105) answers
`blocked` with the same profile; `think_second` (D-117, the default since R-370) answers `blocked` and `budget` with thinking on
(D-112's `THINK`); `error`, `to_plan` and `interrupted` never restart. The bench scores the last attempt and keeps the first
as `<item>-a1.jsonl`; `lc run` keeps the lost attempt's edits on its try branch (D-031), prints one line per attempt, and
`run_status` names the next run. Outside git nothing restores the start state, so the product path does not restart there.

**Where the run's files are: the project's working tree, or a checkout of its own (D-221).** By default (`[run] checkout = "workspace"`) a run works in the project's own
working tree, which has to be clean (D-035), and an accepted change is one commit on the checked-out branch. With `[run] checkout = "worktree"` an item's first run (and a goal record's
check and install, D-219) happens in a git worktree of the project under `~/.cache/locarness/checkouts/<project>/<item>` on a new branch `locarness/<item>` cut from the project's head,
checked out with Unix line endings whatever the repository's setting says; the run's files, its sandbox, the clean-tree rule, the commit, the try branches of lost attempts and the
restart's start state are all there, and the owner's working tree is neither read for cleanliness nor written. The store, the config, the door's files and the vocabulary stay the
project's. `run_status` and `get_diff` name the branch and the checkout, `lc delegated` says "result not taken" until `lc take ITEM` (MCP `take_item`) merges the branch into the project's
checked-out branch (fast-forward where possible, else a merge commit; refused, changing nothing, when the merge would not be clean or the result touches a file the working tree has changed,
line endings aside), after which the checkout is removed and `lc review-done` counts from the accepted commit as before. `lc checkouts` lists what exists; a dropped item's checkout is removed
(its branch stays); a branch with a result nobody took is never deleted. What a build needs from outside the project is `[sandbox] mounts` (host folders, read-only, at most one writable under
`~/.cache/locarness/`) and `[sandbox] env`, applied to every sandbox call of the project.

## 5. After the run: the score

The scorer copies the workspace, adds the hidden tests of E13 **and of every earlier item**, and runs them:
E13's own hidden tests give `hidden 10/10`; a failing earlier hidden test is a **regression** (something that
worked before is broken). An item counts as fully right when it was accepted AND all its hidden tests pass.

## 6. Two different things called "tokens"

- **The model's token budget (the harness).** The model reads and writes in tokens; the loop plans each step within
  `RunConfig.context_tokens` (16,384, D-034), keeps `output_reserve` (2,048, OUT-1) free for the answer, and caps one
  answer at `max_output_tokens` (4,096, STEP-1; on a user project the owner's `[model] max_output`, and `think_max_output`
  (16,384) for a thinking run or attempt, D-118; the request's `max_tokens`, where the server stops a step; a thought counts
  inside it, so LM Studio's Reasoning Budget (8,192, D-113) stays below it). Files above `file_clip` (12,000 characters) are named by size and
  top-level names instead of shown (VIEW-1). The work itself is sliced into benchmark items, one request each.
- **The spreadsheet's tokenizer (`sheet/tokens.py`, what the model builds).** It cuts formula text into pieces
  (`=A1+2` → REF `A1`, OP `+`, NUMBER `2`). E15 (absolute references) must teach it `$A$1`, `$A1` and `A$1`. The hard one
  is `A$1`: before E15 a letter starts the word branch (`[A-Za-z][A-Za-z0-9]*`), which takes `A` and leaves `$1`, an
  unexpected character. The reference solution tries an absolute-reference pattern **before** the word branch whenever
  the character is `$` or a letter, and keeps it only if the match contains a `$` (`ref/sheet/tokens.py`, `#@ when since
  E15`). A branch added only for `ch == "$"` handles `$A$1` and `$A1` and still fails `A$1` (the row-absolute shape,
  R-030: unsolved in all 21 partial runs on file then). E15's second trap is `parse_ref`'s return shape: widening it to
  four values breaks its callers in `sheet.py` (`too many values to unpack`, D-089, R-191).

## 7. A run on a Rust project (D-108)

Everything above is the same; what changes is answered by one object, the run's **language**, chosen from the item's
acceptance command (`cargo test …` → Rust; anything else → Python, value for value as before):

| | Python (the bench) | Rust (a real Rust project) |
|---|---|---|
| the sandbox | `locarness/sandbox:1`, 2 GB, 2 CPUs, 120 s per command | `locarness/sandbox-rust:1` with the crates vendored in the workspace, the caps the project's `.locarness/config.toml` sets (`[sandbox] image, memory, cpus, test_timeout`; a real Rust project: 6 GB, 4, 600 s) |
| the goals | `tests_proof/test_*.py`, a method per goal, its docstring the sentence | `tests/goals_*.rs`, a `#[test] fn` per goal, the `///` line above it the sentence; one file per item, because a file that does not compile fails every test in it; the item names its own (`--goals`, D-124), and only that file is its goals, the earlier items' files frozen and run by the acceptance (D-125) |
| the proof command | `python3 -m unittest discover -s tests_proof -t . -v` | `cargo test --offline --test goals_L9a` (the item's own goals file; without `--goals` every goals file is named, as before D-125) |
| the regression proofs | `tests_regress/`, earlier items' proofs | the project's own tests, which the acceptance runs: the acceptance is `cargo test --offline --no-fail-fast`, because plain `cargo test` stops at the first failing test target and would skip them while a goals file is red |
| the digest the model sees | `testreport.py` on unittest's `-v` output | `testreport_cargo.py` on libtest's output: counts over every test binary, each failing test with its assertion and place, a compile error as a failure of its file, with the code at its place and rustc's label (D-121: `· at export.rs:168: out.push("|---|"); (expected `char`, found `&str`)`); a compile error anywhere stops cargo before any test runs, and the digest says so |
| the edit checks, the contract reader, the mini-map | live | silent, and the model is told so with the project conventions ("the compiler is the check"); the mini-map emits no lines rather than calling every name new |

**When the files do not fit (D-116, FEED-1's first form):** a real project's files can exceed the window (a real Rust project: 221,000 characters under `app/` against 32k), so the prompt builder falls back to a cut, and under a cut the view ranks the files by relevance to the item: the files the run read or edited, the files the request names (a backticked path by its tail, a backticked name by the one file declaring it), the goals files, the files next to those, then the rest smaller first, and assets or docs never whole while source files are cut. Under budget nothing changes, so the bench's prompts are byte for byte as before. On L1's start state that turns four whole files (three of them sample logs) into eight (the grouping module, the goals file, the issues folder) for about 6,700 tokens.

What a Rust run looks like from the model's side while a goals file names something it has not written yet: every
`run_tests` answers with one line, the compiler's error and its place; the project's forty tests reappear the moment the
build passes. Before a run, the workspace copy is warmed once (`cargo build --tests --offline`, 96 s on a real Rust project), so ACCEPT-0
and the loop's test runs take seconds. The whole shape was measured on a copy of a real Rust project on 2026-10-12 (EXPERIMENTS.md).

## 8. From your todo to a run, today (R-376)

What a person does today to get a todo run on their own project, and what is still done by hand. L1 on the a real Rust project copy is the
example (`runs/rust_project-copy`, P-001, 2026-10-12, EXPERIMENTS.md).

| step | who does it today | planned |
|---|---|---|
| cut the todo into items, one or two files each, a contract change as add-beside / move callers / remove old | Claude, by hand (`docs/RUST_PROJECT_ITEMS.md`), the owner rules | PLAN-8's slices and the files a slice needs (PLAN-8 (3), L4's case, R-510), PLAN-2's split (nothing built) |
| write the request text the model reads (names in backticks, R-212) | Claude, by hand | the planner (PLAN-10 (2)) |
| write the goals: one sentence and one test each, red on the start state | Claude, by hand (`tests/goals_L1.rs`), put into the project's `tests/` before the run; **or a goal record** (D-219): the one who delegates writes each goal's kind, subject and values as a TOML record and hands it in with the item; code checks it on the workspace's head, renders the goals file and the sentences, commits it alone and adds the item (`lc goals check`, `lc item add --record`, MCP `check_goals` and `add_item(goal_record=…)`) | the planner, or the local model first (PROVE-2, TEST-1's mechanism), open as PLAN-10 (c); the local model's fill of a record is parked (R-894) |
| add the item, approve it | `lc item add`, `lc approve` | the UI (UI-1…UI-11; built so far: the shell with the runs as threads, D-130, and the questions panel, D-131; the chat bar's Plan \| Execute switch shows the mode but does not send yet, so the web UI adds no item and approves none; its one write is an answer to an open `Q` record) |
| run it: steps, tests, guards, one restart with thinking | Locarness, by itself (`lc run`, MCP `start_run`) | – |
| a failed run back to the planner | the owner reads the store | PLAN-10's handback |
| the run's files: the project's tree, or a checkout of its own (D-221) | `[run] checkout = "worktree"` in the project's config (the owner's word); then `lc run` works on branch `locarness/<item>` outside the project, and the delegating session or the owner calls `lc take ITEM` (MCP `take_item`) to bring an accepted result in; `lc checkouts` | – |
| the review closed and goal 2's measure (D-220) | the delegating session calls `lc review-done ITEM` (MCP `close_review`) when it has finished reviewing and fixing an accepted item; code counts from git how many lines of the accepted change are gone or altered at that head (`changed`; 0 is *used as is*) and the lines later commits added beside them (`later`), and keeps it with the item; `lc delegated` (MCP `delegated_items`) lists every item with a run: goals, runs, the accepted change, the review (provisional at the current head until closed), the engine; the delegating session's tokens come from the door's hook: after `add_item`, `start_run`, `run_status`, `get_diff` and `close_review` (any MCP server name) it appends a mark of the session's usage read from its transcript (numbers only) to `.locarness/token_marks.jsonl`, and the report shows the tokens hand-in to first look and first look to closed review per session ("no marks" when the hooks are not installed or the item was handed in by `lc`; `lc hooks install --write` adds the hook, owner's word per project) | – |

**What is the same as the bench, and what is not.** The loop, the guards, the goals as proofs (`--hooks prove,minimap`) and
D-117's restart are the same code. A project's settings come from its `.locarness/config.toml` (the model, the `wide-32k`
or `gpt-oss-20b` profile (D-215: a reasoning model's cap, level and sampling come with it), the step budget, the sandbox, the output caps of D-118; without `[run] restarts`/`escalation` the defaults apply: one
restart, with thinking). The bench alone has hidden tests (the project's goals stand in for them, PLAN-10 (1)) and chooses
thinking per item from its table (D-112); a project run starts without thinking. The same item text, goals file, start state
and config give the same mechanism, not the same outcome: the model samples (E15 on the arm: 65 of 112 fully right).

```bash
# on the a real Rust project copy: how L1 entered (the goals file tests/goals_L1.rs was placed before), and how it reads back
cd runs/rust_project-copy
uv run --project ../.. lc item add "L1 Issue grouping is idempotent" --goal "$(cat request.txt)" \
  --primary app/src/features/issues/issue_grouping.rs --accept "cargo test --offline --no-fail-fast" --hooks prove,minimap
# since D-124/D-125 an item names its own goals file; the budget becomes 20 + 2 per goal (prints "budget 28: …" for L9a's 4)
uv run --project ../.. lc item add "L9a The variant, its names and the palette" --goal "$(cat request.txt)" --primary issues \
  --accept "cargo test --offline --no-fail-fast" --budget 20 --hooks prove,minimap --goals tests/goals_L9a.rs
uv run --project ../.. lc approve P-001 && uv run --project ../.. lc run P-001   # GPU: the owner's go first
uv run --project ../.. lc show P-001        # the request as stored, its evidence, proposed → approved → active → done
# a goal record in place of a goals file (D-219): check it, then add the item on it; nothing is written for a record that is not good
# (Rust goals go to tests/goals_NAME.rs, Python goals to tests_proof/test_NAME.py; the workspace must be a clean git repository and no run active)
uv run --project ../.. lc goals check --record record.toml --goal-file request.txt --accept "cargo test --offline --no-fail-fast" --goals tests/goals_L2.rs
uv run --project ../.. lc item add "L2 Facet values with counts" --goal "$(cat request.txt)" --primary issues \
  --accept "cargo test --offline --no-fail-fast" --hooks prove,minimap --record record.toml --goals tests/goals_L2.rs   # prints the id, then each goal's sentence
# the web UI shows runs and answers open questions (D-131); it never adds or approves an item
uv run locarness-ui --workspace runs/rust_project-copy --port 8765
```

## 9. In routing terms: a pipeline with a gate, not a context relay (the owner's question, 2026-10-11)

Against a routing chart's vocabulary (pipeline: each output feeds the next; context relay: one call hands its long
context to the next), Locarness's planner and executor are a **pipeline with an owner's gate and a code-built handoff**:

- **Pipeline, yes.** Plan mode proposes an item; the owner approves it; code mode runs it; its summary block and EV
  records feed the next planning exchange, and a failed run goes back to the planner (D-014, PLAN-10). The same 27B model
  plays both roles with a different action schema per mode; there is no second model.
- **The gate.** Plan → code never flows on its own: it waits for `/code P-###` (D-014, PLAN §10.2 "switching is
  asymmetric"). Code → plan the model may do alone (`to_plan`).
- **The handoff is a record, not an output.** What reaches the executor is the item: its goal, acceptance check,
  domain and budget, as a `P-###` record, plus what code builds around it (the mini-map, the files, the binding records).
  Not the planner's text, not its context.
- **Context relay, no.** Nothing hands a context from one call to the next: every step gets a fresh prompt built by the
  feeder from the store (D-010, D-012). Inside a run the prefix is frozen and only the run tail grows (FEED-5), which
  reuses LM Studio's cache; the older tail collapses to one-liners by code. That is compaction by code within one
  model's run, not a relay between models.

Example, from the E08 store under `runs/p0/pl-q3think2-r3/E08-work/store.db` (open it with
`uv run locarness-ui --store E08=<that path>`): item `P-001` is the handoff record; run 1's three steps each carry the
whole prompt they saw (the inspector shows it); the summary block `[graph.1]` is what the planner would read next.

## Runnable example

```bash
# the run's steps, one line each (READ-1)
uv run python -m spikes.p0.trace pl-read2-r1          # failed items only; for one exact run label
# the exact first prompt of E13, as sent
uv run python -c "import json,sqlite3; r=sqlite3.connect('runs/p0/pl-read2-r1/E13-work/store.db').execute('select prompt from steps order by rowid limit 1').fetchone(); [print(m['role'].upper(), m['content'], sep='\n') for m in json.loads(r[0])]"
# the visible and the hidden tests of E13
sed -n 1,40p bench/spreadsheet/tests_visible/test_e13_strings.py
sed -n 1,40p bench/spreadsheet/tests_hidden/test_e13_strings_hidden.py
# run E13 yourself through the product loop (needs the model loaded, ~2 min)
uv run python -m bench.run --model p0 --label pl-demo-r1 --items E13
# section 6: the harness's token budget, and why E15's `A$1` breaks the word branch
uv run python -c "from locarness.run_types import RunConfig as C; c=C(); print(c.context_tokens, c.output_reserve, c.max_output_tokens, c.file_clip)"
uv run python -c "import re; w=re.compile(r'[A-Za-z][A-Za-z0-9]*'); [print(s, '->', (m.group() if (m:=w.match(s)) else None)) for s in ('A1', '\$A\$1', 'A\$1')]"
# section 4: which endings restart, and the profile of attempt 2, per escalation (D-105, D-117)
uv run python -c "from locarness.attempts import ESCALATIONS as E; [print(e.name, e.restart_on, e.profile_for(2)) for e in E.values()]"
# a restart with thinking on the bench (E15, the arm's budget loser; GPU, the owner's go): --escalation think_second
uv run python -m bench.run --model p0 --label pl-demo-r2 --items E15 --no-profiles --escalation think_second --context 32000 --max-output 16384
```
