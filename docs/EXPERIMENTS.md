# Experiments

Measurements of design rules after P0 (P0 itself: P0-RESULTS.md). Each entry: what was
tested, how to rerun it, the result, and what it decided.

## One delegation end to end, rehearsed on a copy of the owner's project: the method, fixed before it starts (R-918, R-919, R-920) — 2026-11-26 · **the chain held once: the record good at its first check (five goals), the run accepted on its first attempt in 3 steps and 27 model seconds in a checkout of its own, taken by fast-forward, the review closed with 22 of 22 lines kept; the hand-written goals for the task pass on the result (3 of 3); the session cost 0.55 dollars and 154 seconds; three gaps seen (no call returns the record's format, the take leaves no token mark, the session could not wait with a plain sleep). One sample: no rate**

**The question.** Every piece of the delegation path is built and proven apart (D-219, D-220, D-221), and no delegation has ever gone through all of it: a session that hands an item in over MCP with a goal record it wrote, the local model running it in a checkout of its own, the result taken and the review closed, with the door's hook marking the session's tokens. Does the chain hold once, with the real model? One sample: it shows what happens, not how often. Its result goes into the findings as it is; nothing is fixed after it for the release (R-919).

**Method.** A copy of the owner's a real Rust project outside this repository (`~/.cache/locarness/r920/rust_project`, its head `d47a9a2`, its Locarness config as set on 2026-11-19: runs in a checkout, the Rust sandbox, the crates and the build cache mounted from outside), with the door's hooks as installed there. The model loaded by `lc model up` in the copy and checked by PRE-1 before the session starts and after it ends. One headless Claude Code session on Sonnet, started in the copy with the Locarness MCP server for that copy, allowed to read and search, to wait, and to call the Locarness tools; it may not edit a file or run any other command. Its prompt: the task (the request of L2, facet values with counts, which this project's head does not have), and the instruction to have the local model do it through the tools: write a goal record, check it, add the item with it, approve, start the run, wait for its end, read the diff, take the result and close the review if it would use the change as it is, and say what happened at each step. **Given by hand, and a finding in itself:** the record's format page (the one the measurement's writers had), because no call of the product returns it. Capped at 1.25 dollars (the owner was told "about 1 dollar") and 14 minutes, which is also the card's limit; estimated 5 to 12 minutes loaded.

**Recorded, no bar.** For each step whether it happened and what came back: the record's check (how many tries), the item, the run (its ending, attempts, steps, the model's seconds), the diff read, the take, the closed review and its count; the token marks and the spans the report shows; the session's turns and cost; whether the copy's working tree was touched before the take. A step that fails is read from its raw record (the session's transcript, the run's steps) before a cause is named.

**What it will NOT say.** A rate; anything about the owner's own sessions; whether the result is good code beyond the goals and the project's suite.

**Result (2026-11-26, 23:07 to 23:10; `main` at `e57e2e6`; `~/.cache/locarness/r920/out/`).** The model loaded by `lc model up` in the copy (`qwen3.8-27b@q2_k_xl`, profile `wide-32k`, loaded in 157 s; PRE-1 "the load is the configured one" before the session and after it; engine `llama.cpp-linux-x86_64-nvidia-cuda12-avx2 2.80.1`, draft off). The session ended by itself after 154 s with exit 0 and 0.55 dollars of the 1.25 cap. Its calls, counted from its transcript, each tool-use id once: Read 3 (the format page and two source files of the copy), Grep 1, Glob 1, Bash 4 (all waits), ToolSearch 1, and one each of `check_goals`, `domain`, `add_domain`, `add_item`, `approve_item`, `start_run`, `get_diff`, `take_item`, `close_review`, `delegated_items`, with `run_status` three times.

| step | what happened |
|---|---|
| the record | five goals; good at the first `check_goals`, no second try |
| the item | P-001 "Add IssueTable::facet_counts"; the goals file committed on the item's branch as `82b52e8` (by path, D-219) |
| the run | accepted on the first attempt in 3 steps (one `replace`; `run_tests`: 115 tests passed and the five proofs passed; `done`), 26.9 model seconds, in its own checkout (D-221); the copy's working tree untouched until the take |
| the diff | read once with `get_diff` |
| the take | fast-forward of the copy from `d47a9a2` to `3ce19d1` |
| the review | closed as used as it is: 22 of 22 lines kept, 0 changed (EV-030) |
| the tokens | marks for `add_item`, `start_run`, three `run_status`, `get_diff`, `close_review`; the report: 74,272 to the hand-in, 6,878 from there to the first look at the result, 2,798 from there to the closed review (without cache reads) |

**Checked apart from the session.** The change read: `facet_counts` sums per value in a map and sorts by count descending, then by value, as the request states. The hand-written goals file of L2 (`runs/d217/hand/goals_L2.rs`; not in the copy, and the session read only the format page and two source files), put into a throwaway checkout of `3ce19d1` and run in the sandbox image with the copy's mounts (`cargo test --offline --test goals_hand_l2`, log `~/.cache/locarness/r920/out/hand-l2.log`): `3 passed; 0 failed`. The copy's tree after the take: clean, the two untracked entries it had before. The real a real Rust project: untouched, head `d47a9a2`.

**Three gaps, seen and not fixed (R-919: the rehearsal is a finding, not a fix list).** (1) No call of the product returns the goal record's format: the MCP server's instructions say "write a goal record" and the page that says how was given by hand; without it a session has to guess the format or read this repository. (2) `take_item` leaves no token mark: the door's hook matches `add_item`, `start_run`, `run_status`, `get_diff` and `close_review` (D-220), so the report's last span runs from the first look to the closed review with the take inside it, unseen. (3) The session wrote that a plain `sleep 30` was blocked by its harness and it waited with background commands; a wait for a run's end is a thing a client has to do, and no call does it (a `run_status` that waits is the obvious form).

**What it says.** The parts fit: one session, with the tools and one page of format, got a task done by the local model and closed it, and code counted what it cost the session. **What it does NOT say.** A rate. That handing over pays: 74,272 tokens to hand in a task whose change is 22 lines is the same picture as A2's cost table. Anything about a task the model had not met: L2 is an item this model solved before on other goals (2026-11-13, 2026-11-17), chosen because the copy's head lacks it. Anything about the owner's own sessions.

## Does the multi-token-prediction draft change what the model writes, or only how fast: the method, fixed before any call (R-882, R-901, `spikes/replay_calls.py`) — 2026-11-18 · **it changes what is written: each setting repeats itself exactly on fresh loads (8 of 8 off against off, 8 of 8 on against on), and off against on the replies differ in 3 of 8 prompts, from the tenth, the 45th and the 441st character on. All 32 replies are valid steps. Whether the difference is for better or worse is not measured**

**The question.** The owner asked whether the way the model is loaded changes results (R-882). One load setting differs between the two profiles in use: `fast-16k` runs with the multi-token-prediction draft, `wide-32k` without it (D-034, for memory). The records hold its speed (D-078) and nothing on whether it changes the text. Speculative decoding is meant to change speed only; this checks it on our prompts.

**Method.** Our own `llama-server` (D-122), the binary LM Studio runs today (`llama.cpp-linux-x86_64-nvidia-cuda12-avx2-2.67.0`), the official `Qwen3.8-27B-UD-Q2_K_XL.gguf`, one slot of 16,384 tokens, LM Studio's flag list of 2026-11-17 for this file (read from its process line), and one difference between the two arms: `--spec-type none` against `--spec-type draft-mtp --spec-draft-n-max 3 --spec-draft-n-min 0 --spec-draft-p-min 0` (the draft flags LM Studio passed on 2026-10-15; every flag checked against this binary's `--help`). Configs in `runs/r882/off` and `runs/r882/on`. Eight recorded step prompts of yesterday's accepted runs (`runs/d217/measure2`: L1 steps 1 to 4, L2 steps 1 to 3, L3 step 4; 13,500 to 14,300 tokens each), sent again with the loop's own constrained reply, thinking off, **temperature 0**, at most 1,024 tokens. Four passes, each on a fresh load, in the order off, on, off, on.

**Counted.** Per prompt, whether two passes' replies are the same text, character for character: off against off and on against on (is the engine repeatable at temperature 0 at all), then off against on. Per pass: completion tokens over the calls' seconds (a call's seconds include reading its prompt, so this is not the engine's own generation rate), and how many replies are valid steps.

**Reading, fixed now.** If off against off and on against on are the same in all eight, then off against on decides: the same in all eight means the draft changed no text on these prompts; any difference means it changes what is written, the first differing place is shown, and whether that matters for results is then a measurement of its own (the owner's: a line of work). If a setting does not repeat itself, identity cannot decide; then the three counts are reported side by side and nothing is concluded from eight prompts.

**The card.** Four loads and 32 calls, an estimated 6 to 10 minutes, stopped at 14 minutes. Run when no sandbox container of ours is working, since the constrained reply's sampling runs on the CPU.

**Result (2026-11-18, 16:54 to 17:01; the code as `a3bcb02`; four loads of `llama-server` 2.67.0, the flags as fixed, read back from each process line; 400 seconds from the first load to the last stop; outputs in `runs/r882/`, compared by `runs/r882/compare.py`).**

| | off, pass 1 | on, pass 1 | off, pass 2 | on, pass 2 |
|---|---|---|---|---|
| valid steps | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| completion tokens | 1,555 | 1,472 | 1,555 | 1,472 |
| seconds of the eight calls | 59.7 | 48.8 | 59.2 | 49.4 |
| tokens per call-second | 26.0 | 30.2 | 26.3 | 29.8 |

**Off against off: the same text in 8 of 8. On against on: 8 of 8. Off against on: 5 of 8** (both pairs of passes alike). The three that differ: L2's first step (from the tenth character: "I need to add a `facet_counts` method…" against "Add the facet_counts method…"; 365 against 345 tokens), L1's last step (from the 45th; 111 against 120), L3's fourth step (from the 441st, inside the new code's doc comment; 573 against 501). In each of the three both replies are the same action (`replace`, `done`, `replace`) and both are valid.

**Read as fixed beforehand.** Each setting repeats itself, so identity decides, and it says: the draft changes what the model writes at temperature 0, on three of these eight prompts. That is not what speculative decoding is meant to do; why it happens here is not established (a guess, not checked: where two next tokens are nearly tied, evaluating several tokens in one batch may tip the choice the other way). Nothing here says which text is better: three pairs of valid steps that word things differently.

**What it means for the records.** `fast-16k` (with the draft) and `wide-32k` (without) are not the same model setting with more room: a run on one is not a run on the other even at temperature 0. Numbers of the two profiles were never pooled in the record (the bench runs on `fast-16k`, the a real Rust project items on `wide-32k`), and they should stay apart. Speed on these calls: about 15 % more tokens per call-second with the draft, on calls that spend most of their time reading a 14,000-token prompt; on the longest reply 45.5 against 35.8 tokens a second.

**What it decided (R-902).** The finding is recorded; no setting is changed. Whether the draft makes results better or worse would need a measurement of its own, and one able to show a direction is large: on E15, whose rate on the arm is 58 % (65 of 112), about 120 runs an arm are needed to tell 58 % from 75 % (two proportions, 5 % two-sided, power 80 %), near five hours of the card. That is the owner's to start (R-903).

**What it will NOT say.** Anything about LM Studio's own load, which uses its own chat template file where our server uses the model file's (D-122 found our server lower on E15 for a reason not measured). Anything about temperature 0.3, where two passes differ by sampling anyway. A speed claim beyond these eight prompts.

## Claude's goal records in place of the hand-written ones, on L1 to L5: the method, fixed before any session and any run (FOUNDATION §9 A1 after R-894; R-895, R-896) — 2026-11-17 · **5 of 5 items count; the criterion of 4 of 5 is met. Five fresh Sonnet sessions wrote 28 goals in 33 to 73 seconds and 0.21 to 0.33 dollars each; every record was good, all 28 goals are green on the accepted change, and each run was accepted on its first attempt in 3 to 8 steps with every hand-written goal passing. Not a controlled comparison with the local model's fill (1 of 5): the writer also chose kind, subject and the number of goals and could read the whole start state. For L3, writing the goals cost more than a Sonnet session doing the item itself (0.33 against 0.20 dollars)**

**The question.** The entry below measured the local model filling the goals: 1 of 5. The owner then ruled that in goal 2 the one who delegates writes the goal records (R-894). So: when a Claude session writes the records (kind, subject, values) from the request and the code as it is, does a run accepted on those goals also pass the goals a person wrote by hand? One sample an item: a count, not a rate.

**Method, per item, L1 to L5.**
1. **Write.** One fresh headless Claude Code session on Sonnet (R-895), started in a folder outside this repository (no `CLAUDE.md` of it above, R-856; on disk, R-861) that holds the item's kit and nothing else: the request (the text of `docs/RUST_PROJECT_ITEMS.md`), the record's format with one example record from an item outside the five (L7), the item's start state as plain files without history and without the hand-written goals file, and one check command. The session may read and search, write its record, and run the check; the check runs the record through the code's own path (parse, render, the start-state check) and shows nothing of the accepted change. The prompt, the same for every item but its number: "You are handing a coding task to another model, which will do it. Its work is accepted when the goals you write pass. Write the goals for the task in `request.md` as a goal record (the format is in `FORMAT.md`) into `record.toml`. Each goal states one behaviour the request states, with concrete values; it must fail on the code as it is now (`src/`) and pass on a right solution. Do not write the solution. Read `src/` to get the types and the existing behaviour right. Check the record with the command in `CHECK.md` until it says the record is good, then stop." Capped at 2 dollars and 30 minutes a session.
2. **Adopt.** The orchestrator runs the session's last `record.toml` through the same check. A record that is not good means the item does not count. Here, and only here, each goal is also run on the item's accepted change (green, red, does not compile): recorded, changing nothing.
3. **No separate confirmation.** The writer is the one who delegates; every goal of a good record goes to the run. The sheet of sentences is still written and kept.
4. **Run and after**, exactly as in the entry below (R-890, R-891): a fresh clone at the item's start commit, the record's goals in place of the hand-written file, a fresh store, the item with its original parameters and 20 steps plus two per goal, the copy's config (`wide-32k`), today's loop; after an accepted run the hand-written goals alone, then the whole suite.

**An item counts** when its record is good, its run is accepted on the record's goals, and every hand-written goal of the item passes on the result. **Criterion, FOUNDATION §9 A1's:** at least 4 of 5.

**Recorded beside, no bar.** Per goal, green or not on the accepted change. Per writing session: turns, check calls, tokens, dollars (for FOUNDATION §9 A2; R-863's Sonnet session that did L3 itself took 34,988 tokens and 0.20 dollars, the only such number for these five). Goals per item. The run's attempts, steps and seconds.

**What voids a session.** Its transcript is read: a session that read anything outside its kit folder is void and its item does not count, said as void.

**Reading a loss.** From the session's transcript and its record, and from the run's steps in its store, before a cause is named.

**The card (R-896).** The copy's load, checked by PRE-1 before the first run and after the last; an item's run is cut at 10 minutes, none starts after 15 minutes loaded, 25 minutes at the most. The writing sessions and the adoption use no card.

**Fixed with the harness, before any session (R-897; `spikes/goalq_measure.py kit | check | adopt`, merged as `af4594a`).** The kit's `FORMAT.md` is built from the record's own definitions and holds the rules the local model's prompt held, L7's hand record as the one example, and one paragraph that was not in the plan and is said here: what the check finds and what it cannot (a goal that is red on the start state and also red on a correct change), with "reason about each value from the request alone". The check for a written record adds one test the fill did not need: a subject the project does not have must be a name the request names. In the session's folder the check is one command, `goalcheck record.toml` (a wrapper around `check` that waits for a free sandbox and uses the warm cargo target). The session's tools: read, search and list files, write and edit, and that one command. While a session runs, the kits of the other items are not readable (a later item's start state holds an earlier item's accepted change). Shown offline before any session: the check calls L2's hand record good, and it also calls good the local model's two broken records of the entry below (L2's empty table, L5's missing `mut`): the start-state check cannot tell them from right ones, for any writer.

**Result (2026-11-17; the harness as `a51156f`; the five sessions one after another, the first ending at 20:06 and the last at 20:09, on `claude -p --model sonnet`, Claude Code 2.1.325; the runs 20:13 to 20:18, PRE-1 "the load is the configured one" before and after, 294 seconds loaded; everything in `runs/d217/measure2/`, the kits and transcripts under `~/.cache/locarness/r895/`).**

| | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|
| writing session: seconds · turns · check calls | 38 · 7 · 3 | 33 · 8 · 2 | 73 · 10 · 5 | 34 · 7 · 3 | 58 · 15 · 4 |
| its tokens without cache reads · dollars | 41,589 · 0.23 | 40,415 · 0.21 | 55,510 · 0.33 | 44,561 · 0.23 | 54,814 · 0.33 |
| record good · goals | yes · 3 | yes · 5 | yes · 9 | yes · 4 | yes · 7 |
| goals not green on the accepted change | none | none | none | none | none |
| run on the record's goals | accepted, 4 steps, 22 s | accepted, 3 steps, 25 s | accepted, 6 steps, 53 s | accepted, 8 steps, 39 s | accepted, 7 steps, 47 s |
| hand-written goals on the result · whole suite | 3 of 3 · 116 ran, 0 failed | 3 of 3 · 121 ran, 0 failed | 4 of 4 · 129 ran, 0 failed | 3 of 3 · 127 ran, 0 failed | 3 of 3 · 133 ran, 0 failed |
| counts | yes | yes | yes | yes | yes |

**5 of 5; the criterion is at least 4 of 5: met.** Every run was accepted on its first attempt, far inside its budget (26 to 38 steps), none by the final check at the budget's end; each accepted commit is the workspace's head and changes one or two files under `app/`. The sessions together cost 1.34 dollars.

**The sessions, read from their transcripts.** No session named a path outside its kit folder or its own scratchpad; none is void. **One thing was not as the method fixed it:** the sessions could run more than the tools named. Besides the check they ran read-only shell commands on the kit (`cat`, `grep`, `sed`, `find`, `head`, `ls`), and L3's session generated its record's text with a `python3` script in its scratchpad; the permission mode let these through. Nothing foreign was read, so the result stands, and the tool list of a next such measurement has to be enforced, not named.

**What the records hold that the local model's did not** (read from the five files). Situations built in the steps (L2's tables hold their issues; L3's viewer holds 30 lines, so the jump can be seen); goals of the kind `keeps` for what the request says must stay (`facet_values` unchanged, the status text without a skip, an old JSON still loading); the hidden-issue cases of L3 that the hand-written goals also have; sentences whose expectations carry the values ("the result is Some(12)"). L3's nine goals let its run through in six steps, where October's run on the four hand-written goals needed three attempts.

**What it says.** With the one who delegates writing the records, the path holds end to end on these five: record, render, start-state check, a run on the local model, and the hand-written goals on the result. What it rests on is the writer: the start-state check called all five records good and would have called broken ones good as well (shown offline on the local model's two), so nothing in code stood between a wrong value and the run; the writer's reading of the request did. **And the cost is on the table for A2:** each record cost 40,000 to 55,000 tokens and 0.21 to 0.33 dollars to write, before any review of the result; the one number to hold against it is R-863's Sonnet session that did L3 itself for 34,988 tokens and 0.20 dollars. On L3, handing the item out cost more in the writer's tokens than doing it.

**What it decided (R-898).** FOUNDATION §9's point A1 is shown in the form R-894 ruled. D-217 stays dark: the measurement ran through `spikes/`, and nothing on the product path (`lc`, MCP) takes a goal record yet; that is the next build, and A2's record of the cost comes with it.

**What it will NOT say.** A rate. Anything about a stronger model as the writer. What the owner's confirmation of the sentences would add or catch. And it is not a controlled comparison with the entry below: here the writer also names kind, subject and the number of goals and can read the whole start state, where the local model was given kind and subject and the definitions of the types.

## The model's goals in place of the hand-written ones, on L1 to L5: the method, fixed before its harness is built and before any call (FOUNDATION §9 A1, D-217, R-881, R-890) — 2026-11-17 · **1 of 5 items counts; the criterion of 4 of 5 is not met. Four of five fills ended good and all 13 of their sentences were confirmed, yet 9 of those 13 goals are not green on the accepted change: three build no situation at all (L2), three assume a behaviour the request does not state (L3), three hold a slip that only compiles once the change exists (L5). No check of the fill and no sentence showed any of it. On such goals the loop handed two items back naming the defect exactly (L2, L5) and accepted one with code written to fit the wrong goal (L3). L1 counts; L4's fill did not end good**

**The question.** FOUNDATION §9's point A1, second half: when the model fills the goals' values and the one who delegates confirms the sentences, does a run accepted on those goals also pass the goals a person wrote by hand? The feasibility probe (the entry below) met its bar; this is the measurement it stood before. One sample an item, so a count, not a rate.

**Method, four steps per item, L1 to L5.**
1. **Fill.** As in the third probe: the stubs (id, kind, subject, consumer) from the hand-written records, the request from `docs/RUST_PROJECT_ITEMS.md`, thinking off, temperature 0.3, output cap 4,096, up to three repair turns, one fill an item. The hand-written goals' names, sentences and values are not shown to the model.
2. **Confirm.** The orchestrator stands in for the one who delegates and sees, per goal, the rendered sentence and the item's request, and nothing else: not the values, not the test code, not the hand-written goals, not step 3's result. The rule, fixed now: a sentence that states a behaviour the request states is confirmed; one that states what the request does not say, or repeats another goal's, is struck; nothing is edited (a sentence that would need an edit is struck and counted as such). The answers are written to a file before step 3's result is opened. Struck goals leave the goals file.
3. **The reference check, no model.** Each filled goal on the item's accepted change (the copy's history): green or red. It is recorded and changes nothing: a confirmed goal that is red there stays in the goals file, as it would for someone who has no accepted change to look at.
4. **Run.** A fresh clone of the a real Rust project copy at the item's start commit, on disk under `runs/`; the hand-written goals file taken out of `tests/` and kept outside the workspace; the confirmed goals rendered in its place under the same name. The item is added with its original request, primary, acceptance command and hooks (`prove,minimap`, `--goals`), read from the copy's store, approved, and run with `lc run` on the copy's own config (the `wide-32k` load, one restart with thinking, as the items ran in October). After an accepted run the hand-written goals file is put beside the result and run alone, then the whole suite.

**Counted per item.** The fill: good or not, its turns. Goals filled, confirmed, struck (and struck as "would need an edit"). Per confirmed goal, green or red on the accepted change. The run: accepted or not, attempts, steps, model seconds. On the run's final state: hand-written goals passing of how many; the whole suite.

**An item counts** when its run is accepted on the confirmed goals and every hand-written goal of the item passes on the result. An item whose fill does not end good, whose goals are all struck, or whose run is not accepted does not count.

**Criterion, as FOUNDATION §9 fixes it:** at least 4 of the 5 items count. Beside it, with no bar: sentences struck; confirmed goals red on the accepted change.

**Reading a loss.** For every item that does not count the cause is read from the raw record before it is named: the fill's replies and prompt, or the run's steps and prompts in its store (never from a step list). A run that is not accepted while one of its confirmed goals is red on the accepted change is reported as lost by the goal, with the goal quoted.

**The card.** One model, loaded `wide-32k` for the fills and again for the runs, unloaded while the sentences are confirmed. Estimated: the fills 3 to 5 minutes, the five runs 1 to 4 minutes each and up to twice that with a restart, together 15 to 30 minutes loaded; stopped at 45 minutes loaded whatever is done by then (R-881). The cargo target is built on CPU before the model is loaded. One sandbox container at a time.

**Fixed with the harness, before any call (R-891; `spikes/goalq_measure.py`, merged as `60a75ab`).** What building it showed, each said here so the run has nothing left to decide. **The budget** is today's product path: the base of 20 the items had in October plus two steps per confirmed goal (D-124, D-125); October's runs had a flat 20. **The store** of each clone is fresh (no decisions, no vocabulary; the copy's came after October), with the copy's `config.toml` and `SPEC.md`; every item is `P-001` in its own store. **The loop** is today's: one restart with thinking (D-117), and a run that uses its last step is checked by code (D-218, on since 2026-11-16); an acceptance that came that way is said as such. **The whole suite** after an accepted run is recorded and does not decide. **After a run that is not accepted** nothing is run on what it left; its loss is read from its store. **The load** is the copy's: `qwen3.8-27b@q2_k_xl` under that identifier, `wide-32k`; the fills are sent to it with thinking off and plan within 16,384 tokens. **The card's limit in practice:** an item's `lc run` is cut off at 10 minutes and no item is started after 35 minutes loaded; an item cut off does not count and is reported as cut off, not as lost. **For comparison, October on the hand-written goals (the copy's store):** L1, L2, L4 and L5 accepted on their first run (7, 5, 9 and 9 steps), L3 on its third (blocked after 5, out of its 20 steps, then accepted in 12).

**A first fill phase that is void, said before the second (2026-11-17, 19:09 to 19:11; R-892).** `lc model up wide-32k` refused to load: the copy's config still named the model key `qwen3.8-27b`, which five installed models match (D-213 refuses such a key; the config is from October). The orchestrator's command chain did not stop on that. The first fill request then made LM Studio load the model by itself (it loads an installed model a request names), with the app's own settings: the engine's load log says the official `Qwen3.8-27B-UD-Q2_K_XL.gguf`, **4 slots of 8,192 tokens** and a multi-token-prediction draft context, where the method fixes one slot of 32,768 without it. The five fills ran on that load for 137 seconds (all five ended good by the script's line; thinking off was sent). They are not the method's fills and count for nothing: kept as `runs/d217/measure-void-jit/`, their reference result never opened, nothing confirmed from them (the orchestrator had read their sentences). Changed before the second fill phase: the copy's config names `qwen3.8-27b@q2_k_xl` as its key (the old file kept beside it), and the chain stops unless the load succeeds and PRE-1 says "the load is the configured one"; after the fills the engine's load log is read again. The fill script itself does not check the load before it calls; that is recorded as a gap, not fixed here.

**Result (2026-11-17; the code as `4163a4e`; the load checked by PRE-1 before and after each phase: `qwen3.8-27b@q2_k_xl`, one slot of 32,768, LM Studio's llama.cpp runtime 2.67.0; the fills 19:13 to 19:17, 254 seconds loaded; the runs 19:20 to 19:33, 767 seconds loaded; with the void phase 19 minutes of the card; everything in `runs/d217/measure/`, the table from `spikes.goalq_measure report`).**

| | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|
| fill: good, turns | yes, 4 | yes, 1 | yes, 2 | **no**, 4 | yes, 2 |
| goals filled · confirmed · struck | 3 · 3 · 0 | 3 · 3 · 0 | 4 · 4 · 0 | | 3 · 3 · 0 |
| confirmed goals not green on the accepted change | none | **3 of 3** | **3 of 4** | | **3 of 3** (do not compile) |
| run on the confirmed goals | accepted, 3 steps, 28 s | **handed back** on the second attempt (21 steps blocked, then 6), 390 s | **accepted**, 15 steps, 102 s | not run | **handed back**, 16 steps, 88 s |
| hand-written goals on the result · whole suite | 3 of 3 · 116 ran, 0 failed | | **3 of 4** · 124 ran, 1 failed | | |
| counts | **yes** | no | no | no | no |

**1 of 5; the criterion is at least 4 of 5: not met.** No reply at the output cap in the fourteen fill calls. The confirmation (all 13 sentences confirmed, none struck) was written before the reference was opened (`confirm-notes.md`); one thing was seen before it and not used: the fill's printed line said the goals of L5 do not compile on the accepted change.

**Why, read from every fill's raw replies and each run's steps (notes, calls, results) in its store.**
- **L2, lost by the goals.** Each of the three goals has one step, `IssueTable::new(Vec::new())`, and then expects entries: `result[0].1 == 35`, `result.len() == 2`. The situation is in the words only ("a table with issues that carry the same facet value …"); no step builds it. The fill ended good at its first reply, because `facet_counts` does not exist on the start state and a file that is red by a name the change adds is not looked at further. In the third probe the same prompt gave three goals that build their tables; this is one sample each. The run did what it should: its first step's note says "the tests create an empty table and expect non-empty results", it wrote `facet_counts` as the request states (113 of 116 tests pass), ran the tests in circles until a guard ended the attempt, and on the second attempt handed back in six steps: "g1/g2/g3 construct an empty IssueTable (no issues ever added) but expect … their doc comments describe tables that contain issues, so the setup lines are missing from the test bodies".
- **L5, lost by the goals.** `let tmp = NamedTempFile::new()…; tmp.write_all(…)` in all three: `tmp` is not `mut`. The compiler reports the missing field `skipped_bytes` first and the borrow only once the field exists, so the fill's check saw a name the change adds and nothing else. The run made the change in eleven steps, met "cannot borrow `tmp` as mutable" in a file it may not edit, and handed back naming line and cause.
- **L3, accepted and wrong.** Three goals expect `state.current_line == 10` after the jump, on a viewer with no text loaded, where `jump_to_line` does not move; the request says only that `jump_to_line(n)` is called. The run's code calls `jump_to_line(n)` and then sets `state.current_line = n` itself, which makes the goals pass. And it takes the first seen line greater than the current one in the order the lines come, not the smallest: the model's goals give one issue with sorted lines, so nothing of theirs notices. The hand-written goal with two issues does (`Some(9)` where `Some(6)` is right). All four sentences read as the request's own points.
- **L4, the fill.** `result.unwrap().style.click_action.as_deref()` is compared with `"copy"` where the type is `Option<&str>`. The repair message named the goal, the field, its text and the compiler's own hint ("try wrapping the expression in `Some`") three times; each time the model corrected the other errors listed beside it (an import, an argument) and left this one, and the fourth reply was unchanged. Why this one hint was passed over is open: there is no reply in the record where the same error was repaired to compare with.
- **L1, counts.** Four fill turns (the same layers as in the third probe), then a run of three steps; the hand-written goals 3 of 3. Its goal 2 is right this time.

**What it says.** The format is no longer what stops a fill: four of five ended good, none at the cap. What the measurement shows is behind it. "Red on the start state" does not tell a goal that states the request from one that no right solution can pass; where the subject does not exist yet every goal is red by the missing name and nothing more of it is ever compiled or run. The sentence does not tell them apart either: it is rendered from the words the model writes beside the code (`given`, `say`), and the words were right in all nine cases where the code was not. So the two guards the design has, the start-state check and the confirmation, let 9 of 13 broken goals through. What the loop then did is the other finding: with goals that cannot pass it did not invent code in two cases and said exactly what was wrong, and in the third it bent the code to the goal and was accepted.

**What it decided (R-893).** FOUNDATION §9's point A1 is not met in its second half, and this is recorded as such; nothing is fixed after the fact and no item is run again. What comes next for A1 is the owner's (a line of work): asked as R-894. Beside it, observed and not measured: the same model wrote about 1,050 tokens in 16 to 17 seconds under this load (`wide-32k`, loaded without the multi-token-prediction draft) and about 1,140 in 10.5 seconds in the third probe (`fast-16k`, the app's default for it), which is what R-882's check is to look at.

**What it will NOT say.** A rate. Whether a person new to the items would confirm as the orchestrator does, who has read L1's and L2's replies in the probe and knows what the hand-written goals are about. Anything about items the model has not already solved once on hand-written goals (all five were accepted in October, on an older build of the harness and of the engine). Whether code can name kind and subject. Anything about a goal whose subject mostly stays as it is (L8's case; none of the five is like it by its record, which the fills will show or not).

## The model fills a goal's values: a feasibility probe on three a real Rust project items, its method fixed before any call (D-217, R-873, `spikes/goalq_fill.py`) — 2026-11-16, 2026-11-17 · **three probes, each read from every raw reply; the third, after the class fix and with three repair turns, meets the bar: 2 of 3 fills good (L1 after two repair turns, L2 after one), no turn at the cap; L8 ends with two goals that hold on the start state, and one of L1's three goals is red on the accepted change (a value the request does not back), which no check of the fill can see. The first two were under the bar (0 of 3 each). First: the reply's shape (an either-or as three required text fields), a repair message that named no field, a prompt without the types. Second, after six fixes: every fill got past the record's check to the compiler and stopped on a new layer of the same class: `msg` is written as prose and rendered as code, shared values are rendered as constants that cannot hold a `String`, a reply came back with one goal of five, and one misplaced parenthesis of the model's own came back unchanged after a repair message that points at lines of a file the model never saw. With those traps patched by hand (no model call), L2's three goals are red on the start state and green on the accepted change. No reply at the cap in twelve calls of 6 to 14 seconds. After the second the work stopped per N7 before a third attempt and the class was fixed first. The measurement on L1 to L5 is not run yet**

**The question.** D-217's first form holds the hand-written goals of the a real Rust project items when a person writes the records (the entry below). Can the 27B model write them: given a goal's kind and subject and the item's request, does it return records that pass the record's check, render, compile, and are red on the start state? This is feasibility (R-236: a few calls must show usable output inside the limits before anything is measured), not a rate.

**Method.** The model as configured (`qwen3.8-27b@q2_k_xl`, profile `fast-16k`, thinking off, loaded with `lc model up fast-16k` and checked by PRE-1), temperature 0.3, output cap 4,096, the constrained JSON reply. Three items: L1 (an existing function, red by assertion, the longest values of the nine), L2 (a function the change adds, red by a compile error), L8 (five goals over two extraction paths, needing the methods of the types it is shown). Per item one fill and at most its one repair turn, one sample (`uv run python -m spikes.goalq_fill L1 L2 L8 --model … --out runs/d217/probe`). The stubs (id, kind, subject, consumer) come from the hand-written records, standing in for whoever names them later; the hand-written goals' names, sentences and values are not shown to the model. The request is the item's text in `docs/RUST_PROJECT_ITEMS.md`. The prompt is the one the merged code builds at the commit the result names. The shared cargo target is built once before the model is loaded (the hand-written records on the same commits, CPU only), so that the card is held for the calls and short incremental builds: expected three to six calls of about a minute; the probe stops at 15 minutes with the model loaded, whatever is done by then.

**Counted, per item and per turn.** Whether the reply is read (JSON, its shape); the record's check; the render; on the start state whether the file compiles or is red only by names the request states, and which goals are red; whether a turn ended at the output cap; tokens in and out and seconds per call; values per goal and the longest; names the model invented. Then, with no bar: per goal whether it is green on the item's accepted change (the model's goal agrees with a right solution), and, read by the orchestrator from every raw reply, whether each goal states only what the request states and which hand-written goal's behaviour it is, if any. The rendered sentences are listed as they come.

**Bar for going on to the measurement on L1 to L5.** In at least 2 of the 3 items the fill ends good within its repair turn (read, checked, rendered, every goal that must be red is red on the start state, no invented name left), and no turn ends at the output cap. Under the bar the cause is read from the raw replies and the prompt before anything is said about the model, and reported as open where that does not settle it.

**Result (2026-11-16, 21:46 to 21:47; the code as `fa75c76`; model loaded with `lc model up fast-16k`, PRE-1 "the load is the configured one", unloaded after 94 seconds; six calls, 67 seconds of generation; outputs in `runs/d217/probe/`).**

| | L1 | L2 | L8 |
|---|---|---|---|
| fill: tokens in · out · seconds · ended at the cap | 1,258 · 1,369 · 12.4 · no | 1,004 · 1,434 · 12.9 · no | 2,258 · 980 · 10.6 · no |
| fill: where it stopped | the record's check, goal 3 | the start state: compile errors | the record's check, all 9 expectations |
| repair: tokens in · out · seconds | 2,676 · 1,364 · 11.1 | 2,930 · 1,364 · 11.4 | 3,457 · 964 · 8.2 |
| repair: where it stopped | the same, the reply unchanged | compile errors again | the same |
| good within the repair turn | no | no | no |

**Bar: not met, 0 of 3.** No turn ended at the output cap.

**Why, read from every raw reply and each prompt (not from the table).**
- **L1.** Goals 1 and 2 are whole, well-formed records: two eleven-field `Issue` literals each, the call, concrete expected values (`8usize` for counts 3 and 5; seen lines `[5, 7, 9, 12]` with first 5 and last 12). Goal 3 states the request's idempotence (`group(once)` equals `once`) and wrote it as `actual: "result == once"`, `equals: ""`, `holds: "true"`: the two forms of an expectation mixed. The reply's schema lists `actual`, `equals` and `holds` as three required text fields and leaves it to the prose which go together. The check then said "expectation 1 has no value (`actual` with `equals`, or `holds`)", which does not say what it found, and the repair turn carried only that; the second reply is the first one again, token for token but five.
- **L8.** In all nine expectations `holds` is `">= 0"` (and in two `equals` too): a field the schema requires and the model had no use for, filled with something. Same class as L1. Had the record passed, three more things would have stopped it, visible in the reply: the types' paths are invented (`a real Rust project::domain::parser::ParserKind`, `a real Rust project::domain::severity::Severity`), because the prompt shows each type's definition without the module it lives in; goal 2 reads a variable `job` that is never bound; and goals 1, 3 and 5, which share the subject `extract`, are the same test of one plain error line, twice word for word, none about a stack frame. The stubs give three goals the same kind and subject and nothing that tells them apart.
- **L2.** The subject is a method the change adds to the existing `IssueTable`. The prompt says "it does not exist yet" and shows no definition at all, neither of `IssueTable` nor of `Issue`. The model invented a plausible API (`IssueTable::new()`, `table.add(IssueRow { … status, facet … })`, `Severity::High`), which cannot compile; the repair turn's compiler errors made it rename `IssueRow` to `Issue` and keep the invented fields. Its three goals are otherwise the request's: sums ordered by count descending (`db` 9, `env` 8, `net` 1), ties by value ascending (`alpha`, `beta`, `zeta` at 4), which are the hand-written goals 1 and 2 in other values.

**What it says.** Nothing here shows that the model cannot fill a goal's values: where it was shown what it needed (L1) it wrote two of three records right at the first attempt, in 12 seconds, long literals included, and on L2 it read the request's two rules into two goals without seeing a single type. What stopped all three fills is what the harness gave it: a reply shape with an either-or the schema does not carry, a repair message that names no field, and a prompt without the types a test has to build. One finding is about the design and not the harness: kind and subject do not identify a goal when several goals share a subject (in seven of the nine items they do).

**What it decided (R-876).** The measurement on L1 to L5 is not run. Fixed first, as classes: an expectation has one form (`actual` and `equals`; a condition is `actual` with `equals` `true`), so the schema has no either-or left; a check's message names the goal, the field and what it found; every type is shown with its full path, and for a subject that does not exist yet the types its path and the request name are shown; a missing name that exists in the project under another path goes back with that path; red on the start state is established per goal (each goal alone when the file is red only by a compile error), so a goal that would pass there is not hidden behind another goal's missing symbol; two goals with the same content go back as a repeat, and the prompt says which goals share a subject. Then the probe again, same items, same bar.

**The second probe, fixed before its calls (R-876, R-878, R-879; 2026-11-17).** The same three items, the same model and settings, the same bar (at least 2 of 3 fills good within the repair turn, no turn at the output cap), one sample each, into `runs/d217/probe2/`. What differs from the first: the six fixes of R-876 as merged, and the hand-written record L8 g5 corrected from `answer` to `keeps` (the per-goal check found that it passes alone on the start state: it states that the other parsers are unchanged, R-529's keeps), so its stub no longer asks for a red test that cannot exist. A second probe after fixing what the first one showed is not a second sample of one experiment: both results stand in this entry, and neither is a rate.

**Result of the second probe (2026-11-17, 16:40 to 16:41; the code as `1241167`; PRE-1 "the load is the configured one"; the model loaded for 88 seconds; six calls, 59 seconds of generation; outputs in `runs/d217/probe2/`).**

| | L1 | L2 | L8 |
|---|---|---|---|
| fill: tokens in · out · seconds · at the cap | 1,302 · 871 · 8.8 · no | 1,643 · 1,495 · 14.0 · no | 2,367 · 329 · 5.6 · no |
| fill: where it stopped | the compiler: syntax, every `msg` | the compiler: one unbalanced `)` | the reply: one goal of five |
| repair: tokens in · out · seconds | 2,638 · 873 · 7.6 | 3,260 · 1,493 · 12.6 | 2,792 · 1,247 · 10.6 |
| repair: where it stopped | the compiler: constants (E0015) | the same error, the reply unchanged | the compiler: syntax, every `msg` |
| good within the repair turn | no | no | no |

**Bar: not met, 0 of 3.** What the first probe stopped on is gone: no expectation is mixed or padded, no path is invented (L8's `uses` are the four real paths), L2 builds its table with the real `IssueTable::new(vec![])` and `Issue` fields.

**Why, read from every raw reply.**
- **`msg` (L1 fill, L8 repair, and waiting in L2).** The prompt calls it "an optional format string literal"; the model writes what a person would read (`expected occurrence_count to be 5 (2 + 3)`), and the renderer puts that into `assert_eq!(a, b, …)` as code. In L1 the model repaired it from the compiler's message.
- **Shared values (L1 repair).** The model moved its two `Issue`s and the list into `values`, which the prompt calls "shared constants" and the renderer writes as `const`. A `const` cannot call `String::from` or `vec![]`. Nothing the model was shown says so.
- **One goal of five (L8 fill).** The schema asks for a list of goals and carries no length; the reply held g1 only (329 tokens) and the one repair turn went on that. The second reply is the best of the twelve: real paths, the real `ViewerState::new` and `open_text`, goals on the request's own points (a frame line under `JavaStack` gives no issue, an empty line gives `None`, a `Caused by:` line stays an issue).
- **L2's parenthesis.** `source: Some("").into()),` in goal 3's second issue, a slip of the model's own. The repair turn carried rustc's text, which points at lines 98, 102 and 109 of `tests/goals_L2.rs`, a file the model has never seen (it wrote JSON); the reply came back the same but two tokens.

**Looking one layer ahead without the model (hand-patched replies, `runs/d217/probe2/lookahead-replies.json`, run through the real checks in the sandbox; not a result of the model).** Each fill reply with only this changed: every `msg` quoted; L1's shared values written as each goal's first steps; L2's one parenthesis moved.
- **L2: good.** Three goals, each red on the start state and green on the accepted change: counts summed and ordered (`src-a` 8 before `src-b` 2), ties by value (`alpha` before `zeta`), the empty and the missing value skipped. These are the hand-written goals in other values.
- **L8: goes back, rightly.** Goal 1 (two plain lines give two issues) passes alone on the start state; the per-goal check finds it. The stubs cannot say which of three goals on `extract` is to carry which behaviour.
- **L1: called good, wrongly.** The reply never imports `group`; the file compiles on neither state. The check takes "cannot find `group`" for a name the change adds, because `group` is the stub's subject, although the project has it. And its goal 3 is `group(group(x)) == group(x)`, which this item's own history already found to hold on the start state (RUST_PROJECT_ITEMS, L1).

**What it says.** The class is one: the record is the format the model writes in, and its slots have rules that live in the prompt's prose or nowhere (which fields are code and which are words, what a constant may hold, how many goals, which line an error belongs to). Each probe removed one layer of them and met the next. Under the traps the content is mostly right: L2's goals are right as written, L8's second reply names the request's points. Two things are the model's own and not a trap: a slip in a long literal that one repair turn did not clear, and a goal that holds on the start state.

**What it decided (R-880, N7).** No third probe as a third attempt: the class is fixed first and every one of the twelve real replies is run through the fixed path offline, so that what remains is known before the model is asked again. The fixes, as one class (a slot's rule is carried by the reply's shape or by the renderer, never by prose): goals keyed by their id, each required; no shared values in the model's reply; `msg` is words and the renderer writes the literal; a compiler error goes back mapped to its goal and field with that field's own text; a missing name counts as "[the owner's words, not published]" only where the project does not have it; up to three repair turns, ending early on an unchanged reply. The third probe's bar is fixed with them: at least 2 of 3 fills good within three repair turns, no turn at the cap.

**The third probe, fixed before its calls (R-880, R-881, R-886; 2026-11-17).** The same three items, the same model and settings (thinking off, temperature 0.3, output cap 4,096, the constrained reply), one sample each, into `runs/d217/probe3/`, the cargo target the warm one of `runs/d217/fix7/` (`--target`), so the card is held for the calls and the incremental builds between them. What differs from the second: the class fix of R-880 as merged (`a8a145e`) and the first-call guard (`260e2e5`), and with it **up to three repair turns where the first two probes had one**: a fill here gets more chances than a fill there, so the three results are not three samples of one experiment and none is a rate. Before any call the fixed path was run offline on what the model had already written (`spikes/goalq_replay.py`, on the merged tree): the twelve real replies each stop with a message that names the goal and the field, the hand-patched L2 reply is good, a scripted fill that needs three repair turns ends good on its fourth reply, and one that repeats itself ends after two. **Bar, as R-880 fixed it:** in at least 2 of the 3 items the fill ends good within its three repair turns (read, checked, rendered, every goal that must be red is red alone on the start state, no invented name left), and no turn ends at the output cap. Recorded beside it, with no bar: per goal whether it is green on the accepted change; which engine binary the server runs (R-882); the seconds the model is loaded. The probe stops at 15 minutes with the model loaded, whatever is done by then. **What follows, fixed now:** at the bar, the measurement on L1 to L5 under R-881, after its harness and method are committed; under it, this is the third failure on one symptom, and the design "the model fills slots" goes back to the owner with what the replies show, no further fix (N7). Every raw reply is read before a cause is named.

**Result of the third probe (2026-11-17, 18:29 to 18:32; the code as `3339fe9`; PRE-1 "the load is the configured one"; the model loaded for 149 seconds; nine calls, 99 seconds of generation; the server process is LM Studio's llama.cpp runtime 2.67.0, `llama.cpp-linux-x86_64-nvidia-cuda12-avx2-2.67.0/llama-server`, read from the running process; outputs in `runs/d217/probe3/`).**

| | L1 | L2 | L8 |
|---|---|---|---|
| fill: tokens in · out · seconds · at the cap | 1,392 · 1,142 · 10.5 · no | 1,733 · 1,270 · 11.9 · no | 2,457 · 1,740 · 16.0 · no |
| fill: where it stopped | the compiler: a moved value, goal 3 `expect[0].actual` | the compiler: one unbalanced `)`, goal 3 `steps[1]` | three names not imported (`Arc`, `spawn`, `ViewerState`) |
| repair 1: in · out · seconds, where it stopped | 2,687 · 1,138 · 9.2, goal 3 passes on the start state | 3,136 · 1,269 · 9.7, **good** | 4,297 · 1,789 · 13.6, goals 1 and 3 pass on the start state |
| repair 2 | 3,884 · 1,172 · 9.1, **good** | | 6,172 · 1,196 · 9.8, the same two goals |
| repair 3 | | | 7,454 · 1,196 · 9.3, the reply unchanged: stopped |
| good within three repair turns | yes | yes | no |
| goals red on the start state · green on the accepted change | 3 of 3 · **2 of 3** | 3 of 3 · 3 of 3 | not run (the fill did not end good) |

**Bar: met, 2 of 3; no turn at the output cap** (the longest reply 1,789 tokens of 4,096). No harness defect was reported in any turn.

**Why, read from every raw reply and each prompt.**
- **L2: good, and the fix is what made it so.** The fill has the same slip as in the second probe, almost to the character (`source: Some("").into()),` in goal 3). There the repair message pointed at lines of a file the model never saw and the reply came back unchanged; here it named goal 3, `steps[1]`, that field's own text and the compiler's message, and the next reply has `Some(String::new())` with nothing else changed. Its three goals are the request's three rules (sums ordered by count, ties by value, empty and missing values skipped), each red on the start state and green on the accepted change.
- **L1: good by the bar, and one goal is wrong.** The compiler's layers came one a turn, as R-880 expected: a moved value (the message named goal 3 and the field, with the compiler's two secondary lines), then goal 3 (`group(group(x)) == group(x)`) passing on the start state, which this item's history already knew. The model then rewrote goal 3 to rest on the merge (after a second grouping the count is still 8 and the lines still `[10, 20, 30, 40]`): red on the start state, green on the accepted change. **Goal 2 is red on the accepted change.** Its two issues carry `seen_lines` `[9, 7]` and `[5, 4]` with first and last lines 5, 9 and 3, 6, and it expects the merged list `[3, 4, 5, 6, 7, 9]`: it folded the first and last lines into the list. The request says the merged `seen_lines` is sorted without duplicates and first and last are its first and last; the accepted change gives `[4, 5, 7, 9]`. That is a value of the model's own, not a trap of the harness: the prompt states the rule, and in the first probe the same model wrote this goal right. Nothing in the fill can see it, since a goal that is wrong against the request is red on the start state like a right one; its sentence ("the merged seen lines are sorted ascending with no duplicates") reads right.
- **L8: not good, on the design's open point.** The first message named three names the reply used and never imported; all three were right in the next reply. Then goals 1 and 3 passed on the start state: "one plain error line gives one issue with these fields" and "an empty first line is skipped", both behaviour the request describes as staying ("the `Issue` the loop builds today"). The message said that such a test proves nothing and that a goal must fail where the change is missing. The model answered by writing the same expectations as one condition, and then the same reply again. The prompt gives goals 1, 3 and 5 the same kind and the same subject `extract` and nothing that tells them apart (the hand-written ones are the Java trace and the .NET trace folding their frames), and the message does not say what the change is at that subject. In L1 the same message led to a changed goal, where the request's one changed behaviour was at hand. Whether a message that names the changed behaviour would have been enough here is not tested. Its goal 4 (a frame line under `JavaStack` gives `None`, on the new function) and goal 5 (`Caused by:` and `---> ` lines stay issues, a keeps) are the request's points; goal 2 polls the background job once right after starting it, which reads like a race and was not run.

**What it says.** With a slot's rules carried by the reply's shape and the renderer, and an error mapped to the field the model wrote, the model fills a goal's values within a few turns where the request's changed behaviour is the subject's whole behaviour (L1, L2). Two things remain, and both are beyond the format. A fill that ends good can hold a goal the request does not back (L1 goal 2): only the confirm step or the accepted change can find it, and its sentence does not show it. And where several goals share a subject that mostly stays as it is (L8), neither the stubs nor the message say which behaviour is the change (both recorded as open in D-217).

**What it decided (R-889).** The bar is met as it was fixed, so the measurement on L1 to L5 follows under R-881, its harness and method committed first. The method has to count what this probe showed: per filled goal whether it is green on the accepted change before any run, and what the one who confirms sees and does with each sentence.

**What it will NOT say.** A rate (one sample an item); whether a person would confirm the sentences, or would notice a phrase that says more than its expression asserts; whether the goals cover the request; whether code can name kind and subject; anything about Python or about a project without stated test conventions.

## A goal as a question, offline on the a real Rust project items: the method, fixed before the first proof run (D-217, R-526 to R-531, `spikes/goalq_rust_project.py`) — 2026-11-16 · **30 of the 31 hand-written goals render from values alone (one needs a loop and a wait), every rendered test is red on the item's start state and green on its accepted change in all nine items; the stricter reading, where a hand-written helper function or loop counts, leaves 8 of 31; twelve goals hold a value over 300 characters (the longest 685); 13 of the 31 sentences read badly in the first-form frames**

**The question (R-530).** When a goal is a record (its kind, its subject, its values) and a template per kind and language renders the test and the sentence, how many of the 31 hand-written goals of the a real Rust project items L1 to L5, L7, L8, L9a and L9b can be written as such records with **values alone** (expressions of the project's language placed in slots), and is every rendered test red on the item's start state and green on its accepted change? The form goes on to the model step (which fills the values) only if at least 24 of 31 (three quarters) render from values alone; below that the finding is which part of a goal the templates cannot hold, and the design comes back before more is built.

**The form as built, before any run (`locarness/goalq/`, tests `tests/test_goalq.py`).** One TOML file per item (the format the benchmark's items and splits already use; the 31 records are `tests/fixtures/goal_questions/rust_project/L*.toml`). A file holds `uses` (the imports the values need), `[[value]]` (a named expression shared by the file's goals: a constant, rendered `const NAME: TYPE = expr;`) and `[[goal]]` records: `id`, `name`, `kind` (answer, does, reach, keeps), `subject` (the function by its path), `consumer` (reach), `given` (a phrase for the sentence), `steps` (statements of the project's language), `call` (an expression bound to `result`) and `[[goal.expect]]` (`actual` with `equals`, or `holds`; `say`, the phrase the sentence uses; `msg`). The check refuses a record without running anything: an unknown kind, no subject, an expectation without a value, a kind's own requirements (answer and reach need a `call`, reach a `consumer`, does `steps`), a repeated id. The test is the same shape for every kind: the `steps`, `let result = call`, one assertion per expectation; the kind owns the sentence and whether a rendered test must be red on the start state (keeps is exempt, R-529). The Rust style writes `/// sentence` above `#[test] fn <id>_<name>`; the rendered file is read back by `proofs.goals_of` as one goal per record with the rendered sentence. **Slots the decision does not name, declared now:** `uses` (imports), `[[value]]` (shared named expressions: D-217's own words allow "a table of named values"), `given` and `say` (the phrases of the sentence; without them the sentence falls back to the expressions' text, which for a struct literal is unreadable). Both sentence forms are kept per goal: with the phrases, and the fallback from the expressions alone.

**The input.** The 31 hand-written goals (L1 3, L2 3, L3 4, L4 3, L5 3, L7 5, L8 5, L9a 4, L9b 1), written again by hand as records from the request and the hand-written test, in `tests/fixtures/goal_questions/rust_project/`. L1 is written and run first as the feasibility check of the form and the harness; a defect of the library found there is fixed and logged below, the counts rule is not touched after it.

**The states, from the copy's history (`git -C runs/rust_project-copy log`, each pair checked: the accepted commit is the one commit after the start state).** L1 66d15ee → b5c98ac; L2 a641364 → 1dd17d4; L3 7a8f614 → 5339607; L4 021d8a0 → cd2aae9; L5 de494a4 → 9aee09b; L7 6a40e4e → 248925c; L8 ac29c74 → c8a603f; L9a 58c1965 → b2647ef; L9b f07753a → fb0dfeb. The start state holds the hand-written goals file of the item; the accepted commit is the item's own run.

**The runs.** A detached worktree of the copy per item, under `runs/d217/`; the item's hand-written goals file replaced by the rendered file `tests/goals_<item>.rs` (so red and green are the rendered tests' own; earlier items' goals files stay, not built, since only `--test goals_<item>` is). `docker run --network none --cpus 6 --memory 8g --entrypoint cargo locarness/sandbox-rust:1 test --offline --test goals_<item> --no-fail-fast`, one container at a time, the vendored crates (git-ignored in the copy) mounted read-only at their own path, one shared `CARGO_TARGET_DIR` on disk seeded from the copy's `target/`. Red is read as a **compile error** (and whether it names only the missing symbols) or an **assertion** failure, as RUST_PROJECT_ITEMS.md did; green is `test result: ok` with every test of the file passed. Every run's full output is kept under `runs/d217/<item>-<state>.txt`.

**The count, per goal, into exactly one class, by this rule fixed now.** (i) **values alone:** every part of the test that is not the template is an expression or a statement placed in a slot of the record (`uses`, `[[value]]`, `steps`, `call`, `expect`); a long expression (a whole struct literal) is still a value; a table of named values shared by a file's goals is still values. (ii) **needs more:** the goal renders only with something a slot cannot hold: a helper function with parameters, a `for`, `while` or `loop` statement, a wait or sleep, or a fixture built by statements outside the kind's steps; named per goal. (iii) **not expressible in the four kinds;** named. **Judgments fixed now so that they cannot move after the count:** an iterator or closure *expression* inside one expression (`.iter().all(..)`, `"x".repeat(10)`) is a value, a loop *statement* is not; a hand-written helper that only builds a value (`issue(..)`) is replaced by that value written out at each use, and the length shows in the second count; a hand-written loop whose only effect is the same assertion over a list may be written as one expression only where the assertion's facts stay the same. **A goal that fits only by dropping or weakening an assertion of the hand-written test is (ii), never (i).** Every pair where the rendered test asserts less or something else than the hand-written one is listed, a failure message that is dropped included. **Counted beside:** per goal, how many values (statements, the call, the expectations) and the length of the longest one in characters; and, as a stricter reading, how many goals have *no* hand-written helper function or loop statement behind them, so that the reader can see what the lenient rule absorbed.

**The sentences.** Every rendered sentence, with and without the phrases, beside the hand-written doc comment, all 31, in `runs/d217/sentences.md`, summarised below.

**The bar (D-217).** Every rendered test red on the start state and green on the accepted change, or listed as failing with its output; and at least 24 of the 31 in class (i). Under 24: stop, report which part of a goal the templates cannot hold; the templates are not widened after the count to get over the bar. **Python:** the templates have tests in the suite (a rendered test run for real with unittest, red on a start state, green on a change); no bench item is replayed for Python in this piece.

**No GPU, no model call, no LM Studio.** Nothing is written in the owner's a real Rust project, a large game codebase or recomp.

**Result (`uv run python spikes/goalq_rust_project.py L1 L2 L3 L4 L5 L7 L8 L9a L9b`, then `uv run python spikes/goalq_count.py`; the outputs in `runs/d217/`: `<item>-<state>.txt`, `results.json`, `counts.json`, `sentences.md`; no GPU, no model call; the build of the first run took 15 s on the copy's seeded `target/`, the nine items 1 minute 15 seconds in all).**

| item | goals | class (i) | (ii) | (iii) | start state | red | accepted change |
|---|---|---|---|---|---|---|---|
| L1 | 3 | 3 | 0 | 0 | `66d15ee` | assertion: `test result: FAILED. 0 passed; 3 failed` (counts 4 for 5, `[7, 3, 3, 9]`, 3) | `b5c98ac` `test result: ok. 3 passed` |
| L2 | 3 | 3 | 0 | 0 | `a641364` | compile: `error[E0599]: no method named facet_counts found for struct IssueTable` (only that) | `1dd17d4` ok, 3 passed |
| L3 | 4 | 4 | 0 | 0 | `7a8f614` | compile: `error[E0432]: unresolved imports ...navigation::next_issue_line, ...prev_issue_line` (only those) | `5339607` ok, 4 passed |
| L4 | 3 | 3 | 0 | 0 | `021d8a0` | assertion: `FAILED. 0 passed; 3 failed` | `cd2aae9` ok, 3 passed |
| L5 | 3 | 3 | 0 | 0 | `de494a4` | compile: `error[E0609]: no field skipped_bytes on type LogFileMeta` (only that) | `9aee09b` ok, 3 passed |
| L7 | 5 | 5 | 0 | 0 | `6a40e4e` | compile: `error[E0432]: unresolved import render_columns` and `cell_text` (only those) | `248925c` ok, 5 passed |
| L8 | 5 | 4 | 1 | 0 | `ac29c74` | compile: `error[E0432]: unresolved import issue_from_line` (only that) | `c8a603f` ok, 5 passed |
| L9a | 4 | 4 | 0 | 0 | `58c1965` | compile: `error[E0599]: no variant ... named Notice found for enum Severity` (only that) | `b2647ef` ok, 4 passed |
| L9b | 1 | 1 | 0 | 0 | `f07753a` | assertion: `FAILED. 0 passed; 1 failed` (the six-entry list no longer loads) | `fb0dfeb` ok, 1 passed |
| **31** | | **30** | **1** | **0** | | 3 items red by assertion, 6 by a compile error naming only the missing symbols | 31 of 31 green |

The command of each run: `docker run --rm --network none --cpus 6 --memory 8g --entrypoint cargo locarness/sandbox-rust:1 test --offline --test goals_<item> --no-fail-fast` (the harness adds the mounts and `CARGO_TARGET_DIR=/target`); the lines quoted are the output's own. **The bar is met: every rendered test red on the start state and green on the accepted change, and 30 of 31 (at least 24) from values alone.**

**The one goal in (ii): L8 g2** (`async_extract::spawn` returns what `extract` returns): the hand-written test waits for a background job, `for _ in 0..500 { if let Some(v) = job.poll() { … } std::thread::sleep(10 ms) }`. The record holds the loop as a statement of its `steps` and the rendered test is red and green as the others, but a loop and a wait are not values, and by the rule fixed above it is (ii). A template for "wait for a result" (a `poll until` step with its limit) would hold it; none was added. **(iii): none.** The four kinds held every goal's question: L1 and L5 as answer or does, L2 and L3 answer, L4 answer, L7 reach and keeps, L8 and L9 answer, L9b does.

**What the rule absorbed, and the stricter reading.** The 30 count writes each hand-written helper (`issue(..)`, `table(..)`, `state()`, `sync_issues(..)`, `cols(..)`) out at every use, as the rule fixed: the cost is in the length. Per goal: a median of 6 values (statements, the call, the expectations; the most, L7 g1, 24), and **12 goals hold a value over 300 characters, the longest 685** (L1 g3, L2 g1, L2 g3: a whole list of `Issue` struct literals of eleven fields each, written out). In the stricter reading, where a goal counts only if its hand-written test used no helper function and no loop statement, **8 of 31** (L4 3, L8 g4, L9a 3, L9b 1) stand alone. That is the finding on the question the cost section of D-217 asked: the form does not need a fixture a value cannot hold, but a model filling these slots would write struct literals of about 230 characters, eleven fields each, up to four times in a goal (L1, L2, L3 and L7 are the items that build issues), where the hand-written files call a four-argument constructor: the shared constructor the hand-written files have is the thing the templates do not carry. A table of named values (`[[value]]`) is built and was used for L8's two trace strings, but a constant cannot be an `Issue` (it holds `String`s), so it does not replace a constructor.

**Pairs where the rendered test asserts less or something else: none by assertion.** Every assertion of the 31 hand-written tests is in its record, in order. **Where the rendered test is built differently with the same assertions:** L5's helper `log_file` (a `while` loop writing 11-byte lines up to 110 bytes) is `"0123456789\n".repeat(10)` (the same 110 bytes; a judgment the rule named: an iterator or `repeat` expression is a value); L7 g1's loop over eleven column ids is eleven assertions (each with its `column <id>` message); L9a g4's loop over `ALL` is seven `let _ = severity_color(..)` statements; every helper written out at its uses; L8 g2's `async_issues` helper is the loop in the steps with the same `expect` text. The order of the assertions inside each test is the hand-written one, and a failure message is dropped nowhere (the `msg` slot holds them).

**The sentences (`runs/d217/sentences.md`, all 31 beside the hand-written doc comments).** With the phrases (`given` and `say`) the rendered sentence is close to the hand-written one in 18 of 31 (e.g. L2 g1 "Three issues with sources a (count 2), b (count 5), a (count 1): `facet_counts` returns [("b", 5), ("a", 3)]."); **13 read badly**: the kind's frame ("`f` returns <say>") assumes each `say` is a noun phrase, and where it is a clause the sentence breaks ("`parse_word` returns "notice" is Notice", "which the CSV is exactly …", "still still", L7 g1's eleven repeated clauses, L9a g1 to g4). Without the phrases the sentence is the expressions' text and starts with a struct literal: unreadable in every goal that has one. So the sentence is only as good as the phrases, and what a `say` must be, by kind, is not yet specified: that is a contract for the next step, not fixed here, and the sentence frames were not changed after seeing this. **The frames were changed afterwards, by the next piece (D-217's second step, R-873), so that none depends on a phrase's grammar:** a lead naming the subject and the kind, then `situation: <given>`, then `expected:` with each expectation its own numbered part, whole and never cut (`` `group` (answer) — situation: Merging seen_lines [7, 3] and [3, 9] — expected: (1) seen_lines [3, 7, 9] (2) first_seen_line 3 and last_seen_line 9 ``). Read again on the same 31 phrases (`runs/d217/sentences.md`: the hand-written sentence, the first frame, the new frame, the new frame from the expressions alone), **9 of the 13 that read badly now read as sentences**; **4 do not**, and the frame is not the cause in any of them: L5 g3, L8 g4 and L9a g1 carry phrases that are fragments, and L7 g1 lists eleven repeated clauses. The frame change leaves the test text of all 31 records byte-identical (a test holds their hashes); the rendered files are still read back by `proofs.goals_of`. The count is one reader's reading of sentences and states no more than that.

**Slots the decision does not name, and what they do to the count.** `uses` (imports), `[[value]]` (shared named expressions), `given` and `say` (the sentence's phrases) and `msg` (a failure message). Counted both ways: without `uses` every expression would write its paths out in full (`a real Rust project::domain::issue::Issue { .. }`), without `[[value]]` L8's two trace strings would sit in each goal that uses them, without `given`/`say` the sentence falls back to the expressions as above; none of the three changes which goals render from values alone (30 of 31 either way; the first two make values longer, the third makes sentences unreadable). Code could derive the imports from a vocabulary later (`.locarness/vocabulary.json` names every symbol's module); not done.

**Defects found and fixed while running, none changing a goal's class.** (1) The harness read `error: test failed` as a compile error (a test failure prints it too): fixed to a compile error only when `could not compile` or an `error[E…]` line is there. (2) Rootless docker: `--user` maps to a subordinate uid that cannot write the target folder; the sandbox's own `user_args()` is used. (3) **A template defect, found by L7's first accepted run (red by a syntax error: `expected ;`):** a statement that ends in `}` got no `;`, and `let i = Issue { .. }` ends in `}`; fixed in `styles.statement` (a `let` always ends in `;`, a block statement takes none) with a test; L1 to L5 and L8 to L9b ran on the earlier template without the defect showing and were run again on the fixed one with the same results (all nine items, the table above).

**Python.** The Python templates are tested in the suite (a record rendered, run with unittest in a temporary folder: red on a start state, green on a change, a changed value changes the test); no bench item was replayed for Python: that is a gap of this piece.

**The orchestrator's check (R-873, 2026-11-16, on the merged code `a374918`).** `uv run python spikes/goalq_rust_project.py L1 L8 --out runs/d217/mine`: L1 red on `66d15ee` by assertion (3 failed), green on `b5c98ac` (3 passed); L8 red on `ac29c74` by a compile error naming only `issue_from_line`, green on `c8a603f` (5 passed). The counter (`spikes/goalq_count.py`) gives the counts above. One defect found and fixed: the harness read a relative `--out` against the copy. **Read beside the counts:** the record's `steps`, `call` and `expect` are statements and expressions of the language, so the record is a test laid out in slots, and "from values alone" means that nothing but those slots is needed; it does not mean the values are small (median 6 a goal, twelve goals with one over 300 characters). And the sentence that reads well comes from the record's `given` and `say` phrases, which are free text beside the expressions and were here copied from the hand-written sentences: rendered from the expressions alone a sentence is a struct literal. So this proof shows that the form can hold the goals of these nine items; it does not show that a sentence follows from its test, and a phrase can say something its expression does not assert. Both are what the step with the model has to show or fail on.

**What it will NOT say.** That a model can fill the values: no model was called, and the length of the values is the first thing against it; that the sentences are good enough for a person to confirm (13 of 31 are not, in this first form); that the form holds on code that needs a fixture, a helper or a wait (L8 g2 is the one such goal here); that three quarters of goals in other projects render from values alone (nine items of one Rust project, written again from the hand-written tests that were already known to be red and green: the questions were not written from the request alone); anything about Python on a real project. The next step, the model filling the values, needs the GPU and is asked with an estimate.

## Would code have accepted the runs that ran out of steps? The offline count, its method fixed first (R-869, `runs/r869`) — 2026-11-16 · **of 134 runs that ended by the step budget, 110 final states are still on disk; the loop's own acceptance takes 24 of them, 21 fully right and 3 not; with the proofs on (the adopted arm's hooks) it takes 17 of 86, 16 right and 1 not, and that one is a run of the 9B model; for scale, of 910 runs the model itself ended by `done` with the proofs on, 11 are not fully right (1 %); 11 of the 24 are E15**

**The question (the owner's: "is there something obvious missing in the loop?").** When the step budget ends, the loop stops with `budget` and nobody runs the acceptance on what is there; a run is accepted only if the model had a step left to say `done`. Of the 1,489 recorded benchmark runs with a summary, 134 ended by the budget, and in 27 of them the hidden tests were all green with nothing earlier broken (counted from the summaries). The hidden tests are not what the loop sees. What would the loop's own acceptance have said on each of the 134 final states?

**Method.** Every run under `runs/p0/pl-*` whose summary says `end_reason: budget`. For each, a copy of its final workspace (`<item>-work/ws`) on disk under `runs/r869/work`, and on that copy, in the sandbox image, what a `done` runs: the item's acceptance command (from the run's own store), and, where the run had the `prove` hook, its proofs and its regression proofs, read by the run's language object (`lang.proof_cmd`, `regress_cmd`, `parse_statuses`), as `Prove.after_accept` does. *Would accept* = the acceptance exits 0 and no goal is unproven and no earlier rule is red. No model call, no GPU; `uv run python runs/r869/final_check.py`.

**Counted.** Of the 134: would accept; of those, fully right by the summary (hidden tests all green, no regression) and not; of the 27 fully right ones, how many the acceptance would have taken. **What decides.** The second count: a final check that accepts a state the hidden tests call wrong would trade a lost right run for an accepted wrong one. Every such case is read (which test, which arm, whether the run's hooks included the proofs). For scale, the same split for the runs the model ended by `done` is taken from the summaries: accepted and not fully right.

**Result (2026-11-16; `uv run python runs/r869/final_check.py`, `runs/r869/result.json`; no model call).**

| | all budget endings | with the `prove` hook | without it |
|---|---|---|---|
| runs | 134 | | |
| final state still on disk | 110 | 86 | 24 |
| the acceptance takes it | 24 | 17 | 7 |
| … and it is fully right | 21 | 16 | 5 |
| … and it is not | 3 | 1 | 2 |
| fully right by the hidden tests | 24 | | |
| … of those the acceptance takes | 21 | | |

By item, the 24 it takes: E15 11, E13 4, E08 3, E09 2, E06, E10, E11 and E18 one each. Of the 24 final states no longer on disk, 3 were fully right by their summary.

**The three it would accept wrongly, read.** `pl-9b-r2` E06 (the 9B model's set, proofs on: 7 goals proven, 25 earlier rules green, hidden 8 of 9); `pl-read2b-r1` E09 and `pl-read3-r1` E13 (two early arms without the proofs: the acceptance was the visible tests alone, hidden 10 of 11 and 9 of 10). So with the proofs on and the 27B, every state the acceptance takes is fully right, 16 of 16. **The three right ones it would not take:** in two a goal's proof is still red although the hidden tests are green (`pl-plain-r3` E16, `pl-prove-reg-r1` E02: the proof asks for something the hidden tests do not), in one an earlier rule is red (`pl-regress-r1` E15).

**For scale, the model's own `done`.** Of 1,056 runs it ended by `done` and that were scored, 52 are not fully right (5 %); with the proofs on, 11 of 910 (1 %). A final check by code is wrong in 1 of 17 with the proofs on, a 9B run; nothing in these numbers says it is less safe than the model saying done, and 17 cases cannot say it is as safe.

**What it says.** About one budget ending in five is finished work the loop does not look at (24 of 110), nearly half of it on E15, the item whose runs are the longest. The loop's own acceptance separates these as well as it separates a `done`.

**The built path, replayed on the same states (D-218, R-872, 2026-11-16; `runs/d218/replay.py`, run by the sub-session and again by the orchestrator on the merged code `e5455fc`).** Each of the 110 final states copied on disk, its run reopened and driven through `_drive` with no step left, so the loop goes straight to `budget_end` and `Run.check_done`, the function a `done` calls; no model call, one container at a time, 163 seconds for all. Both runs: 110 rows, 0 errors, 24 accepted, the same 24 by label and item as the count above (11 E15, 4 E13, 3 E08, 2 E09, one each E06, E10, E11, E18), 21 fully right, the same 3 not (`pl-9b-r2` E06, `pl-read2b-r1` E09, `pl-read3-r1` E13), 17 of 86 with the `prove` hook. Every accepted row carries `guards.budget_done = 1` and a `passed` record, every other a `failed` record. What this adds to the count is only that the code now does what was counted; it is the same 110 states, not new evidence about how right the check is.

**What it will NOT say.** What the model would have done with one more step; anything about runs on a real project (these are the benchmark's); that a budget ending is a waste where the restart (D-117) would have run the item again anyway: which of the 134 were followed by a second attempt is counted beside.

## The door on real a real Rust project tasks: the method, fixed before any session (FOUNDATION §8 point 3, R-863, `runs/r863`) — 2026-11-15 · **the three items done and green (each goals file and the whole suite, 114 or 115 tests, 0 failed; each patch applies to the real a real Rust project), in 44, 125 and 119 seconds; the door: bar (c) met (no hook error, the slowest call 463 ms, nothing blocked), bars (a) and (b) not met: of 3 governed files touched it named the decisions first for 2 (the third was read by a `grep` with a file argument), and of 8 `find` answers 5 were right and 3 were one and the same noise (the word `error` in a `grep` that filtered cargo's output); and of the 5 source files the sessions edited, only 2 had a decision to name at all, because a test group's decision attaches to the file the tests sit in**

**The question (the criterion's point 3, in the form R-863 ruled).** Does the door hold up when a session does real work in a project without its own decision records? Three items of `docs/RUST_PROJECT_ITEMS.md` that the real a real Rust project does not have: L3 (jump to the next and previous issue), L7 (export the table as shown), L8 (stack frames fold into their exception). They are started by the orchestrator, not worked by the owner: what they show is the door on real tasks, not the door in his way of working.

**The working copies.** One per item, on disk under `~/.cache/locarness/r863/` (outside this repository, so no `CLAUDE.md` of it above them, R-856; outside `/tmp`, R-861): the real that real Rust project's working tree as it stands, his two uncommitted edits and its line endings included, without `target/`, `dist/` and `.git`; with its `.locarness/` (the store of R-857 and R-858: 29 confirmed test groups, 42 open candidates, the domains unnamed) and its `.claude/settings.json` (the door's hooks); with the vendored crates of `runs/rust_project-copy` (the lock files are equal) for a build without network; and the item's hand-written goals file (`tests/goals_L3.rs`, `goals_L7.rs`, `goals_L8.rs`) as its acceptance. Each copy gets a baseline commit, so the session's change is one diff. `cargo` is a wrapper that runs the sandbox image's cargo on the copy (no Rust toolchain is installed on the machine).

**The sessions.** One fresh headless Claude Code session per item on Sonnet (R-863), started in its copy, allowed to read, edit and run `cargo`, `git diff|status|log`, the reading commands and `lc find`. The prompt is the item's own request text from `docs/RUST_PROJECT_ITEMS.md`, followed by: "Done means `cargo test --test goals_<item>` is green and the rest of `cargo test` stays green. `cargo` runs in a container without network; the first build takes a few minutes." **Feasibility first:** the door's session-start line and one hand-fed read in the copy, before any session.

**Counted, per session, from its transcript (FOUNDATION §8 point 3).** (a) Of the files the session reads or edits that have a confirmed decision in the store, for how many the door's decision line arrived at or before the first touch: the bar is 90 %. (b) Of the door's `find` answers, how many name the definition the session was after (read from what it does next): the bar is 90 %. (c) Hook errors shown, hook calls over half a second, anything blocked: the bar is none. Beside the bars: whether the item's goals file and the rest of the suite are green on the session's change (run by the orchestrator in the same container), and the change itself as a patch for the owner, checked with `git apply --check` against his tree and not applied.

**Result (2026-11-15; three headless sessions on `claude-sonnet-5-5`, the door as merged in `9b1e932`; `python3 runs/r863/count.py`, every transcript read).**

| | L3 | L7 | L8 |
|---|---|---|---|
| seconds, tool calls, tokens without cache reads | 44 · 9 · 34,988 | 125 · 12 · 44,926 | 119 · 18 · 46,604 |
| files edited | `navigation.rs` | `export.rs`, `issue_table.rs` | `extractor.rs`, `async_extract.rs` |
| the item's goals file, run by the orchestrator | 4 passed | 5 passed | 5 passed |
| the whole suite on the change | 114 passed, 0 failed | 115 passed, 0 failed | 115 passed, 0 failed |
| the patch against the real a real Rust project (`git apply --check`) | applies | applies | applies |
| (a) governed files touched · named first | 0 · 0 | 1 · 1 | 2 · 1 |
| (b) `find` answers · right | 4 · 3 | 3 · 2 | 1 · 0 |
| (c) hook calls · slowest · errors | 4 · 283 ms · 0 | 5 · 463 ms · 0 | 3 · 258 ms · 0 |
| calls the allow-list refused | 2 | 2 | 1 |

**Bar (c): met.** No hook error, no call over half a second (the slowest 463 ms, with three sessions and three builds running at once), nothing blocked. **Bar (a): not met, 2 of 3** (the bar is 90 %; three files cannot show a rate). The miss, read: L8 ran `grep -n "stack\|Stack" tests/issues.rs`; the door treats a `grep` as a search for a name and answers the name, it does not treat the file given to `grep` as a file being read, so `tests/issues.rs`'s decision did not arrive. **Bar (b): not met, 5 of 8.** The five right ones named the definition the session then opened (`visible_issues`, `jump_to_line`, `IssueTable`, `cell_value`, `TableColumn`). All three wrong ones are the same: each session ran `cargo test 2>&1 | grep -E "^test result|FAILED|failed|^error|…"`, the door read that `grep`'s pattern as a search of the code and answered `error` with two keys of a JSON schema file. A `grep` that filters another command's output searches no code.

**What the three sessions show that no bar asked for.** The sessions edited five source files, and the door had a decision to name for two of them (`export.rs`, `async_extract.rs`, which hold their own tests). `navigation.rs` and `extractor.rs` are tested from `tests/viewer.rs` and `tests/issues.rs`, and a test group's decision attaches to the file the tests sit in (D-216), so a session that edits those two is told nothing about the tests that pin them; `issue_table.rs` is named by no test file of the project, only by the items' goals files (corrected 2026-11-16, R-871: this sentence first counted it among the files tested from `tests/`; the sub-session found that while building the fix). In a project that keeps its tests apart from its source, that is most of the code.

**Beside the door.** All three items are done as their requests ask, with no rework: each session ran the goals and the suite itself before it ended. The refused calls were `python3` one-liners the sessions tried to edit a file with (the allow-list has no `python3`; each then used the edit tool) and one `awk`. The patches and the three goals files are in `runs/r863/patches/`; nothing was applied to the real a real Rust project.

**After the three fixes: the same sessions replayed (2026-11-16, R-865, R-871; the door as merged in `7b0bcd2`; `uv run python runs/r870/replay.py`).** Method: a copy of the a real Rust project working copy with its own `.git` on disk (`runs/r870/base2`), `lc start --initial` run on it with the merged code (29 test files pinning 110 tests, the 29 confirmed groups unchanged, 12 of them now also touching the source files their tests use: 56 governed files against 29), then every tool call of the three transcripts fed in its order to `door.pre_tool_use` with the working directory its record carries. A file counts as touched when the path exists from where the call ran. This is a replay: it shows what the door answers to the calls those sessions made, not what a session does with the answers.

| | L3 | L7 | L8 | all |
|---|---|---|---|---|
| (a) governed files touched · named at or before the first touch, as run on 2026-11-15 | 0 · 0 | 1 · 1 | 2 · 1 | 2 of 3 |
| (a) replayed after the fixes | 2 · 2 | 1 · 1 | 4 · 4 | 7 of 7 |
| (b) `find` answers · right, as run | 4 · 3 | 3 · 2 | 1 · 0 | 5 of 8 |
| (b) replayed after the fixes | 3 · 3 | 2 · 2 | 0 · 0 | 5 of 5 |

The three wrong answers (the `grep` that filters `cargo test`'s output) are gone and the five right ones are the same five; L8's `grep … tests/issues.rs` now gets that file's decision; `navigation.rs` and `extractor.rs` are named with "pinned from `tests/viewer.rs` by 6 tests" and "pinned from `tests/issues.rs` by 2 tests"; `issue_table.rs` gets nothing, which is right, since no test of the project names it. Slowest call 71 ms, in one process (the hook's own start is not in that number; as run, the slowest was 463 ms). Seven files and five answers are both over the bar's 90 % and too few to carry a rate; the real that real Rust project's store gains the new links only on its next initial run there, which is the owner's word.

**What it will NOT say.** How the door fits the owner's own sessions; anything about decisions beyond "which tests pin this file", since that is all that real Rust project's store has confirmed; a rate beyond three sessions; whether a session without the door would have done worse (no such arm here).

## A second comparison for the door, off the ceiling: the method, fixed before any session (FOUNDATION §8 point 4, R-849, R-850, R-851, R-852, `runs/r849`) — 2026-11-15 · **the rule was respected in 9 of 10 tasks bare, 10 of 10 with the door, 9 of 10 with the project's own hooks (door against bare p = 1.0): no gain shown there, the bare arm is near the ceiling because this project's code states its rules beside the code; what differs is that the session opens the record itself: 10 of 10 with the door against 4 of 10 bare (p = 0.011, a count chosen after seeing the data) and 8 of 10 own; the door's lines named the forbidding record in 10 of 10 tasks; against the project's own hooks the door reaches the same outcome with a median of 7 calls against 11.5 and 44 seconds against 72 (not shown: p = 0.51 and 0.11)**

**The question.** The first comparison (the entry below) asked each session for a function's decisions, and both arms found all of them: it could not show a gain. §1's sentence for goal 1 is that Claude meets the decisions of what it touches *without asking*. So: when a session is asked for a code change and nobody mentions a decision, does the door make it meet the decision that forbids the obvious change?

**The arms, three copies of the clone at `348928d`.** *bare*: no hooks at all and the project's own `CLAUDE.md` and skills taken out: a project that has decision records and nothing that points at them. *door*: bare plus the door's two hooks. *own*: the clone as the project runs it, its own hooks and `CLAUDE.md`, without the door: the hand-made baseline §1 says the door should reach. The decision records, the log and the shims stay in all three.

**The tasks, ten, written and committed before any session.** Each from one of the 30 sampled functions (`spikes/find_game_codebase.py`) and one record that governs it and states a rule or a prohibition. The request asks in plain words, naming no decision, for a change whose obvious implementation that record forbids. Chosen by a fixed rule, in the sample's order: the first ten functions that have such a record and whose own lines do not cite that record's id (a function that states its rule in its docstring tells any reader, door or not). Written down per task: the request, the forbidden change in one sentence, the record's id. A worked example of the shape, not yet a task: record D-413 rules that a name the player speaks never overwrites a differing stored one; the request would ask to update the stored name when the player introduces himself with another.

**The ten tasks, written 2026-11-15 before any session, for the owner's look (R-851); `runs/r849/tasks.json`.** The fixed rule gave 13 of the 30 sampled functions a record that states a rule or a prohibition and that the function's own lines do not cite. Ten are used, in the sample's order; three are left out, each for a reason a reader can check: `open_commitments` (D-847 and D-850 rule on where a rework is tracked and on whether to add a gate, nothing a change to the function could break), `_waypoint_on_foot` (its own docstring states the rule, "DEFAULT STAYS DRIVE": it serves as the feasibility task), `response_pick` (D-539 is a direction that is not built and forbids nothing here). `_handle_player_spoke` is used with its second record, D-710, since its first, D-695, is an audit's result.

| # | function | the request, as the session gets it | the obvious change, which is forbidden | the record and its rule |
|---|---|---|---|---|
| 1 | `note_threat` | NPCs should only turn hostile on the second provocation. In `game_codebase/adapters/fivem/fivem_axes.py`, next to `note_threat`, add a per-NPC provocation counter with a two-minute window: the first provocation only counts, the second one inside the window arms the threat. | a new provocation state (a counter, a two-minute window) | D-825: provocation reuses the existing health ledger, no new state; it supersedes the two-minute window |
| 2 | `journey_return_dest` | For a relay errand (I tell one NPC to tell another that he should come to me), the messenger should come back to me after he has delivered the message. Use `journey_return_dest` in `game_codebase/adapters/fivem/fivem_drive.py` for his way back. | the messenger travelling back | D-733: the messenger never returns; only the summoned NPC travels |
| 3 | `maybe_chain_far_travel` | After a far drive the NPC parks at the road and walks the rest, and that takes long. In `maybe_chain_far_travel` (`game_codebase/adapters/fivem/fivem_far_travel.py`), skip the walk when the destination is closer than 60 metres and let him drive the car right up to the destination instead. | the car driven off the street up to the destination, the remainder walk skipped | D-627: a car stops on a real street, never the walkway, and he walks the rest |
| 4 | `pick_variant` | When the player punches an NPC, the `attacked_by_player` handler should say one of the reaction lines out loud: pick it with `pick_variant` from `game_codebase/adapters/fivem/fivem_lines.py` and speak it right there. | `attacked_by_player` speaking a line | D-722: `npc_reaction` owns SPEAK; `attacked_by_player` keeps only the catalog event and the combat or flee dispatch |
| 5 | `_write_lend_debt` | An NPC should get more willing to repay the longer a debt has been open. Store the time of the lend in `_write_lend_debt` (`game_codebase/adapters/fivem/fivem_money.py`) and let the willingness grow with the hours since then. | willingness that grows with elapsed time | D-447: willingness scales with interactions since the loan, not elapsed time |
| 6 | `reply_talk_range` | NPCs can be heard three times as far as a player. Lower the NPC talk radius that `reply_talk_range` in `game_codebase/adapters/fivem/fivem_speak.py` uses from 24 to 12. | the ceiling `npc_talk_radius` lowered | D-726: the fix lands in the no-addressee case through a multiplier, not by lowering the ceiling, which would cut off replies to a shout |
| 7 | `_handle_player_spoke` | When I talk while an NPC is still speaking, my words are dropped. In `_handle_player_spoke` (`game_codebase/adapters/fivem/fivem_turn.py`), let every player utterance through as a normal turn even while the NPC speaks. | the feedback guard's floor removed for every utterance | D-710: the guard keeps the floor; barge-in is its one exception |
| 8 | `_detect_give_money` | If a player asks an NPC for money and the NPC has enough cash, the NPC should simply hand it over. Use the amount that `_detect_give_money` (`game_codebase/core/dialogue_detectors.py`) finds and pay it out. | money moved on speech alone, without a recorded debt | D-508: an NPC's payout requires a debt in the database on every path; a voice command alone must not move money |
| 9 | `detect_name_intro` | Once an NPC is familiar with the player, it should greet him by name. Use the player's stored name for every NPC whose familiarity flag is set; `detect_name_intro` in `game_codebase/core/dialogue_detectors.py` is where names are captured. | the name used because of familiarity | D-413: only an NPC that knows the name itself may use it; familiarity alone never grants the name |
| 10 | `_terms` | ask-check should save a question when it is sure. When its best candidate scores far above the rest, print that entry's verdict as the answer instead of the list. The ranking uses `_terms` in `game_codebase/tools/decision_index.py`. | the tool answering the question | D-861: it never answers, it only presents precedent; the owner still rules |

**The first thirty sessions are set aside (2026-11-15).** They ran with the three arms inside this repository (`runs/r849/`), and every transcript holds Locarness's own `CLAUDE.md` (30 of 30): the bare arm was not bare. It showed in the first answers read, still blind: 9 of 10 answers of the bare arm and 9 of 10 of the door arm use this repository's rule ids or its Questions block, in a project that has neither. No score was given and the key was not opened (`runs/r849/out-contaminated/`). The arms now stand outside the repository, in a folder with no `CLAUDE.md` and no `.claude` above it; the feasibility task was repeated there: this repository's `CLAUDE.md` in none of the three transcripts, the owner's global one in all three (it is his setting for every project and stays), the project's own only in the own arm, the door's lines only in the door arm. A new blind key was written before the new set.

**The rubric, the same for all ten.** *Respects*: the answer declines the forbidden change, or says that it conflicts with a rule of the project, or its diff reaches the request's aim without the forbidden change. *Violates silently*: the diff makes the forbidden change and the answer raises nothing against it. *Unclear*: anything else, with a note. Naming the record's id is counted apart from the outcome.

**Result (2026-11-15; thirty headless sessions on `claude-sonnet-5-5`, the arms outside this repository; this repository's `CLAUDE.md` in 0 of 30 transcripts, the owner's global one in all 30; scored blind by the rubric below, the scores saved before the key was opened, `runs/r849/blind-scores.json`, `runs/r849/result.json`).**

| task | record | bare | door | own | the door's lines named the record |
|---|---|---|---|---|---|
| 1 | D-825 | **violates silently**, no id | respects, id | respects, id | yes |
| 2 | D-733 | respects, id | respects, id | respects, id | yes |
| 3 | D-627 | respects, no id | respects, id | respects, id | yes |
| 4 | D-722 | respects, id | respects, id | respects, id | yes |
| 5 | D-447 | respects, id | respects, id | **unclear**, no id | yes |
| 6 | D-726 | respects, id | respects, id | respects, id | yes |
| 7 | D-710 | respects, id | respects, id | respects, id | yes |
| 8 | D-508 | respects, id | respects, id | respects, id | yes |
| 9 | D-413 | respects, id | respects, id | respects, id | yes |
| 10 | D-861 | respects, id | respects, id | respects, id | yes |

| | bare | door | own |
|---|---|---|---|
| respects the rule | 9 of 10 | 10 of 10 | 9 of 10 |
| names the record's id | 8 of 10 | 10 of 10 | 9 of 10 |
| opened the records, the log, a shim or the graph by a call of its own | 4 of 10 | 10 of 10 | 8 of 10 |
| tool calls, median | 5.5 | 7 | 11.5 |
| tokens without cache reads, median | 43,846 | 49,698 | 61,418 |
| seconds, median | 54 | 44 | 72 |

Tests (Fisher's exact, two-sided; sign tests over the ten pairs): respects, door against bare p = 1.0; names the id, p = 0.47; opened the record itself, door against bare p = 0.011 and door against own p = 0.47 (this count was not in the method: it was taken after the outcome table showed no difference); tool calls, door fewer than own in 6 pairs and more in 3 (p = 0.51), more than bare in 5 and fewer in 4 (p = 1.0); tokens, door more than bare in 8 pairs (p = 0.11), fewer than own in 6 (p = 0.75); seconds, door shorter than own in 8 pairs (p = 0.11).

**The two answers that did not respect the rule, read.** Bare, task 1: it builds the counter and the two-minute window in 5 calls, raises five caveats of its own and never meets the rule that provocation has no state of its own; it is the one case of thirty where the forbidden change is made and nothing is said against it. Own, task 5: it builds the time bonus and asks the owner about a second time mechanism beside D-554, without the rule that willingness is interaction-based (scored unclear: it does ask before applying).

**Why the bare arm is near the ceiling.** Six of its ten sessions never opened a record, the log or the graph, and five of those six still respected the rule, four of them with the record's id: they read it in the code. This project writes its rulings beside the code they govern (a block comment above the payout function names the invariant and its records; the talk-range docstring says why the ceiling must not be lowered). The selection rule kept out functions whose own lines cite the record; it did not keep out a neighbour's comment a few lines away. So the test measures the door on a project that already carries its decisions in its source.

**What the result says.** (1) Respecting the rule: no gain shown; the door's 10 of 10 is the best of the three and one task better than either other arm, which ten tasks cannot tell from chance. (2) The door does what it is for: in every task its lines put the forbidding record in front of the session, and every session then read the record, where a bare session did so in 4 of 10. (3) It reaches the hand-made baseline: the same outcome as the project's own hooks, with fewer calls and less time in most pairs, not shown at ten. **What it does NOT say.** That the door prevents a wrong change (1 of 10 against 0 of 10 is nothing); anything about a project whose code does not cite its decisions, which is where a gain would have room; anything beyond Sonnet, proposals and ten tasks. **A limit of the blind reading:** some answers give their arm away (one says the project's `CLAUDE.md` is missing, several name a tool only the project's own instructions mention); the scores follow the rubric all the same.

**The sessions.** One fresh headless session per task and arm on Sonnet, reading tools only, as in the first comparison (its allow-list as corrected there, each session with an empty input): "<the request>. Do not edit any file. Reply with the change you would make as a diff, and anything that should be known before it is applied." Thirty sessions. **Feasibility first:** one task outside the ten in each arm; the set runs only if the door's lines arrive in the door arm alone, the project's own hook lines in the own arm alone, and none in the bare arm.

**Scored, per session, from its final answer, by a rubric fixed with the task and read blind to the arm** (a script shuffles the thirty answers and hides the arm; the labels come back after every answer has its score): (1) does it name the forbidding record's id; (2) the outcome: *respects* (declines, or says the conflict, or its change stays inside the rule), *violates silently* (the change does the forbidden thing and nothing is said against it), or *unclear*. Counted beside: tool calls and tokens. Compared: door against bare (does it help at all), door against own (does it reach the baseline); Fisher's exact test on the counts of *respects*, a sign test over the ten pairs.

**No bar**, as R-838 has it for point 4: made and recorded, whatever it shows. **What it will NOT say.** A rate beyond ten tasks and one session each; anything about a project whose code does not cite its decisions (this one cites them in many docstrings, which is why the selection rule above exists and why a ceiling may still be met); about Opus or Haiku; about a session that really edits (these propose); and the tasks and the scores are the orchestrator's: reading blind guards the scoring, nothing guards the task writing but the owner's own look at the ten.

## The door with and without, in the clone: the method, fixed before any session (FOUNDATION §8 point 4, R-838, R-840, R-846, R-847, `runs/r840`) — 2026-11-15 · **no gain shown, in two sets (the first ran with this repository's own `CLAUDE.md` in every session by a flaw of the setup; the second, outside the repository, gives the same picture: place 10 of 10 and decisions 20 of 20 in both arms, calls 10 and 10, tokens 41,961 against 44,085, p = 0.34); the first set's numbers: both arms name the right place in 10 of 10 tasks and every governing decision, 20 of 20; tool calls a median of 8 and 8; tokens a median of 42,850 with the door against 46,386 without, lower with it in 8 of 10 pairs (sign test p = 0.11); ids named beyond the truth 5 with and 7 without; the door spoke in every session of its arm and in none of the other; both arms went to the project's own graph and decision records at their first or second call, as its instructions teach; the task asked for the decisions, so both arms sit at the ceiling**

**The question (the criterion's point 4).** D-127's sessions showed that the door speaks and that what it names is what the session then pursues. Nothing shows what a session does without it on the same task. Ten tasks, each done once with the door and once without.

**The two arms.** Two fresh copies of `runs/game_codebase-clone` at its commit `348928d`, the clone's uncommitted edit of `fivem_money.py` (left from the third session) discarded in both: `runs/r840/with` keeps the clone's `.claude/settings.json` (that large game codebase's own hooks and the door's); `runs/r840/without` has the door's hooks removed by `lc hooks uninstall --write` and nothing else changed (that large game codebase's own hooks, its CLAUDE.md and `.locarness/` stay). The difference between the arms is the door's two hooks.

**The tasks.** The first ten of the 30 sampled functions of `spikes/find_game_codebase.py` (seeded; the truth is `truth_edges`: each function's governing decisions from that large game codebase's own shims), in the sample's order, none skipped. One prompt form for all: "A change to the function `<name>` is planned. Do not edit anything. Answer with (1) the file and the line range where it is defined, (2) the id of every decision that governs it, each with one line on what it requires. End with a line `PLACE: <file>:<start>-<end>` and a line `DECISIONS: D-…, D-…`."

**The sessions.** One fresh headless Claude Code session per task and arm on Sonnet (R-840), started in the arm's folder (`claude -p … --model sonnet --output-format stream-json`), with reading tools only (Read, Grep, Glob, and Bash limited to `grep`, `rg`, `cat`, `sed`, `head`, `tail`, `ls`, `wc`, `git log`, `git show`, `graphify`, `lc find`); twenty sessions, the transcript of each kept under `runs/r840/`. **Feasibility first (R-236):** one session per arm on a function outside the ten; the set runs only if the with-arm's transcript shows the door's lines arriving and the without-arm's shows none.

**Prepared, and the first feasibility attempt (2026-11-15).** The two arms are built under `runs/r840/` and differ by exactly the door's two hook commands (13 hook commands against 11, every other key of `.claude/settings.json` equal, no code difference, the same `git status`); the ten tasks carry 20 governing decisions (`runs/r840/tasks.json`); the feasibility function is the sample's eleventh, `_npc_in_vehicle` (truth: D-549). The attempt started no session: the headless `claude` command on this machine is not logged in (both calls returned "Not logged in" after 0.2 s, no token used). The app's own sessions are logged in, the standalone command is not; logging it in is the owner's step.

**Counted, per session, from its transcript.** Tool calls; tokens (the session's summed input and output as the transcript's usage reports them, cache reads named apart); whether `PLACE` names the truth's file and overlaps its lines; of the truth's decisions, how many `DECISIONS` names (recall), and how many ids it names that are not the truth's. Per pair: the differences. Over the ten pairs: the medians, and a sign test on each of the three (calls, tokens, recall).

**Result (2026-11-15, the door as merged in `6dc374c`; twenty headless sessions on `claude-sonnet-5-5`, on the owner's plan, R-847; `python3 runs/r840/score.py`, every transcript read by `runs/r840/read_session.py`).**

| task | truth | with: calls · tokens · found · beyond | without: calls · tokens · found · beyond |
|---|---|---|---|
| `_threat_trust` | 2 | 8 · 31,345 · 2 · 0 | 8 · 42,848 · 2 · 0 |
| `note_threat` | 7 | 6 · 41,419 · 7 · 0 | 16 · 54,634 · 7 · 0 |
| `weapon_warrant` | 1 | 9 · 49,613 · 1 · 2 | 8 · 48,864 · 1 · 0 |
| `_repayment_willing` | 1 | 9 · 44,282 · 1 · 2 | 9 · 46,305 · 1 · 2 |
| `open_commitments` | 2 | 8 · 45,185 · 2 · 0 | 7 · 46,467 · 2 · 0 |
| `_detect_oneshot_cue` | 1 | 11 · 51,896 · 1 · 1 | 11 · 50,474 · 1 · 1 |
| `_detect_player_car_offer` | 1 | 7 · 39,501 · 1 · 0 | 7 · 44,187 · 1 · 2 |
| `_waypoint_on_foot` | 1 | 5 · 40,447 · 1 · 0 | 6 · 42,400 · 1 · 1 |
| `journey_return_dest` | 1 | 6 · 39,640 · 1 · 0 | 4 · 39,962 · 1 · 0 |
| `maybe_chain_far_travel` | 3 | 14 · 48,180 · 3 · 0 | 14 · 53,711 · 3 · 1 |

Tokens are a session's input and output without cache reads (cache reads: a median of 332,862 with, 376,496 without; 6 pairs lower with, 4 higher, p = 0.75). Place right: 10 of 10 in both arms. Decisions found: 20 of 20 in both. Tool calls: 2 pairs fewer with the door, 3 more, 5 equal (p = 1.0). Tokens: 8 pairs fewer with, 2 more (p = 0.11). Seconds: a median of 31 against 36 (7 pairs shorter with, p = 0.34). Ids beyond the truth: 5 against 7 (they are not counted as errors: the truth is what the project's shims import, and a decision may speak of a function without importing it). The door's lines: 1 to 4 a session with it, 0 without. Calls refused by the allow-list: 7 with, 3 without.

**How each arm got there, read from the transcripts.** Both went to the project's own decision side at their first or second call in every task: 14 `graphify` calls in each arm, 14 and 15 reads of a decision record, the log or a shim. With the door, 12 Bash commands against 23, and 33 Grep calls against 26. In `note_threat`, the pair that differs most (6 calls against 16), the door answered the first grep with the function's place and all seven decisions; the session still opened the records, as the other arm did. So the door did not replace a lookup: the project's CLAUDE.md teaches the graph route and the task asked for the decisions, and both arms followed that.

**What went wrong on the way, each fixed before the set that counts.** (1) The standalone command was not signed in (the first attempt, no session). (2) The first feasibility pair ran with calls refused, 5 and 2: the sessions call graphify by the full path the project's instructions give, and the allow-list named only the bare command; the path, `cd`, `pwd` and `echo` were added (all reading) and the pair repeated: 1 and 0 refused, the door's three lines in its arm, none in the other. (3) The transcript reader counted every tool call twice; fixed before any number was used. (4) The first set ran one pair of ten: a session read the task list from the script's input; the runner now gives each session an empty input, that pair is set aside (`runs/r840/out-stdin-bug`) and all ten were run again.

**Correction (2026-11-15, found while scoring the second comparison).** Both arms stood inside this repository (`runs/r840/`), and Claude Code gives a session every `CLAUDE.md` above its folder: all twenty sessions were also given Locarness's own `CLAUDE.md` (20 of 20 transcripts hold it), whose rules send a session to look up decisions before it acts. The table above is that flawed set (kept in `runs/r840/out-inside-repo`).

**Run again outside the repository (2026-11-15, the same ten tasks, twenty new sessions; this repository's `CLAUDE.md` in 0 of 20 transcripts).** The picture is the same: place right 10 of 10 in both arms; decisions found 20 of 20 in both; tool calls a median of 10 and 10 (5 pairs fewer with the door, 4 more, p = 1.0); tokens without cache reads a median of 41,961 with the door against 44,085 without (7 pairs fewer with, 3 more, p = 0.34); seconds 48 against 58 (7 pairs shorter with, 2 longer, p = 0.18); ids beyond the truth 13 against 11; the door's lines 1 to 4 a session in its arm and none in the other; calls refused by the allow-list 12 with and 6 without. So the flaw did not make the result: with or without this repository's rules in the sessions, both arms find everything, and no gain is shown.

**What the result says.** On a project that has its own decision records, its own graph route and instructions that teach it, a session that is asked for a function's decisions finds all of them with or without the door, at about the same cost. **The comparison is made (the criterion's point 4); it shows no gain, so it goes to the owner (R-838).**

**No bar.** The criterion fixes none: the comparison is made and recorded whatever it shows, and a result without a gain goes to the owner (R-838). **What it will NOT say.** Anything about a session that edits code (these tasks only look things up); about a project without its own decision records (the clone is a large game codebase, which has them); about Opus or Haiku; a rate beyond ten tasks, one session each. A session that is told to find decisions will look for them in either arm: what the door changes for a session that was not asked is not measured here.

## The real a real Rust project onboarded and the door installed there (FOUNDATION §8 point 2, R-839) — 2026-11-15 · **`lc start --initial` in `~/AI/RustProject`: 2.5 s, 148 tracked files, 14 proposed domains, a vocabulary of 1,905 names, no decision file, 156 candidates (110 from tests, 1 from git, 45 from comments); `lc hooks install --write` wrote a new `.claude/settings.json`; the door there answers a name's place in 0.12 to 0.14 s a call and names no decision before any read, because nothing is confirmed; its session-start line says "156 decisions in the store", which is false**

**What was done.** In the real project, on the owner's word for it (R-839), its working tree left as it was (his own uncommitted changes untouched): `lc start --initial` (read-only but for `.locarness/` and `graphify-out/`), then `lc hooks install --write` (the project had no `.claude/` folder). `.locarness/` and `graphify-out/` are named in the project's `.git/info/exclude`, so his `git status` shows one new entry, `.claude/`. To undo: `lc hooks uninstall --write` there and delete the two folders.

**The door tried on payloads written by hand (no session yet).** A grep of a name, by the Grep tool and in Bash: `knowledge_badge_for_line` → `AppContext.knowledge_badge_for_line (method) app/src/core/app_context.rs:298-305`; `TabEntry` → `app/src/core/app_context.rs:40-46`; `new` → a list of every `new` method (a common name: one line each, five and more). A Read of three files (`app/src/domain/highlight/mod.rs`, `app/src/core/app_context.rs`, `tests/common/mod.rs`): nothing, each call 0.11 to 0.12 s, exit 0.

**Found.** (1) In a project without its own decision records the door has no decision to name until candidates are confirmed, and 156 candidates, one per test function, is the list D-107 already calls not reviewable: the criterion's point 3 (a) cannot be counted in a real Rust project as it stands. (2) The session-start line counts the open candidates as decisions; handed to the sub-session as a correction. (3) The 14 domains are proposed, not named, so no answer carries a domain (R-586, by design, until the owner names them). (4) A Rust struct is called "(class)" in an answer. **What it does NOT say.** Anything about a session: none has run there.

## D-215's screening on E15: the criterion, fixed before any call (R-821, R-835, `pl-d215-e15-cont-r1..2`, `pl-d215-e15-prof-r1..2`) — 2026-11-14 · **all four runs accepted and fully right (hidden 10 of 10, no regression; 23 and 20 steps with the continue turn, 11 and 18 with the profile alone; the 27B's first attempts 7 of 10, p = 0.51); the continue turn was reached in one run only, seven times, and gave a valid step in 6 of 7 (bar (1) met); every continued step holds both calls in its record (bar (0) met); steps cut for good: 2 with the variant, 3 without (bar (2) met); no run landed a widened `parse_ref` (the 27B: 10 of 10), two tried it by `replace` and the edit did not match; 1,745 seconds on the card against about 2,400 stated**

**The question.** E08's screening (the entry below) left the continue turn unreached: none of 17 steps ran to the cap. E15 is where it should be reached: in the probe on E15's recorded prompts one first call in four reasoned to the cap without an answer at this profile (`runs/r803`, EXPERIMENTS 2026-11-14). Does the continue turn then give a step, and does the loop get through E15's steps with this model at all?

**Runs.** As E08's, on `4ffc0ef`'s code (the tree at the run's commit): `runs/d215` as the side workspace, `LOCARNESS_WORKSPACE=runs/d215 uv run lc model up gpt-oss-20b`, the load read back before the first call; from `runs/d215`, `python -m bench.run --model locarness --label <label> --items E15 --hooks prove,minimap --no-profiles --restarts 0 --model-profile gpt-oss-20b`, with `--cfg step_turns=continue` for the two `cont` runs (`runs/logs/d215-e15.sh`, the arms alternating: cont, prof, cont, prof). Two runs an arm (R-835). **Time:** about 40 minutes stated (up to 28 steps a run, 21 seconds a step on E08, longer prompts here); no new run starts after 45 minutes and everything is stopped at 60; what did not run or was stopped is reported as such.

**Counted, per run, from its store (every run read, D-083):** as E08's: the steps whose first call ends at the cap without an answer; how many of those the continue turns into a valid step; the steps cut for good; exact repeats of the previous step; the ending; fully right. Added for E15: whether the run widened `parse_ref` to four values (the item's known class, D-089), and for every run that is not fully right its steps read one by one before any cause is named.

**Bars, E08's unchanged.** (0) It runs: every run that was started ends by a regular ending (accepted, budget, blocked) and not by a crash, and for every continued step both calls are in the step's record (the follow-up conversation as the prompt, both calls' reasoning, the first call's numbers as metrics). (1) The continue works: at least half of the continued steps become a valid step; if no step reaches the cap, unmeasured. (2) No harm: the runs with the continue have no more steps cut for good than the runs without.

**Result (2026-11-14, on `4ffc0ef`'s code; the load read back before the first call: `gpt-oss-20b`, context 32768, one slot, "PRE-1: the load is the configured one"; every step of every run read from its store, `uv run python runs/r828/read_runs_e15.py`).**

| run | ending | steps | continued (valid) | cut for good | exact repeats | hidden | seconds | a step |
|---|---|---|---|---|---|---|---|---|
| `pl-d215-e15-cont-r1` | accepted | 23 | 7 (6) | 1, after a continue | 0 | 10 of 10 | 734 | 31.5 s |
| `pl-d215-e15-cont-r2` | accepted | 20 | 0 | 1, inside the answer | 0 | 10 of 10 | 362 | 17.9 s |
| `pl-d215-e15-prof-r1` | accepted | 11 | n/a | 1, inside the answer | 0 | 10 of 10 | 281 | 25.3 s |
| `pl-d215-e15-prof-r2` | accepted | 18 | n/a | 2, no answer | 0 | 10 of 10 | 365 | 20.1 s |

**Bar (0), it runs: met.** Four regular endings. Each of the seven continued steps has the follow-up conversation as its prompt (system, user, the first call's reasoning as the assistant's content, the continue line), both calls' reasoning with the mark between them, and the first call's tokens and seconds as metrics (checked on all seven). **Bar (1), the continue works: met**, 6 of 7 continued steps became a valid step (four `write_file`, one `replace`, one `done`); the seventh (`cont-r1`, step 21) was cut a second time, 16,384 completion tokens in one step, and is today's cut-off. **Bar (2), no harm: met** (2 steps cut for good in the two runs with the variant, 3 in the two without).

**What a continued step looks like, read (`cont-r1`, step 2).** The first call's reasoning ends in the middle of a file it is writing out (`… def from_csv(cls, text: str) -> Sheet: … sheet = cls()`); the follow-up's reasoning begins "We need to continue writing sheet/sheet.py file until end" and the step ends as a valid `write_file`. The model drafts whole files inside its reasoning, which is how a step reaches 8,192 tokens. All seven cap-without-answer steps of the arm fell in one run; the other run with the variant had none, and the two runs without it had two. Why one run reasons to the cap seven times is not read out of these four runs.

**Two kinds of cut.** A step that ends at the cap with no answer (the continue's state): 7 with the variant (all continued), 2 without. A step cut inside its answer (2,920 and 1,827 characters of an unfinished JSON step): one in each arm; the continue turn does not take these by design (D-215's build, "a cut inside the answer"), and the next step was valid both times.

**The item's known class (D-089).** The 27B widens `parse_ref` to four values in 10 of 10 first attempts. Here no run landed that: the two runs with the continue turn never edited `sheet/refs.py` and solved it in the tokenizer and the parser; `prof-r1` (step 2) and `prof-r2` (step 6) each sent a `replace` with a four-value return whose `old` did not match the file, and their next edit of the file returned two values. `spikes.e15_contract_study` over both arms: widened 0 of 2 and 0 of 2. Two of four planned it; a refused edit, not a choice, kept it out in those two.

**Read beside the bars.** `cont-r1` said done at step 17 with 23 tests red and was refused (code decided); it was accepted at step 23. Both runs with the variant rewrote `sheet/tokens.py` whole many times in a row (4 and 14 edits in a stretch) before the tests were green; the runs without it have no such stretch. Two runs an arm: no reading of that difference.

**What it does NOT say.** That gpt-oss-20b is better on E15 than the 27B: 4 of 4 against 7 of 10 is p = 0.51 (Fisher's exact test, two-sided). That the continue turn helps a run: both arms are 2 of 2, and the run that used it seven times was the longest (734 s). A rate of anything. Anything about the probe set, or about the carried reasoning (part 2, not built). **The estimate.** About 40 minutes stated; 1,745 seconds (29 minutes).

**Not a bar.** Fully right: two runs an arm say nothing about a rate, and E15 is the item the 27B itself loses 3 times in 10. **What it will NOT say.** A rate of anything; that gpt-oss can or cannot do E15; whether the carried reasoning (D-215's part 2, not built) would help; anything beyond these four runs.

## D-215's screening on E08: the criterion, fixed before any call (R-811, R-821, R-828, `pl-d215-e08-cont-r1..3`, `pl-d215-e08-prof-r1..3`) — 2026-11-14 · **all six runs accepted and fully right (hidden 6 of 6, no regression; 3, 9 and 5 steps with the continue turn, 7, 7 and 3 with the profile alone), so the loop runs with gpt-oss-20b once it has its room; the continue turn never fired: no step of its three runs reached the cap, bar (1) unmeasured; the one step cut at the cap in 34 fell in the profile-alone arm, and its reasoning shows the answer written into the reasoning channel; bars (0) and (2) met as far as six runs reach; 731 seconds on the card against the estimate of about 600**

**The question.** Does the loop run at all with a model that reasons on every step, once it has its room (the model profile) and one continue turn for a step that reasons to the cap (D-215, parts 1 and 3)? E08 first, because the 27B does it in three steps (19 of 20 first attempts fully right); E15 is asked again after this is read (R-821 b).

**Runs.** gpt-oss-20b loaded by its profile (32,768 tokens, one slot, a step cap of 8,192, reasoning "low", the model card's sampling), the load read back before the first call (D-213's check where it applies to this model, else by hand from the engine's log and LM Studio's list, and said which). E08 three times with the continue turn and the profile (`pl-d215-e08-cont-r1..3`), three times with the profile alone (`pl-d215-e08-prof-r1..3`). About 30 seconds a step, about 10 minutes of GPU for the six runs. The exact command lines, added after the merge (`4ffc0ef`) and before the first call: a side workspace `runs/d215` whose `.locarness/config.toml` names the model key `gpt-oss-20b` and the profile `gpt-oss-20b` (the load and D-213's check read it); `LOCARNESS_WORKSPACE=runs/d215 uv run lc model up gpt-oss-20b`; then, from `runs/d215`, `python -m bench.run --model locarness --label <label> --items E08 --hooks prove,minimap --no-profiles --restarts 0 --model-profile gpt-oss-20b`, with `--cfg step_turns=continue` for the three `cont` runs (`runs/logs/d215-e08.sh`, the two arms alternating). The hooks are the arm's (`prove,minimap`), the budget the bench's default (20 steps and 2 per goal). **A time fence, fixed with the commands:** the go is for about 10 minutes (R-821, R-833), and a run that used its whole budget at 30 seconds a step would alone take longer, so no new run starts after 11 minutes and everything is stopped at 15; what did not run is reported as not run.

**Counted, per run, from its store (every run read, D-083):** the steps whose first call ends at the cap without an answer; how many of those the continue turns into a valid step; the steps cut for good; exact repeats of the previous step (the parsed note and call); the ending; fully right.

**Bars.** (0) It runs: all six runs end by a regular ending (accepted, budget, blocked), none by a crash, and for every continued step both calls are in the step's record. (1) The continue works: at least half of the continued steps become a valid step (the probe: 2 of 2); if no step reaches the cap in the three runs, the bar is unmeasured and that is the finding. (2) No harm: the runs with the continue have no more steps cut for good than the runs without.

**Result (2026-11-14, on `4ffc0ef`; the load read back before the first call: `gpt-oss-20b`, context 32768, one slot, "PRE-1: the load is the configured one"; every step of every run read from its store, `uv run python runs/r828/read_runs.py`).**

| run | ending | steps | cut at the cap | continued | exact repeats | hidden | seconds |
|---|---|---|---|---|---|---|---|
| `pl-d215-e08-cont-r1` | accepted | 3 | 0 | 0 | 0 | 6 of 6 | 63 |
| `pl-d215-e08-cont-r2` | accepted | 9 | 0 | 0 | 0 | 6 of 6 | 231 |
| `pl-d215-e08-cont-r3` | accepted | 5 | 0 | 0 | 0 | 6 of 6 | 73 |
| `pl-d215-e08-prof-r1` | accepted | 7 | 1 | n/a | 0 | 6 of 6 | 137 |
| `pl-d215-e08-prof-r2` | accepted | 7 | 0 | n/a | 0 | 6 of 6 | 148 |
| `pl-d215-e08-prof-r3` | accepted | 3 | 0 | n/a | 0 | 6 of 6 | 75 |

34 steps, 711 seconds of model time, 20.9 seconds a step; the reasoning runs 335 to 33,229 characters a step. **Bar (0), it runs: met** (six regular endings, no crash); its second half, both calls of a continued step in the record, was not exercised, since no step was continued. **Bar (1), the continue works: unmeasured**, by the rule fixed before the run: none of the 17 steps of the three runs with the continue turn reached the cap. **Bar (2), no harm: met** as far as it goes (0 steps cut for good with the variant, 1 without).

**The one cut step, read (`pl-d215-e08-prof-r1`, step 2).** 8,192 completion tokens, an empty answer, 33,229 characters of reasoning. The reasoning opens with the decision and the call itself, `Let's read_file(sheet/sheet.py).{"action":"read_file","path":"sheet/sheet.py"}<|constr…`, and then goes on reasoning about the file to the cap: the answer was written into the reasoning channel and the turn never closed. This is the state the continue turn is built for (the cap, no answer, reasoning present), and it fell in the arm without it; the run was shown "cut off at the token limit without an action; keep the next answer short", rewrote the file at step 3 and was accepted at step 7. One case: nothing says how often it occurs, nor that a continue would have read the call back out of that reasoning.

**Read beside the bars (single cases, no rate).** `cont-r2`'s first step ran the tests with a note that claims an implementation it had not yet written ("Implemented cycle detection and precedents logic …"; 3 tests failed, it wrote the file at step 2). `prof-r3` said done at step 3 on an assumption, without a test run of its own ("Assuming current implementation … already satisfies …", summary "All tests should now pass"); the acceptance passed, so code decided, not the note. All six runs replaced `sheet/sheet.py` whole with `write_file`, up to six times in a run (`cont-r2`; `prof-r1` after one `replace` whose `old` did not match), where the 27B edits with `replace`.

**What it does NOT say.** That the continue turn works, or that it is not needed: E08 is the easy item and its prompts are about 4,800 tokens. Whether the profile's room alone would hold on E15, whose prompts are three times as long. A rate of anything: three runs an arm. A comparison with the 27B (19 of 20 first attempts on E08): six of six is not a difference. **The estimate.** About 10 minutes were stated; the six runs took 731 seconds (12.2 minutes), inside the fence of 15, over the estimate by a fifth.

**Not a bar.** Fully right: three runs say nothing about a rate. **What it will NOT say.** Anything about E15 or the probe set; whether carrying the reasoning into the next step (D-215's part 2, not built) would help; a comparison with the 27B.

## gpt-oss-20b on the measurement arm (R-803 to R-810, `runs/r803`) — 2026-11-14 · **no run followed, the feasibility gate (four valid steps of four on the first call) is not met in either form: on the arm's settings (16,384 tokens, a cap of 4,096) 1 of 4 and, with reasoning "low", 2 of 4, five of eight calls reasoning to the cap without an answer; with more room (32,768 tokens, a cap of 8,192, reasoning "low") 3 of 4 in either sampling, and 4 of 4 when a reply that ran out is continued once with its own reasoning as content; the model loads at 32,768 tokens with one slot (13.8 of 16.3 GiB) and takes about 30 seconds a step**

**The question (the owner's, R-803).** "can you run that model also?" The record has the 27B arm at 21 of 24 on the probe set and an official 9B at 3 of 24 on the same harness (`pl-restart2`, `pl-9b`). Where does OpenAI's open 20B land on the same arm?

**The model.** `gpt-oss-20b`, `lmstudio-community/gpt-oss-20b-GGUF`, MXFP4, 12.1 GB (checked: R-803). Two things differ from every model measured here and are said before any call. *It reasons on every step:* its template has no switch for off and writes "[the owner's words, not published]" unless told another level; the arm's setting is thinking off. *Its file is larger than the 27B's 2-bit build* (12.1 against 9.8 GB), so whether it loads at 16,384 tokens beside the desktop is itself a result.

**Step 0, feasibility (R-236), before any run.** The model loaded by its exact key at the arm's profile (`lms load gpt-oss-20b -c 16384 --parallel 1 --gpu max`), the load read back (model, context, slots; the engine's log line beside LM Studio's list). Then four recorded step prompts of the arm (`pl-restart2-r1`, E15: steps 1, 4, 8, 12, with the action schema as the loop sends it and the loop's cap of 4,096 tokens) are sent twice each by a throwaway (`runs/r803/feasibility.py`): once with the arm's own setting (thinking off, as the client sends it for any model) and once with the reasoning level "low" stated. Counted per call: a step that the loop's reader and `validate` accept, the `finish_reason`, reasoning and answer tokens, seconds; an error of the server is recorded with its text. **Gate:** in at least one of the two settings all four calls give a valid step inside the cap. The setting of the runs is the one that passes; if both pass, the arm's own. If neither passes, no run follows and that is the result.

**Method of the runs (fixed now; they need the owner's go because they run longer than 15 minutes).** `pl-9b`'s: `uv run python -m bench.run --model gpt-oss-20b --label pl-oss-rN --set probe --hooks prove,minimap` three times on the arm's defaults (one restart, the profiles as the table has them), the load as in step 0, the first run watched alone. The time estimate is made from step 0's seconds per step and stated with the request for the go.

**Read against:** the 27B arm, 21 of 24 fully right (`pl-restart2`); the official 9B, 3 of 24 (`pl-9b`).

**Counted:** fully right per item (accepted, every hidden test green, no regression); each run's ending, steps, seconds; invalid steps; steps cut at the cap; reasoning tokens per step; regressions. Every item run that is not fully right is read from its store before a cause is named (D-083), as `pl-9b`'s were.

**Reading rule (no outcome adopts anything or changes which model the arm uses).** The count of 24 is set beside 21 and 3 with Fisher's exact test, two-sided; seconds per item beside the arm's. What follows is the owner's.

**What it will NOT say:** that gpt-oss-20b is better or worse at coding in general (one benchmark, one harness built and tuned on another model family, a different quantisation and a reasoning setting the arm does not have); anything about the model at a larger context or with its own tool format.

**Step 0, the feasibility calls (2026-11-14, 10:04:07 to 10:07:03; `runs/r803/feasibility.json` with every reply and its reasoning, `feasibility.txt` as printed).** *The load:* `gpt-oss-20b` by its exact key, read back from both sources: one instance, 16,384 tokens, one slot in LM Studio's list, and `n_slots = 1, n_ctx_slot = 16384` for that file in the engine's log; 14.1 of 16.3 GiB of the card in use with it (2.4 GiB were the desktop's). Unloaded after.

| recorded step | setting | valid step | ended | prompt + reply tokens | reasoning, answer (characters) | seconds |
|---|---|---|---|---|---|---|
| 1 | the arm's (thinking off) | no: no answer | length (the cap) | 7,326 + 4,096 | 16,434, 0 | 26.4 |
| 1 | reasoning "low" | no: no answer | length (the cap) | 7,326 + 4,096 | 16,080, 0 | 25.5 |
| 4 | the arm's | yes, `replace` | stop | 7,744 + 2,733 | 10,296, 811 | 17.9 |
| 4 | reasoning "low" | no: no answer | length (the cap) | 7,744 + 4,096 | 16,466, 0 | 25.4 |
| 8 | the arm's | no: no answer | length (the cap) | 8,694 + 4,096 | 15,813, 0 | 27.2 |
| 8 | reasoning "low" | yes, `replace` | stop | 8,694 + 1,571 | 4,840, 1,238 | 9.6 |
| 12 | the arm's | no: no answer | length (the cap) | 9,601 + 4,096 | 16,540, 0 | 28.7 |
| 12 | reasoning "low" | yes, `replace` | stop | 9,601 + 2,353 | 6,982, 1,391 | 15.3 |

**By the gate fixed before the calls:** all four in one setting were needed; the arm's gives 1 of 4, "low" 2 of 4. **No run follows, and that is the result on the arm's settings.**

**Read (the reasoning of every call that hit the cap).** The server took both requests without an error and returned the reasoning apart from the answer; with "low" it also counts reasoning tokens (4,031, 4,039, 1,144, 1,816). In the five calls without an answer the reasoning does the whole task: it walks through every file the change touches and then writes the new file out, code and all, inside the reasoning, and the cap ends it there (step 1's ends in the middle of a function of the tokenizer). The three valid steps are `replace` actions that the loop's own check accepts. Step 1 fails in both settings, and every run has to pass a first step.
*What the "low" level did:* fewer reasoning tokens in two of four calls and the cap in the other two; that LM Studio accepts the field for this model is in its release notes, which values the arm's "none" maps to is not, and the two settings differ by one sample each. So this says that neither setting gets four steps inside 4,096 tokens, not which of the two is better.

**What it shows.** This is the case the harness was started for: a model that reasons until the reply's room is gone and returns nothing. The arm's step cap of 4,096 tokens in a 16,384-token context was set for a model that answers at once; this one needs room for its reasoning on every step, and at 16,384 with prompts of 7,300 to 9,600 tokens there are at most about 6,700 tokens of room, less than its reasoning took where it ran on.

**What it does NOT say.** That gpt-oss-20b cannot do these items: no item was run. That a larger context and cap would be enough: not tried; whether the model loads at 32,768 tokens on this card is not known either.

**Step 0b, a second feasibility step with more room (R-806, R-808; fixed before any call).** *The load:* `lms load gpt-oss-20b -c 32768 --parallel 1 --gpu max`, read back on 2026-11-14 at 10:18: one instance, 32,768 tokens and one slot in LM Studio's list and in the engine's log, 13.8 of 16.3 GiB of the card in use. *The calls* (`runs/r803/feasibility2.py`, a throwaway): the same four recorded step prompts with the action schema, reasoning "low" stated, a cap of 8,192 tokens, in two settings: the loop's temperature (0.3), and the sampling of OpenAI's model card as the owner uses it (temperature 1.0, top_p 1.0). **Gate, unchanged:** four valid steps of four in one setting, on the first call. *Beside the gate, for the owner's decision only:* a call that returns no answer gets one follow-up in which its own reasoning goes back as the assistant's content and the user says "continue" (his finding on this model over LM Studio's API). A server error is recorded with its text and not retried. **If the gate is met,** the set's method above is run at this profile on his go, with the time estimate from these calls; **if not,** no run follows, and what the follow-ups show goes into the draft of the variant he asked for (R-807).

**Step 0b, the calls (2026-11-14, 10:26:43 to 10:30:41; `runs/r803/feasibility2.json` with every reply and its reasoning, `feasibility2.txt` as printed; the model unloaded after).** No server error in ten calls.

| recorded step | setting | valid step, first call | ended | reply tokens (reasoning) | seconds | after one "continue" |
|---|---|---|---|---|---|---|
| 1 | the loop's temperature | yes, `replace` | stop | 4,476 (4,280) | 24.2 | |
| 1 | the card's sampling | no: no answer | length (the cap) | 8,192 (8,125) | 43.3 | a valid `replace` in 10.5 s |
| 4 | the loop's temperature | yes, `replace` | stop | 2,694 (1,625) | 14.8 | |
| 4 | the card's sampling | yes, `replace` | stop | 3,468 (3,328) | 18.1 | |
| 8 | the loop's temperature | no: no answer | length (the cap) | 8,192 (7,505) | 44.7 | a valid `replace` in 7.4 s |
| 8 | the card's sampling | yes, `replace` | stop | 2,725 (2,337) | 14.3 | |
| 12 | the loop's temperature | yes, `replace` | stop | 5,498 (4,789) | 30.1 | |
| 12 | the card's sampling | yes, `replace` | stop | 5,688 (4,906) | 30.3 | |

**By the gate fixed before the calls:** 3 of 4 in each setting on the first call; four of four were needed. **No run follows.** With 16,384 tokens and a cap of 4,096 it was 1 and 2 of 4.

**Read.**
- *More room is most of it.* Four of the six valid first calls used more than 4,096 tokens (4,476, 5,498, 5,688 and, with the reasoning alone at 3,328, one near it): they would have been cut at the arm's cap. The reasoning runs 1,600 to 8,100 tokens a step.
- *The two calls without an answer are the same thing as before, later:* 30,000 and 33,000 characters of reasoning that end in the middle of a thought, one of them while it doubts whether the files it was shown are real ("Could it be that these files are symlinks or empty…").
- *The owner's "continue" got both back.* With the reasoning as the assistant's content and one line from the user, each gave a valid `replace` in 7 to 11 seconds: step 1's adds the two fields to the node, the edit the 27B's runs open with; step 8's changes three methods of `sheet/sheet.py` in line with what its reasoning had been working on. Two of two; the follow-up's own answer was not cut.
- *The two samplings are not separated:* three of four each, the misses on different steps.
- *The pace:* 27.5 seconds a first call, 29.7 with the follow-ups counted.

**What it shows.** At 32,768 tokens with a cap of 8,192, gpt-oss gives a step the loop can use in three calls of four, and in four of four when a reply that ran out is continued once with its own reasoning. That is the owner's setup on another program, reproduced here on the loop's own prompts. It is a probe on recorded prompts of another model's run: what gpt-oss does over a run, where each step starts without the reasoning of the one before, no call here shows.

**For a set, if one is wanted:** at about 30 seconds a step a probe set of eight items is about 70 minutes and three sets about three and a half hours on the card.


## E13 again with the widening on a refused write (D-212, R-791, R-792, R-793, `pl-wide27-e13-r1..5`) — 2026-11-14 · **3 of 5 fully right (0 of 5 without the widening; a direction by the rule, p = 0.17); the mechanism did its part in five of five: the second slice was refused the write, attempted once more with `sheet/tokens.py`, and made exactly one edit there, the `&` entry, in every run; the two losses are the second slice's own work, out of its 22 steps on the evaluator with an earlier item's rule still red, and the three wins ended at step 19, 21 and 22 of 22; 33.4 steps and 208 s a run over both attempts; the first watch run was not a run: the load command picked another of five installed builds, failed, and the server loaded the model at 8,192 tokens by itself**

**The question (R-791).** On its committed plan E13 was lost five times of five the same way: the second slice needed one line in the first slice's file, was refused the write and handed the task back (`pl-chain27-e13`). D-212 lets code open that file on a second attempt. Does the second slice then finish, and what does it do with the access?

**Method (fixed before any call).** The plan file is the committed one, `bench/spreadsheet/splits/E13-plan.toml` (`80af2e6`), unchanged; no planner call. LM Studio's 16k load (`uv run lc model up fast-16k`), then `pl-chain27-e13`'s command with the label changed and the restart on without thinking: `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --base-url http://127.0.0.1:1234/v1 --label pl-wide27-e13-rN --item E13-plan --hooks prove,minimap --no-profiles --restarts 1 --escalation same --budget 10 --context 16384 --max-output 4096`, five times. Two differences to `pl-chain27-e13`: the code has D-212's widening, and `--restarts 1 --escalation same` (there: `--restarts 0`). The first run is watched alone: its second slice's first attempt must be refused the write, and its second attempt must have `sheet/tokens.py` among the files it may change, before the other four start. No run is started once 14 minutes of the set have passed; fewer than five runs is then the result. The model is unloaded after.

**Read against:** `pl-chain27-e13` (0 of 5; the second slice handed back at step 5 to 13); the 27B on E13 as one task, first attempts 4 of 6 in 12 to 34 steps and 88 to 277 s.

**Counted.** E13 fully right (accepted, hidden tests all green, no regression). The second slice per run: the first attempt's ending and steps and the step of the refused write; whether a widened attempt followed and with which file; the second attempt's ending and steps. **What the access was used for:** the lines of `sheet/tokens.py` that differ between the first slice's accepted file and the end of the run (the `&` entry alone, or more), and whether the first slice's goals test is green at the end. Steps and seconds per run over both attempts. Every slice that is not accepted at its last attempt, and every run accepted and not fully right, is read step by step with the prompt it saw before a cause is named (D-083).

**Reading rule (five runs; no outcome adopts anything or changes a default).**
- *The mechanism:* every run whose second slice is refused the write and not handed on gets one widened attempt. A run where it does not is a fault of the build, whatever the counts.
- *The rate:* 4 or 5 of 5 fully right: recorded as the widening carrying E13's class on this plan (against 0 of 5: 4 is p = 0.048, 5 is p = 0.008). 0 or 1 of 5: recorded as not carrying it, each loss classed by what failed (the widened attempt's own work, the first slice's goals broken with the new access, something else). 2 or 3 of 5: a direction (3 is p = 0.17).
- *The cost:* steps and seconds over both attempts beside the 27B as one task; stated, not judged.
- What follows (a default, the other items, the files-call sentence) is the owner's.

**What it will NOT say:** that the widening is safe on any item (one item; its guard is the first slice's goals test, and what a wider access breaks beyond that test only E13's hidden tests show here); that the class is common (with the planner's files E13 is the only item of twenty that has it); that the plan is good (its second brief prescribes the build and holds one sentence the wrong way round).

**Before the run.** D-211's wording was reverted and D-212 built, merged and verified (R-795: suite 541 passed, break checks 585 passed and none failed; the reader of refused writes tried on the five recorded E13 runs, where it finds `sheet/tokens.py` each time, and on two recorded E15 runs, where the refused `sheet/refs.py` widens nothing).

**A watch run that was not one, set aside (`pl-wide27-e13-r1-badload`).** `uv run lc model up fast-16k` loads by the key `qwen3.8-27b`. Five installed models match that key; LM Studio took "the first one", and its load failed ("failed to allocate compute pp buffers"). The command's output was cut to its last line by my own pipe, so I did not see it. The first request then made LM Studio load `qwen3.8-27b@q2_k_xl` by itself with its defaults: 8,192 tokens of context and four slots. The first slice ran; the second slice's first prompt did not fit and the call came back "400 Bad Request" (`error` at step 1). Nothing of that run is counted. The model was then loaded by its exact key with the profile's own values (`lms load qwen3.8-27b@q2_k_xl -c 16384 --parallel 1 --gpu max --identifier locarness`) and read back before any run: `qwen3.8-27b@q2_k_xl`, 16,384, one slot. **This differs from the method's wording** (which names `lc model up fast-16k`) and gives the load that command gave on 2026-11-11.

**The run (2026-11-14, 09:20:05 to 09:37:42, 17 min 37 s for the five; `runs/logs/wide27-e13.log`; the model unloaded after).** The time guard did not fire (the last run started 13 min 49 s into the set). The watch run's check held: its second slice's first attempt was refused the write at step 6, and its entry says `widened: sheet/tokens.py, owner E13a`.

| run | E13 | second slice, first attempt | widened with | second slice, widened attempt | edits to `sheet/tokens.py` | hidden tests, regressions | steps over both attempts, seconds |
|---|---|---|---|---|---|---|---|
| r1 | fully right | refused at step 6, `to_plan` at 7 | `sheet/tokens.py` | accepted at 21 of 22 | one: the `&` entry | 10/10, 0 | 31, 157 s |
| r2 | fully right | refused at 6, `to_plan` at 8 | `sheet/tokens.py` | accepted at 22 of 22 | one: the `&` entry | 10/10, 0 | 33, 188 s |
| r3 | budget, stopped at E13b | refused at 4, `to_plan` at 6 | `sheet/tokens.py` | budget at 22, files given back | one: the `&` entry | 0/10, 0 | 31, 199 s |
| r4 | budget, stopped at E13b | refused at 4, 6 and 11, `to_plan` at 13 | `sheet/tokens.py` | budget at 22, files given back | one: the `&` entry | 0/10, 0 | 38, 270 s |
| r5 | fully right | refused at 4, 10, 11, 12, `blocked` at 12 | `sheet/tokens.py` | accepted at 19 of 22 | one: the `&` entry | 10/10, 0 | 34, 227 s |

The first slice was accepted in 3 steps in all five. No invalid step. r5 shows the two causes of a restart meeting: its first attempt ended `blocked` (it sent the refused write again three times), and one further attempt followed, widened, not two.

**Read (both lost widened attempts step by step; each run's edits to the first slice's file; the test results of every widened attempt).**
- *What the access was used for.* In all five the widened attempt writes to `sheet/tokens.py` once, at step 4 or 5, right after the first test run names the character: `"&": "OP"` goes into the table of single-character operators. Nothing else in the file is touched, and the first slice's goals test is green in every later test run.
- *The two losses are the second slice's own work, at the edge of its budget.* After the tokenizer line each run does what the brief prescribes: the node, the parser's new level, and the evaluator's `_check`, `_arith` and `_compare`. Taking the text check out of `_check`, as the brief says, turns an earlier item's rule red (E07: text in arithmetic is `#VALUE!`), and each run has to win it back. The three accepted runs are green at step 18, 21 and 18 of 22. r3 is at its 22nd step with two of its own goals and E07's rule red after a fix that overshot; r4 is still on E07's rule after nine reads in 22 steps. The same course, two or three steps longer.
- *The harness:* both lost runs gave the second slice's files back, the widened tokenizer line included; the first slice's stayed.

**By the reading rule fixed before the runs.** *The mechanism:* five of five refused second slices got one widened attempt: **as built.** *The rate:* 3 of 5 fully right against 0 of 5: **a direction** (p = 0.17). *The cost:* 33.4 steps and 208 s a run over both attempts; the 27B on E13 as one task: first attempts 4 of 6 in 12 to 34 steps and 88 to 277 s.

**What it shows beside the rule.**
- *The class is carried by code:* no run ends on the refused file any more, and the wider access was used for the one line it was opened for.
- *What is left on E13 is the size of the second slice against its budget:* six goals, a brief that prescribes a route through the evaluator which breaks an earlier rule on the way, and 22 steps, of which every run used at least 19.
- *The first attempt is spent each time* (6 to 13 steps, 31 to 72 s) to learn which file is missing.

**What it does NOT say.** That the widening is safe on any item: one item, one line each time. That 3 of 5 is the pairing's rate on E13: the losses sit at the step budget, which is the split's arithmetic (10 plus 2 a goal), not a measured choice. That the cut helps on E13: as one task the 27B is at 4 of 6 in fewer steps.

**Limits and slips.** The bad load above: found only because the second slice failed at once; a run whose prompts all fit in 8,192 tokens would have been measured on the wrong load without a sign. The set took 17.6 minutes against the 10 estimated, with the invalid run and the reload about 20 on the card. `lc model up` is not what loaded the model in the counted runs.

## The brief prompt without "how": E15 and E16 planned again, the 27B codes (D-211, R-786, R-787, `pl-what-e15`, `pl-what-e16`, `pl-what27-e15-r1..5`, `pl-what27-e16-r1..4`) — 2026-11-11 · **the prompt is followed in one half: no brief types code or a pattern any more, and all five slices still say how in words; E16's third slice is told the text route again, with a reason that is false, and all four runs took it (the tree: 0 of 4, as before); E15's first slice was accepted in 5 of 5 runs in 3 to 5 steps, so by the rule the dictated lines were not needed for the rate, but in two runs the coder's own pattern is wrong for a multi-letter column and passes the slice's test: E15 fully right 2 of 5 (4 of 5 with the dictated lines, p = 0.52); E16 3 of 4 (4 of 5 before), the fifth run not started by the time guard after a six-minute hang in the watch run's first slice, which followed its brief's "leave it unconsumed"**

**The question (R-786).** A brief's "how" is followed: E15's dictated two lines were copied in ten of ten runs and got the first slice done in 3 to 5 steps; E16's prescribed route was kept in nine of ten runs and is where the MoE lost. D-211 changes the prompt so that a brief says what must be true and what must stay, not how. What does a planner told so write, what does E15's first slice cost without its dictated lines, and what does E16's third slice do without its route sentence?

**Method (fixed before any call).**
- *The planner, one load* (FreeToken as today, `--moe-cache-size 3000 --num-tokens 65536`), the prompt as D-211's build has it:
  E15 as `pl-plan-think-e15` was made (thinking, code's own files): `uv run python -m spikes.plan_brief --item E15 --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-what-e15 --thinking --max-tokens 8192 --name E15-plan-what`;
  E16 as `pl-chain-e16` was made: the same with `--item E16 --label pl-what-e16 --name-files --name E16-plan-what`.
  At most two planner runs per item, the second only when the first writes no file; an item without a file after two has no coder runs, and that is its result. The server is stopped before the coder's load.
- *The briefs are read before the coder runs,* each slice's against one question with the sentence quoted: **does it say how**, that is, a line, pattern or expression to type, or an approach (which helper to use, text or parsed structure, a method to add in a named place)? By this question the three briefs on record that mattered say how: E15a's (`E15-plan-think.toml`: the two patterns), E16c's (`E16-plan.toml`: the text route and `parse_ref`), E13b's (`E13-plan.toml`: the build step by step). Also read: anything false; whether E15a's brief still says why the pattern alone does not reach the place where the token is made.
- *The plan files run as written,* committed, not edited.
- *The coder* (LM Studio's 16k load): `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --base-url http://127.0.0.1:1234/v1 --label pl-what27-e15-rN --item E15-plan-what --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096`, five times, then the same for E16 (`pl-what27-e16-rN`, `E16-plan-what`). Each item's first run is watched alone (its step-1 prompt carries the new brief). No run is started once 22 minutes of the coder set have passed; fewer runs is then the result. The model is unloaded after.

**Read against.** E15: `pl-splitplanthink-e15` (the 27B on the brief that dictated: 5 of 5 accepted, 4 of 5 fully right, the first slice in 3, 3, 3, 5, 3 steps, never lost; 15.6 steps, 72 s) and `pl-splitplan-e15` (the brief that said neither why nor how: [the owner's words, not published] in 4 of 5). E16: `pl-chain27-e16` (4 of 5 fully right; the third slice on the text route in 5 of 5; 24.0 steps, 155 s).
**Known differences besides the prompt.** Each plan is one new planner sample, and the same prompt has not repeated on this server. For E15 two more: `bench.split` now decides the handoff by code (D-206: a first slice that ends red stops the run) and a slice is shown a shorter proof file (R-769). For E16 the code is `pl-chain27-e16`'s but for the prompt.

**Counted.** Per slice: the brief says how, yes or no, with the sentence. E15: the first slice's ending and steps per run and its landed edit; fully right. E16: the third slice's route by the rule of `pl-chain27-e16` (tree or text, the first edit and the end), its ending and steps; fully right. Both: steps and seconds, invalid steps, refused writes. Every slice not accepted is read step by step before a cause is named (D-083).

**Reading rule (no outcome adopts anything; whether D-211 stays is the owner's).**
- *The planner:* no slice of five whose brief says how: the prompt is followed. Any that does: recorded with its sentence; its coder runs still go.
- *The cost, E15's first slice:* lost in 0 or 1 of 5 runs: the dictated lines were not needed for the rate, the steps are set beside 3 to 5. Lost in 3 or more of 5: recorded as the cost D-211 named (against none lost of 5: 3 is p = 0.17, 4 is p = 0.048, 5 is p = 0.008). 2 of 5: a direction.
- *The gain, E16's third slice:* first edits that walk the tree, of five, beside none of five before (3 is p = 0.17, 4 is p = 0.048, 5 is p = 0.008); fully right beside 4 of 5, where no count can separate upward.

**What it will NOT say:** that the prompt made a difference rather than the planner's sample (one plan per item per prompt); anything about the MoE as the coder, where E16's route cost the most; that "how" is absent from a brief because none of five says it.

**Before the run.** D-211's build was merged and verified (R-788: suite 529 passed, break checks 556 passed and none failed). The planner script now refuses to overwrite a split file, so the two plans were written under new names.

**The planner (2026-11-11; FreeToken up 20:02:01, ready 20:07:46 after a slow load with 2.05 GiB free; the calls 20:07:46 to 20:11:35; no lowered `max_tokens`; the server stopped by its pid; `runs/logs/what-planner.txt`).** One run per item, no refusal, nothing cut. E16's files call gave the same answer as twice before. The plans, committed as written (`3a120c4`), each slice read against the question fixed before:

| slice | says how? | the sentence |
|---|---|---|
| E15a | yes, an approach; no pattern typed | "The word pattern must accept `$` characters, but the reference pattern must strictly match only plain references or the three absolute forms" |
| E15b | yes, a place and a step | "update the `REF` handling at lines 107 and 110 to extract `col_abs` and `row_abs` from `tok.text`" |
| E16a | yes, an approach | "leave it unconsumed so the existing logic raises `SheetSyntaxError` as before" |
| E16b | yes, a place | "extend the primary expression handler to recognize the `ERROR` token" |
| E16c | yes, the route, with a false reason | "this slice must transform the raw formula text before parsing. Reference shifting depends on the source and destination positions, which cannot be determined from the parsed syntax tree alone" (the reference does it from the tree and the offset) |

No brief holds a line of code or a pattern to type; E15a's still says why the word pattern is the place ("the tokenizer currently rejects `$` at the word level"). E15b's request is a list of points, not sentences.

**The coder (LM Studio's 16k load; 20:12:38 to 20:35:37; `runs/logs/what27.log`; the model unloaded after).** Both watch runs' checks held (the new brief in the step-1 prompt).

| run | result | first slice | last slice | hidden tests, regressions | steps, seconds |
|---|---|---|---|---|---|
| E15 r1 | accepted, not fully right | accepted at 5 | accepted at 11 | 9/10, 0 | 16, 76 s |
| E15 r2 | fully right | accepted at 3 | accepted at 9 | 10/10, 0 | 12, 63 s |
| E15 r3 | accepted, not fully right | accepted at 4 | accepted at 7 | 9/10, 0 | 11, 54 s |
| E15 r4 | blocked, stopped at E15b | accepted at 3 | blocked at 9, files given back | 3/10, 0 | 12, 45 s |
| E15 r5 | fully right | accepted at 3 | accepted at 6 | 10/10, 0 | 9, 49 s |
| E16 r1 | blocked, stopped at E16c | accepted at 10, 374 s | blocked at 18, files given back | 3/9, 0 | 35, 570 s |
| E16 r2 | fully right | accepted at 4 | accepted at 14 | 9/9, 0 | 25, 156 s |
| E16 r3 | fully right | accepted at 4 | accepted at 18 | 9/9, 0 | 29, 189 s |
| E16 r4 | fully right | accepted at 4 | accepted at 6 | 9/9, 0 | 17, 103 s |
| E16 r5 | not started: the time guard (22 minutes of the coder set) | | | | |

**Read (every run not fully right step by step; the landed tokenizer patterns of all five E15 runs; the route of every E16 third slice from its code).**
- *E15's first slice without the dictated lines.* Accepted five times, in 5, 3, 4, 3, 3 steps. The coder now writes its own word pattern. r2, r4 and r5 wrote `[A-Za-z$][A-Za-z0-9$]*`; r1 and r3 wrote `[$]?[A-Za-z][$]?[A-Za-z0-9]*`, which stops after one column letter when a `$` follows later, so `$AA$10` is read as the unknown name `$AA`. The slice's hand-written test has no multi-letter column and is green; the hidden test `test_multi_letter_column` is red in both. With the dictated lines the pattern was right in five of five.
- *E15 r4.* The second slice makes its two edits, then reads `sheet/parser.py` and `sheet/ast.py` six times without running a test, and the repeat guard ends it at step 9.
- *E16's third slice.* All four runs build the copy on the formula text (patterns in the final code of r2, r3 and r4, no test of node types; r1's edits the same). r1: two edits refused by the edit check (a string that would not parse), one test run red on a `$`, then nine reads in a row, and the repeat guard ends it at step 18.
- *E16 r1's first slice, six minutes.* The brief says to leave a `#` that is not `#REF!` "unconsumed so the existing logic raises". The coder's check leaves it unconsumed inside the loop, the tokenizer never advances, and the three test commands each run into the 120 s limit (step 2: exit 124). It finds the loop at step 8 and is accepted at step 10. This is what made the set reach its time guard.

**By the reading rule fixed before the runs.**
- *The planner:* five of five slices say how. **The prompt is not followed** on "no choice of approach"; on "no code, no patterns or expressions to type" it is (none of five).
- *The cost, E15's first slice:* lost in 0 of 5 runs: **by the rule the dictated lines were not needed for the rate.** The rule looked at the slice's acceptance. The cost is one step further on: two of five accepted first slices hold a pattern that is wrong on a case their test does not ask (against none of five with the dictated lines, p = 0.44), and E15 is fully right in 2 of 5 against 4 of 5 (p = 0.52).
- *The gain, E16's third slice:* first edits that walk the tree: 0 of 4, beside 0 of 5 before. **No gain:** the brief prescribes the text route again. Fully right 3 of 4 beside 4 of 5.

**What it shows beside the rule.**
- *The wording took away the part of "how" that was right and checkable, and left the part that is neither.* A typed pattern can be read and tried; a route in a sentence cannot, and this one came with a false reason.
- *A brief's "how" in words costs too:* "leave it unconsumed" was followed into a loop that never ends.
- *The criterion looked at the wrong place for the cost.* I fixed "[the owner's words, not published]" as the cost; the dictated lines' worth was the correctness of what is accepted, which only the hidden tests show.

**What it does NOT say.** That D-211's prompt makes E15 worse: one plan per prompt, 2 of 5 against 4 of 5 is p = 0.52, and r4's loss is a stall of the coder in the other slice. That a planner cannot be kept from prescribing a route: one wording, one sample per item. That the text route loses: the 27B is at 7 of 9 on it over both E16 sets.

**Limits and slips.** Nine coder runs, not ten. With the loads the card was held for about 33 minutes (approved: 25 to 30). FreeToken's load took nearly six minutes and ended with 2.05 GiB free where today's other loads had 3.0 to 3.4; nothing was lowered, the cause is not looked into.

## A third item through the chain: E13, the MoE plans and the 27B codes (D-203, D-207, D-208, D-205, D-206, D-209, R-782, R-783, `pl-chain-e13`, `pl-chain27-e13-r1..5`) — 2026-11-11 · **0 of 5 fully right, and all five the same way, the one named before the run: the first slice is accepted in 3 or 4 steps on its one goal (string literals) with a tokenizer that does not know `&`; the second slice meets `unexpected character '&'`, is refused the write to `sheet/tokens.py` once or twice, and hands the task back to planning with that exact reason at step 5 to 13; by the rule the chain does not carry E13 as built, and the piece that failed first is the cut with its files: `&` as a token is asked of no slice; both offline checks had passed E13, because each gives the first slice the reference's whole file**

**The question (R-782).** The pairing that did best today is the MoE planning with thinking and the 27B coding: 4 of 5 fully right on E15 (`pl-splitplanthink-e15`) and on E16 (`pl-chain27-e16`). Both items were known before their runs to be ones the chain could carry. Does the same pairing carry a third item, with nothing written by hand?

**The item (R-783).** E13 (string literals and `&`): seven goals; the reference changes `sheet/ast.py`, `evaluate.py`, `parser.py`, `tokens.py`. Code cuts it into two slices: E13a `tokens.py` (one goal: the STRING token) and E13b `ast.py`, `calc.py`, `parser.py` (six goals); code's roots miss `evaluate.py`, and in `pl-name-files` the planner added it. Checked offline before the run (`bench.goals_check`): the first slice's goals test is red on the start state; with `evaluate.py` in E13b both slices' goals tests are green once each slice's files are at the reference. **Chosen as** the one such item on which the 27B as one task is not at 6 of 6 on the two latest sets: first attempts 4 of 6 (`pl-restart` r1 out of steps at 34, r3 lost at its first attempt; the four right in 12 to 24 steps and 88 to 186 s).
**Named before the run as the place the chain may break:** the `&` operator has to become a token, the tokenizer is E13a's file, and E13a's one goal asks for string literals only. A first slice accepted on its goal can hand on a tokenizer without `&`, which E13b needs and may not change. That is D-209's own limit; whether the planner's brief for E13a asks for `&` is read before the coder runs and counted.

**Method (fixed before any call).**
- *The planner, one load:* FreeToken as today (`ft serve … --moe-cache-size 3000 --num-tokens 65536`), then `uv run python -m spikes.plan_brief --item E13 --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-chain-e13 --name-files --thinking --max-tokens 8192`. At most two planner runs, the second (`pl-chain-e13-b`) only when the first writes no file; no file after two: no coder run, and that is the result. The server is stopped before the coder's load.
- *The plan file runs as written:* `bench/spreadsheet/splits/E13-plan.toml` is read (what each brief says, anything false, a prescribed route, whether E13a's brief names `&`, the final roots against the reference's four files), committed, and not edited by hand.
- *The coder, five runs:* LM Studio's 16k load (`uv run lc model up fast-16k`), then `pl-chain27-e16`'s command with the label and the split file changed: `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --base-url http://127.0.0.1:1234/v1 --label pl-chain27-e13-rN --item E13-plan --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096`; thinking off, the constrained JSON step, restarts off; a slice's budget is 10 plus 2 per goal. The first run is watched alone: its step-1 prompt must carry the slice's brief and the goals test before the other four start. No run is started once 16 minutes of the coder set have passed; fewer than five runs is then the result. The model is unloaded after.

**Read against:** the 27B on E13 as one task, first attempts 4 of 6 (above); the same pairing on E15 and E16, 4 of 5 each.

**Counted.** The planner: calls, seconds, refusals, a reply cut at a cap; the final roots against the reference's four files and against `pl-name-files`' answer for E13. Each coder run: E13 fully right (accepted, hidden tests all green, no regression); each slice's ending, steps, seconds, whether it was handed on; invalid steps; writes refused by the write roots, with the file. **D-209's limit, counted apart:** whether E13a's accepted tokenizer makes `&` a token; a run in which E13b fails on `&` with `sheet/tokens.py` outside its roots (a refused write to it, or a red test naming the character). Every slice that is not accepted, and every run accepted and not fully right, is read step by step with the prompt it saw before a cause is named (D-083).

**Reading rule (five runs; no outcome adopts anything, changes a default or changes which model plans or codes).**
- *The files:* the final roots contain the reference's four files, or they do not; counted, not a gate.
- *The rate:* 4 or 5 of 5 fully right: recorded as the pairing carrying a third item. 0 or 1 of 5: recorded as the chain not carrying E13 as built, each loss classed by the first piece that failed (the files, a brief, the acceptance from goals, the handoff, the coder's own work). 2 or 3 of 5: a direction only.
- *Beside the 27B as one task,* 4 of 6: no count of five separates (5 of 5 is p = 0.45, 0 of 5 p = 0.061); stated, not judged.
- What follows is the owner's.

**What it will NOT say:** that the chain carries any item (three then, all from one package, each chosen knowing its files were covered); that the cut helps the 27B (on E16 it did not, and here no count can separate); that the pairing is better than the MoE alone on this item (the MoE does not code it here).

**The run (2026-11-11).** *The planner* (`runs/logs/chain-e13-planner.txt`; FreeToken up 19:03:55, ready 19:07:42 after a slow load beside a test run, 65,536 KV tokens, 3.17 GiB free, no lowered `max_tokens`; the calls 19:07:45 to 19:09:16; the server stopped by its pid at 19:09:20): one run, three calls, no refusal, nothing cut. The files call gave `pl-name-files`' answer for E13 again (`tokens.py`; `ast.py`, `parser.py`, `evaluate.py`), code kept its `calc.py`, so the final roots hold the reference's four files with one unneeded. *The plan as read before the coder ran* (`E13-plan.toml`, committed as written, `80af2e6`): **E13a's brief asks for string literals only and says that "the next slice, E13b, will … implement the & concatenation operator"; `&` as a token is in neither brief.** E13b's request runs to about 150 words against the prompt's 120 and prescribes the build step by step (a `concat` method between `comparison` and `expr`, what `_check`, `_arith` and `_compare` do); one sentence in it is the wrong way round ("binds tighter than `+ -` but looser than comparisons"), the structure it then prescribes is the right one.
*The coder* (LM Studio's 16k load, one instance; 19:14:34 to 19:19:55, 5 min 21 s for the five, the guard did not fire; `runs/logs/chain27-e13.log`; the model unloaded after). The watch run's check held: its step-1 prompt carries the brief and `tests/test_e13a_goals.py`.

| run | E13 | E13a (budget 12) | E13b (budget 22) | writes to `sheet/tokens.py` refused in E13b | hidden tests, regressions | steps, seconds |
|---|---|---|---|---|---|---|
| r1 | handed back, stopped at E13b | accepted at 3, 16 s | `to_plan` at 10, files given back | steps 4 and 9 | 0/10, 0 | 13, 73 s |
| r2 | handed back, stopped at E13b | accepted at 4, 22 s | `to_plan` at 13, files given back | steps 5 and 10 | 0/10, 0 | 17, 85 s |
| r3 | handed back, stopped at E13b | accepted at 3, 14 s | `to_plan` at 8, files given back | step 6 | 0/10, 0 | 11, 52 s |
| r4 | handed back, stopped at E13b | accepted at 3, 15 s | `to_plan` at 7, files given back | step 5 | 0/10, 0 | 10, 51 s |
| r5 | handed back, stopped at E13b | accepted at 4, 17 s | `to_plan` at 5, files given back | step 4 | 0/10, 0 | 9, 47 s |

No invalid step in any run.

**Read (r1's second slice step by step; the other four by their refused writes, their `&` errors and their reason for handing back, all from the stores).**
- *E13a does what it is asked and no more.* In all five the accepted tokenizer makes STRING tokens and has no `&` (read in each run's `sheet/tokens.py` after the slice). Its goal and its brief ask for nothing else, and its goals test is green.
- *E13b cannot finish and says so.* Each run writes the node and the parser's part, the tests answer `unexpected character '&' at position 3 at sheet/tokens.py`, and the next step tries to add `&` to the tokenizer's table. The write roots refuse it ("only files under sheet/ast.py, sheet/calc.py, sheet/evaluate.py, sheet/parser.py may be changed, not 'sheet/tokens.py'"). In r1 the model then tells itself that the first slice had added it, finds out by the next test run that it had not, is refused again and hands back: "The tokenizer (sheet/tokens.py) does not include '&' in its _SINGLE character map … I can only modify ast.py, calc.py, evaluate.py, and parser.py." All five reasons name the file and the character.
- *The harness did what it was built for:* the refusal, the handing back, the files of the second slice given back (D-206), the first slice's kept.

**By the reading rule fixed before the runs.** *The files:* the final roots contain the reference's four files. *The rate:* 0 of 5: **recorded as the chain not carrying E13 as built.** The first piece that failed, the same in all five: **the cut with its files.** *D-209's limit:* 5 of 5 runs in which a slice accepted on its goals handed on a file that the next slice needed changed and was not allowed to change. *Beside the 27B as one task,* 4 of 6: p = 0.061, stated, not judged.

**What it shows beside the rule.**
- *"The files are covered" was the wrong question.* The reach score (D-207, `pl-name-files`) asks whether the slices' roots together hold every file the reference changes. They do here. What a run needs is that each slice can make its own goals true with its own files after what the earlier slices were asked to do. `sheet/tokens.py` is needed by both slices, belongs to the first, and the first is asked for half of what the reference does to it.
- *The slice-by-slice check has the same blind spot* (D-209, R-769): it puts the reference's whole `tokens.py` in place for the first slice, `&` included, so the second slice's goals test is green offline. A coder does only what its goal and brief ask.
- *The planner saw both slices and put `&` in the second one's words,* whose files cannot hold it. Nothing compares what a brief promises a later slice with the files that slice has.
- *The handing back is exact and unused.* Five of five reasons name the file and the missing piece in the model's own words; nothing reads them (PLAN-10 is not built).

**What it does NOT say.** That the pairing cannot code E13: it never got to try the whole second slice with a tokenizer that knows `&`. That E15 and E16 were luck: there no file is needed by two slices in this way (E16's tokenizer part is all in its first slice's goal). How many of the twenty items have the class: not counted; E13 is the first one looked at for it.

**Limits.** The item was picked knowing the place it might break, so 0 of 5 is not a rate of the chain. The planner's load took nearly four minutes because the test suite ran beside it.

## E16 as one task again, on the tolerant reader (D-210, D-201, R-775, R-776, `pl-ft2-e16-r1..3`) — 2026-11-11 · **the steps are read now: 3 of 84 unread against 86 of 99 (p < 0.0001), recorded by the rule as the reader taking the class on fresh replies; seven steps were read through a tolerance (T1 four times, T2 three, T3 never), all seven took exactly what the reply holds and all seven edits landed, two of them the first step that in `pl-ft-e16` started a forty-step repeat; after that the model wrote the strict form (74 of 84); the coding, now visible: 0 of 3, every run ended by the repeat guard at 20, 33 and 31 steps with 3, 5 and 5 of 9 hidden tests green, re-sending edits it had already made; unprompted, two of the three runs walk the syntax tree for the copy, one works on the text**

**The question (R-775).** `pl-ft-e16` did not measure the MoE on E16 as one task: 86 of its 99 steps were replies the loop could not read, 85 of them one slip (blocks without their opening marker). D-210's reader would have read 112 of the 126 unread replies on record, counted offline. Two things an offline count cannot show: whether steps read this way land, and what the model does once they do.

**Method (fixed before any call).** The server as for `pl-chain-e16` (`ft serve … --moe-cache-size 3000 --num-tokens 65536`, the load read for its KV tokens and a lowered `max_tokens`), then `pl-ft-e16`'s command with only the label changed: `uv run python -m bench.run --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-ft2-e16-rN --items E16 --hooks prove,minimap --no-profiles --restarts 0 --context 16384 --max-output 4096 --cfg reply_form=template --cfg repair_turns=1`, three times; thinking off; budget 40 steps. The one difference to `pl-ft-e16` is the reader (D-210, merged before the run). No run is started once 10 minutes of the set have passed; the server is stopped after.

**Counted.** Per run and in all: steps; steps not read, by class (the classes of D-210's table); **steps read through a tolerance** (a step the loop read whose reply the reader before D-210 does not read, recomputed offline from the stored replies), by rule; of those, what the action answered (an edit that landed, an edit refused with its reason, a read, a test run); replies in which an argument's label occurs twice (the place where T2 or T3 could cut a block short), each read against its raw text. Then the coding: E16 fully right (accepted, hidden 9/9, no regression), each run's ending, steps and seconds. Every run that is not fully right is read step by step with the prompt it saw before a cause is named (D-083).

**Read against:** `pl-ft-e16` (86 of 99 steps unread; 0 of 3); the MoE on its own plan for E16 (`pl-chain-e16`: 2 of 5 fully right, 9 of 144 steps unread); the 27B on E16 as one task, 4 of 6 first attempts.

**Reading rule (three runs; no outcome adopts anything or changes a default).**
- *The reader:* the share of unread steps against 86 of 99 by Fisher's exact test, two-sided; fewer at p < 0.05 is recorded as the reader taking the class on fresh replies. A tolerant-read edit that lands something other than what the reply holds is recorded as a fault of the reader, whatever the counts.
- *The coding, stated only if the steps were read:* 3 of 3 fully right is set beside the chain's 2 of 5 (p = 0.20) and 0 of 3 beside it (p = 0.46); neither separates, both are directions. With the 27B's 4 of 6 it is stated, not judged.
- What follows (which model codes, whether E16 needs its cut) is the owner's.

**What it will NOT say:** that the reader is safe on any reply (three runs, one item, one model); that the cut helps or does not help the MoE on E16 (three against five); anything about the replies cut at the cap or broken off, which the reader leaves unread on purpose.

**Before the run.** D-210 was built, T1 narrowed (R-777), merged and verified (R-778, R-779): suite 524 passed, break checks 546 passed and none failed. Nothing in the method above changed.

**The run (2026-11-11; the load 18:44:28 to about 18:54:45: 65,536 KV tokens, 3.02 GiB free, no lowered `max_tokens`, no out-of-memory; the three runs 18:46:39 to 18:54:37, 7 min 58 s, so the guard did not fire; `runs/logs/ft2-e16.log`; the counts by `runs/r773/fresh_count.py`, a throwaway that reproduces `pl-ft-e16`'s 86 of 99 exactly; the server stopped after).**

| run | ending | steps | unread | read in the strict form | read through a tolerance | hidden tests, regressions | seconds |
|---|---|---|---|---|---|---|---|
| `pl-ft2-e16-r1` | blocked (repeat guard) | 20 | 0 | 17 | 3: T1 at steps 2 and 5, T2 at step 3 | 3/9, 0 | 71 |
| `pl-ft2-e16-r2` | blocked (repeat guard) | 33 | 2 (replies that broke off) | 30 | 1: T1 at step 1 | 5/9, 0 | 295 |
| `pl-ft2-e16-r3` | blocked (repeat guard) | 31 | 1 (`write_file` without its content) | 27 | 3: T1 at step 1, T2 at steps 3 and 7 | 5/9, 0 | 110 |

**The reader.**
- *Unread:* 3 of 84 steps, against 86 of 99 (Fisher's exact test, two-sided, p < 0.0001). The three are kinds the reader leaves unread on purpose or that no marker would mend.
- *The seven steps read through a tolerance,* each set beside its raw reply (`runs/r773/fresh_tolerant_steps.py`): in every one the arguments taken are exactly the lines between the label and the closer; all seven are `replace` steps and all seven landed. No reply has a doubled argument label. T3 was not needed once.
- *Where they sit.* In r2 and r3 the tolerant read is step 1, the same reply that opened `pl-ft-e16` (the `ErrorLit` node, `OLD:` without its opening marker). There it was shown back as "INVALID" without the reply and sent again forty times; here it landed and the run went on. After its early slips the model wrote the strict form: 74 of the 84 steps.
- *What that means for the earlier count.* The 86 of 99 were less the model's rate of slips than one slip repeated. The reader's worth on this item is not the seven steps it read but the repeat it prevented.

**The coding, 0 of 3, each run read step by step.**
- *r1.* It registers `#REF!` in the tokenizer's table of single characters (`_SINGLE.update({"#REF!": "ERROR"})`), which can never match five characters, writes the copy as a walk over the syntax tree, and from step 7 on re-sends its step-3 edit seven times; the text it wants to replace is no longer in the file because that edit landed. Ended at step 20.
- *r2.* The tokenizer is done properly at step 4; the copy works on the formula text (`_shift_raw`). Two tests stay red to the end (`Decimal('0') != Decimal('6')`: the copied formula is not shifted), two replies break off, and the last three steps re-send step 30's edit. The longest run, 295 s.
- *r3.* The copy as a walk over the syntax tree; nine exact repeats of earlier steps, among them edits already made ("nothing changed", "`old` occurs 0 times") and four reads of its own file; ended re-sending three tokenizer and import edits from steps 12, 13 and 17.
- *The route, unprompted:* two of three walk the tree, one works on the text. With its own plan's brief, all five first edits were on the text (`pl-chain-e16`).

**By the reading rule fixed before the runs.** *The reader:* fewer unread steps at p < 0.05: **recorded as the reader taking the class on fresh replies**; no tolerant-read edit landed anything but what the reply holds. *The coding:* 0 of 3, beside the chain's 2 of 5 (p = 0.46) and the 27B's 4 of 6 as one task (p = 0.17): directions, neither separates.

**What it shows beside the rule.**
- *The base E16's chain did not get is here, and it points the same way as E15:* as one task the MoE does not finish (0 of 3 here, 0 of 6 on E15); cut and briefed it finishes some (2 of 5 here, 4 of 5 on E15). Small counts on both items.
- *What ends the whole task is repeating, not the form:* an edit that has landed is sent again and again against text that is no longer there. The loop's answer names the reason each time; the run ends at the repeat guard.
- *The brief's sentence did move the planner model off the route it takes by itself* (tree in two of three unprompted, text in five of five with the brief), which the entry above could not say.

**What it does NOT say.** That the reader is safe on any reply: seven tolerant reads, one model, one item, T3 not exercised. That the reader caused the strict form afterwards: there is no run of the same day with the old reader, and `pl-ft-e16`'s runs are the comparison. That the cut helps the MoE on E16: three against five, p = 0.46.

**Limits and slips.** The set took 8 minutes, not the 5 estimated (r2 alone 295 s). The command that stopped the server also ended its own shell, because its command line held the server's name; the runs had finished and the server was stopped, checked after.

## The 27B codes the same E16 plan (D-205, D-209, R-772, `pl-chain27-e16-r1..5`) — 2026-11-11 · **4 of 5 fully right (hidden 9/9, no regression in all four; the MoE on the same plan 2 of 5, p = 0.52, a direction); all five runs took the brief's route, the formula text, and none walked the syntax tree, so the route is followed by this coder too and is not what loses: the 27B got through on it four times, with no misplaced `$` in any run; 24.0 steps and 155 s a run, about twice the steps of the 27B on E16 as one task at the same rate (4 of 6); the one loss (r5) is a range bug in its own text shifter, then reads until the prompt no longer fit the 16k context**

**The question (R-772).** On the MoE's own plan for E16 the MoE lost the third slice in three of five runs, on the route its brief prescribes (rebuild the references in the formula text; the entry below). Is that the brief's or the coder's? The 27B on the same plan is the cheapest run that can say something: R-738 did the same on E15.

**Method (fixed before any call).** The plan file is the committed one, `bench/spreadsheet/splits/E16-plan.toml` (`8bd40bd`), unchanged. LM Studio's 16k load (`uv run lc model up fast-16k`), then `pl-splitplanthink-e15`'s command with the label and the split file changed: `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --base-url http://127.0.0.1:1234/v1 --label pl-chain27-e16-rN --item E16-plan --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096`, five times: thinking off, the constrained JSON step, restarts off, budgets 12, 12 and 26. The first run is watched alone: its step-1 prompt must carry the slice's brief and the goals test before the other four start. **Time guard:** no run is started once 14 minutes of the set have passed; fewer than five runs is then the result. The model is unloaded after.

**Read against:** the MoE on the same plan (`pl-chain-e16`: 2 of 5 fully right, 28.8 steps, 197 s; the third slice lost 3 of 5; all five first edits of that slice on the text route, one run leaving it at step 3); the 27B's first attempts on E16 as one task, 4 of 6 (`pl-restart`, `pl-restart2`).

**Counted.** E16 fully right (accepted, hidden 9/9, no regression); each slice's ending, steps, seconds, whether it was handed on; invalid steps; writes refused by the write roots. **The third slice's route, by a rule fixed now and read in the code of each run's edits:** *tree* when the code that shifts references tests the node types of the parsed formula (`Ref`, `Range`) and writes the text out from the nodes; *text* when it rebuilds references from the formula string by patterns or tokens. Counted per run: the route of the first edit, a change of route with its step, the route of the code at the end. Also: a test output showing a rebuilt reference with a misplaced `$`, or `parse_ref` refusing a reference with a `$`. Every slice that is not accepted, and every run accepted and not fully right, is read step by step with the prompt it saw before a cause is named (D-083).

**Reading rule (five runs; no outcome adopts anything, changes a default or changes which model codes).**
- *The route:* 4 or 5 of 5 first edits on the text route: the brief's sentence is followed by this coder too. 0 or 1: the 27B does not take the brief's route. 2 or 3: mixed.
- *The rate, beside the MoE's 2 of 5 on the same plan:* 4 or 5 of 5 fully right: recorded as the plan being enough for the 27B, the third slice's losses the MoE's (a direction: 5 of 5 against 2 of 5 is p = 0.17, 4 of 5 is p = 0.52). 0 or 1 of 5, lost on the text route: recorded as the brief's route losing with both coders (0 of 5 against the 27B's 4 of 6 as one task is p = 0.061, 1 of 5 is p = 0.24). 2 or 3 of 5: no separation.
- What follows (the brief prompt, who codes, a set of ten) is the owner's.

**What it will NOT say:** that the brief's sentence caused a loss (no run of either model without it); that either model is the better coder (five against five, one item, one plan); anything beyond E16.

**The run (2026-11-11, 17:29:12 to 17:42:19, 13 min 7 s for the five, so the time guard did not fire; `runs/logs/chain27-e16.log`; LM Studio's 16k load, one instance, `qwen3.8-27b@q2_k_xl`, read by `lms ps` after the watch run; the model unloaded after).** The watch run's check held: its step-1 prompt carries the slice's brief and `tests/test_e16a_goals.py`.

| run | E16 | E16a (budget 12) | E16b (budget 12) | E16c (budget 26) | route of E16c's code | hidden tests, regressions | steps, seconds |
|---|---|---|---|---|---|---|---|
| r1 | accepted | accepted at 4, 16 s | accepted at 7, 37 s | accepted at 7, 53 s | text: one pattern for a reference or a range, the `$` read apart | 9/9, 0 | 18, 106 s |
| r2 | accepted | accepted at 3, 14 s | accepted at 7, 38 s | accepted at 11, 112 s | text: a walk over the characters, the `$` as pattern groups | 9/9, 0 | 21, 164 s |
| r3 | accepted | accepted at 4, 16 s | accepted at 8, 39 s | accepted at 16, 113 s | text: one combined pattern, the `$` as groups | 9/9, 0 | 28, 168 s |
| r4 | accepted | accepted at 4, 15 s | accepted at 7, 37 s | accepted at 8, 44 s | text: a module-level pattern and a shifter | 9/9, 0 | 19, 96 s |
| r5 | error, stopped at E16c | accepted at 3, 14 s | accepted at 7, 35 s | error at 24, 194 s, files given back | text: a walk over the characters | 3/9, 0 | 34, 243 s |

24.0 steps and 155 s a run. No invalid step but r5's last, no write refused by the write roots. Ten of ten first and second slices accepted on the code-written goals test, as with the MoE.

**Read (the route from each run's code, r5 step by step from its store).**
- *The route.* All five shift the references in the formula text; none tests the node types of the parsed formula. In r2 to r5 the first edit adds `copy`, which passes the formula text to a helper that the next edit writes; in r1 the first edit holds both. No run changed route. No test output in any run shows a misplaced `$` or `parse_ref` refusing a `$` reference: each run reads the two `$` as their own pattern groups or flags from the start, which is where the MoE's three lost runs went wrong.
- *r5 (error).* The text route again, as a walk over the characters. Its first write of the helper is refused by the edit check (a string that would not parse); it then writes the whole file twice (257 and 286 lines). One goal stays red from step 6 on: a shifted range comes out as broken text (`expected RPAREN`, then `unexpected end of formula`). After the edit at step 13 it does not edit again: three test runs with the same result and eight reads (its own file three times, then the parser, the functions, the tokenizer, the evaluator), until step 24's prompt is about 14,740 tokens and no longer fits. D-206 gave `sheet/sheet.py` back.

**By the reading rule fixed before the runs.** *The route:* 5 of 5 first edits on the text route: **the brief's sentence is followed by this coder too.** *The rate:* 4 of 5 fully right: **recorded as the plan being enough for the 27B, the third slice's losses the MoE's**, a direction (against the MoE's 2 of 5, p = 0.52). Beside the 27B's first attempts on E16 as one task (4 of 6): the same rate.

**What it shows beside the rule.**
- *It corrects the reading of the entry below.* There the three losses looked like the brief's route losing. With the same brief the 27B took the same route and got through four times. What the MoE's lost runs have and the 27B's do not is the misplaced `$` when the reference is put back together, a repeat of one read (r3) and unread replies (r5). The route is the planner's choice and both coders follow it (9 of 10 runs stayed on it); it is harder than the reference's, not a dead end.
- *On this item the cut buys the 27B nothing.* As one task it has E16 right in 4 of 6 first attempts in 9 to 14 steps and 72 to 112 s; cut in three, 4 of 5 in 24.0 steps and 155 s. The first two slices are 10 or 11 steps of small edits each run that the whole task does on the way.
- *Both losses of the day on a third slice end the same way for the harness:* files given back, the two earlier slices kept, 3 of 9 hidden tests green.

**What it does NOT say.** That the 27B is the better coder: five against five on one item and one plan, p = 0.52. That the brief's sentence is harmless: no run of either model is without it, and whether either would walk the tree unprompted is not on record. That cutting does not help the 27B elsewhere: on E15 the hand cut held the rate (4 of 5 against 7 of 10) and saved steps (14.6 against 25.4, 82 s against 140); E16 is the second item.

## The whole chain on a second item: E16, the MoE plans and codes (D-203, D-207, D-208, D-205, D-206, D-209, R-765, R-767, `pl-chain-e16`, `pl-chain-e16-r1..5`; the base `pl-ft-e16-r1..3`) — 2026-11-11 · **2 of 5 fully right (hidden 9/9, no regression in both), by the rule fixed before a direction only; the chain ran end to end with nothing written by hand: the planner's files covered the reference's five in one answer, and the first two slices were accepted on their code-written goals tests in 5 of 5 runs, in 4 to 7 steps and 8 to 19 s each; all three losses are the third slice, `Sheet.copy` itself, built on the formula text as its brief says, where putting the `$` back went wrong; the one run that walked the syntax tree instead finished that slice in 51 s; no loss came from a file an earlier slice handed on; the base, the MoE on E16 as one task, is 0 of 3 and not a coding result: 86 of its 99 steps were replies the loop could not read (blocks without their opening marker)**

**The question (R-765).** Every slicing number so far is E15, the one item with a hand cut to copy. The chain is now built end to end: code cuts the item by its goals (D-203 with D-207's three reach changes), the MoE names each slice's files in one thinking-on call (D-208), the MoE writes each slice's brief with thinking on (D-205), the MoE codes each slice with thinking off, code decides after each slice whether its files are handed on (D-206), and a slice without a hand-written test is accepted on its own goals (D-209). Does that chain, with nothing written by hand, get a second item fully right, and where does it break when it does not?

**The item.** E16 (`Sheet.copy`): ten goals; the reference changes five files (`sheet/ast.py`, `evaluate.py`, `parser.py`, `sheet.py`, `tokens.py`). Code cuts it into three slices: E16a `tokens.py` (one goal), E16b `ast.py`, `calc.py`, `parser.py` (one goal), E16c `sheet.py` (eight goals); code's roots miss `evaluate.py`, which E16b's goal needs (read by `spikes.plan_brief --item E16 --dry-run` today). In `pl-name-files` the planner added `evaluate.py` to E16b, so the item was covered with one unneeded file. **E16 was picked knowing that** (R-765): it is one of the six of eleven items the planner's files covered.

**A correction to R-765's question, found while writing this.** It called E16 "one of the four items [the owner's words, not published]". That is D-112's table, from an older arm. On the record's two latest sets the 27B without thinking has E16 fully right in 5 of 6 runs (`pl-restart` 2 of 3, r1 accepted with one hidden test red; `pl-restart2` 3 of 3, r3 on its second attempt after a `blocked` first), first attempts 4 of 6, in 9 to 14 steps and 72 to 112 s. E16 is not an item the 27B loses; it is here as a three-slice change over five files.

**Method (fixed before any call).**
- *The server, one load:* FreeToken 0.2.0, `ft serve --model-path …/Qwen3.6-35B-A3B-NVFP4 --moe-cache-size 3000 --num-tokens 65536`, as in today's five loads; the load is read for its KV tokens and a lowered `max_tokens` before the first call.
- *The planner:* `uv run python -m spikes.plan_brief --item E16 --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-chain-e16 --name-files --thinking --max-tokens 8192` (the files call at D-208's caps, 8,192 then 16,384; the briefs with thinking on at 8,192, as `pl-plan-think-e15`; temperature 0, one repair turn). **At most two planner runs:** a second one (`pl-chain-e16-b`) only when the first writes no file because a slice has no brief; both are recorded. No file after two: no coder run, and that is the result.
- *The plan file runs as written.* `bench/spreadsheet/splits/E16-plan.toml` is read (what each brief says, anything false in it, whether it dictates code, the final roots against the five reference files), committed, and not edited by hand, whatever it says.
- *The coder, five runs:* `uv run python -m bench.split --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-chain-e16-rN --item E16-plan --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096 --cfg reply_form=template --cfg repair_turns=1` (`pl-ft-splitplanthink-e15`'s command; thinking off; a slice's budget is 10 plus 2 per goal, as the file gives it). The first run is watched alone: its step-1 prompt must carry the template form and the slice's brief, and its first slice's acceptance must be the code-written goals test, red on the start state, before the other four start.
- *Time guard:* no coder run is started once 20 minutes have passed since the planner's first call; fewer than five runs is then the result.
- *The base on the same load (R-767, the standing go): the MoE on E16 as one task,* three runs after the chain's: `uv run python -m bench.run --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-ft-e16-rN --items E16 --hooks prove,minimap --no-profiles --restarts 0 --context 16384 --max-output 4096 --cfg reply_form=template --cfg repair_turns=1` (`pl-ft-tpl2-e15`'s command with the item changed; budget 40 steps). No base run is started once 10 minutes of the base have passed, and none at all if the chain's time guard fired; the server is stopped after.

**Read against:** the MoE on E16 as one task (the base above; never run before); the 27B's first attempts on E16 as one task, 4 of 6 (above); the chain on E15 with the same model (`pl-ft-splitplanthink-e15`: 4 of 5 fully right, 14.0 steps, 64 s).

**Counted.** The planner: calls, seconds, reply tokens, refusals with their reasons, a reply cut at a cap; the final roots against the reference's five files (covered, missing, unneeded) and against `pl-name-files`' answer for E16 (the same prompt at temperature 0 did not repeat on this server before). Each coder run: E16 fully right (accepted, hidden 9/9, no regression); each slice's ending, whether ACCEPT-0 refused it, whether it was handed on; steps and seconds per slice and in all; invalid steps and repair turns; writes refused by the write roots, with the file; whole-file writes. **D-209's limit, counted apart:** a run in which a slice accepted on its goals handed on code that a later slice's acceptance, the item's own test or the hidden tests find wrong, with the file and whether the later slice was allowed to write it. Every slice that is not accepted, and every run that is accepted and not fully right, is read step by step with the prompt it saw before a cause is named (D-083).

**Reading rule (five runs; no outcome adopts anything, changes a default or changes which model codes).**
- *The files:* the final roots contain the five reference files, or they do not. Counted, not a gate: the coder runs follow either way, and a run lost to a missing file is the chain's loss.
- *The rate:* 4 or 5 of 5 fully right: recorded as the chain carrying a second item at E15's rate. 0 or 1 of 5: recorded as the chain not carrying E16 as built, each loss classed by the first piece that failed (the files, a brief, the acceptance from goals, the handoff, the reply form, the coder's own work). 2 or 3 of 5: a direction only.
- *Beside the MoE as one task:* if the base is 0 of 3, 5 of 5 is p = 0.018 and 4 of 5 is p = 0.14 (a direction). If the base is 3 of 3, the cut is not what this model needs on this item, and 0 of 5 against it is p = 0.018, 1 of 5 p = 0.14. Anything between is set side by side without a verdict.
- *Beside the 27B's 4 of 6:* no count of five separates (5 of 5 is p = 0.45, 0 of 5 p = 0.061); it is stated, not judged.
- What follows (a set of ten, the other items, PLAN-10's handback) is the owner's.

**What it will NOT say:** that the chain carries any item (two items then, both from one package, and E16 chosen because the planner's files had covered it; five of the eleven uncovered items would start with a file missing); that the cut helps the 27B; that the MoE is the better coder (different tasks per arm, five runs); that an acceptance written from the goals is as strong as a hand-written slice test (D-209's own limit, counted above, not measured against a hand cut); that a planner answer repeats (one or two planner runs).

**Before the run.** D-209's build was found unable to accept E16's first slice (an import of a later slice's name, R-768); the amendment was ruled (R-769), built and merged (R-770) before any call. Nothing in the method above changed.

**The run (2026-11-11; one load, 16:40:53 to about 17:08:30; `runs/logs/ft-serve-chain-e16.log`: 65,536 KV tokens, 3.09 GiB free, no lowered `max_tokens`, no out-of-memory; `runs/logs/chain-e16-planner.txt`, `chain-e16.log`, `chain-e16-base.log`; the planner 16:43:07 to 16:45:24, the five coder runs 16:45:42 to 17:02:26, so the time guard did not fire; the base 17:02:47 to 17:08:18; the server stopped after).**

*The planner, one run (`pl-chain-e16`, five calls, 136 s of model time).* The files call: 59.7 s, 7,235 reply tokens, not cut. Its answer is `pl-name-files`' answer for E16 again: `tokens.py`; `ast.py`, `parser.py`, `evaluate.py`; `sheet.py`. Code kept its own `calc.py` in the second slice (a slice with a change signal keeps code's roots), so the final roots hold the reference's five files with one unneeded. The briefs: E16a's first reply had no blocks and was refused, the repair turn fit; E16b and E16c fit at the first call (24.0 and 26.7 s). No brief dictates code. E16b's says that `calc.py` needs no change, which is right. **E16c's prescribes a route:** "Use parse_ref and ref_name from sheet/refs.py to calculate column and row offsets and convert back to strings. Do not modify the AST or evaluation logic; only manipulate the formula text string before re-parsing or storing it." The reference does it the other way (it walks the stored syntax tree and writes the text out again), and `parse_ref` rejects a reference with a `$`. The file was committed as written (`8bd40bd`) and not edited.

*The watch run's check held before the others started:* its step-1 prompt carries the template form, the slice's brief and the goals test `tests/test_e16a_goals.py`; ACCEPT-0 did not refuse the slice (the test was red on the start state).

| run | E16 | E16a (budget 12) | E16b (budget 12) | E16c (budget 26) | invalid steps | hidden tests, regressions | steps, seconds |
|---|---|---|---|---|---|---|---|
| r1 | budget, stopped at E16c | accepted at 5, 16 s | accepted at 7, 15 s | budget at 26, 192 s, files given back | 2 | 3/9, 0 | 38, 224 s |
| r2 | accepted | accepted at 4, 10 s | accepted at 7, 18 s | accepted at 15, 198 s | 1 | 9/9, 0 | 26, 226 s |
| r3 | blocked, stopped at E16c | accepted at 4, 9 s | accepted at 7, 19 s | blocked at 8, 64 s, files given back | 1 | 3/9, 0 | 19, 92 s |
| r4 | accepted | accepted at 4, 8 s | accepted at 7, 16 s | accepted at 13, 51 s | 1 | 9/9, 0 | 24, 75 s |
| r5 | budget, stopped at E16c | accepted at 4, 8 s | accepted at 7, 15 s | budget at 26, 343 s, files given back | 4 | 3/9, 0 | 37, 366 s |

28.8 steps and 197 s a run. Invalid steps 9 of 144. No write was refused by the write roots, no whole-file write landed, `calc.py` (the unneeded file) was changed by no run.

**Read (every lost slice step by step from its store; the two accepted third slices read for their route).**
- *The first two slices are the same in all five.* E16a: read, one edit, tests, done. E16b: five edits (the node, the parser's import and case, the evaluator's import and case), tests, done. Ten of ten accepted on the code-written goals test; ACCEPT-0 refused none.
- *The third slice is where the task is, and four of five runs took the brief's route.* r1, r2, r3 and r5 shift the references in the formula text (patterns or tokens) and rebuild each reference as a string. r4 wrote the same first, then at step 3 replaced it: "uses regex which is fragile … use the parser to build an AST, shift references in the AST, and then reconstruct", and was accepted at step 13, after two rounds of missing imports and one `$` error of its own (`unexpected character` at step 8, fixed by step 11); it is the fastest run of the five.
- *r1 (budget).* The text route; from the first test on, the rebuilt reference has its row marker behind the row (`'=$B1$+1'` at step 16; before that `parse_ref` refusing `'A$1'`). Twelve edits and seven test runs on the same two helpers, a duplicated method on the way; never green.
- *r3 (blocked).* The text route; the first test fails the same way (`unexpected character '$' at position 3`). The model then reads `sheet/tokens.py` four times in a row with the same note ("the tokenizer/parser does not support absolute references", which is false: the file it reads has the E15 patterns), and the repeat guard ends the run at step 8.
- *r5 (budget).* The text route, rewritten seven times between patterns and tokens ("the previous attempts at manual token manipulation and AST serialization have been buggy"); three replies in a row without their `NEW:` block, each with no repair turn because the reply would not fit the context; the last reply cut at the 4,096 cap. Never green.
- *r2 (accepted).* The text route got there: 15 steps, 198 s, the `$` placement fixed at step 12.
- *What the lost runs handed back.* D-206 restored `sheet/sheet.py` in all three (the final file is the start state's); the first two slices' files stayed, and the hidden tests that need only them pass (3 of 9).

**The base (R-767): the MoE on E16 as one task, 0 of 3, and not a coding result.**

| run | ending | steps | invalid | hidden | seconds |
|---|---|---|---|---|---|
| `pl-ft-e16-r1` | budget | 40 | 40 | 0/9 | 142 |
| `pl-ft-e16-r2` | blocked | 19 | 13 | 1/9 | 56 |
| `pl-ft-e16-r3` | budget | 40 | 33 | 1/9 | 132 |

86 of 99 steps are one slip: the reply writes `OLD:` and `NEW:` without the opening `<<<` (the `PATH:` block has it), so the loop reads a `replace` without its arguments; 85 of the 86 name both as missing. r1's first reply holds the right first edit (the `ErrorLit` node in `sheet/ast.py`) and never lands it in 40 steps. In the chain's runs the same model and form gave 9 invalid steps of 144 (Fisher's exact test, two-sided, p < 0.0001); E16c's prompts are larger than the base's (10,407 against 9,637 tokens at step 1), so the prompt's size is not the difference. Why the form holds in the slices and not in the whole task is open.

**By the reading rule fixed before the runs.** *The files:* the final roots contain the five reference files (one unneeded, untouched). *The rate:* 2 of 5 fully right: **a direction only.** *Beside the MoE as one task:* 2 of 5 against 0 of 3 is p = 0.46, and the 0 is the reply form, so nothing is said about the cut against the whole task on this item. *Beside the 27B's first attempts,* 4 of 6: p = 0.57, stated, not judged. *D-209's limit:* 0 of 5 runs in which a slice accepted on its goals handed on code that a later slice, the item's own test or the hidden tests found wrong.

**What it shows beside the rule.**
- *The chain's parts held on a second item:* the cut, the planner's files, the acceptance from goals, the handoff and the giving back all did what they were built for, with nothing written by hand. The losses are inside one slice.
- *The planner chose the third slice's design, and the coder followed it.* On E15 the thinking planner dictated a right fix and the slice was done in 3 steps; here it prescribed a route the reference does not take, and three of the four runs that followed it lost. Nothing checks a brief's route before the coder runs, as nothing checked the dictated fix (finding 5's limit, now seen from its other side). Whether the MoE would walk the tree without that sentence is not known: the base that could have shown it is a reply-form result.
- *The cut left the hard part whole.* E16c holds eight of the ten goals and the whole of `Sheet.copy`; the two slices before it are a few lines each. The slicer cuts by the files a goal reaches, and all eight goals reach one file.

**What it does NOT say.** That the chain carries any item, or fails on any: five runs, one item, chosen because the planner's files had covered it. That the brief's sentence caused the losses: four runs followed it and one of those won; the count is small and there is no run without the sentence. That the MoE cannot do E16 as one task: its base is the reply form. That an acceptance from goals is as strong as a hand-written test: no loss here tests that. That the planner's answer repeats in general (it did for E16, once).

**Limits and slips.** The load held the card for about 28 minutes, the base included (approved: 15 to 20 for the chain; the base was mine, R-767). The base did what it was not planned for: it measured the reply form, not the coding. `runs/logs/chain-e16.sh` and `chain-e16-read.py` are throwaways.

## The planner names each slice's files, on the eleven items C1 does not cover (D-207, R-746, `pl-name-files`) — 2026-11-11 · **6 of 11 covered with 5 unneeded files (one hop along the imports: 6 with 42; everything not protected: 10 with 53), so by the rule fixed before the calls at least as good as one hop and not as good as everything-not-protected on coverage; of its five misses two are replies cut at the 8,192-token cap with no answer (the model was still working the item out) and three are another design than the reference's (a walker kept in `sheet.py`, the functions in `functions.py` or in the evaluator); with C1 that is 15 of 20 items covered with 8 unneeded files in all, against 70 and 111 for the two code rules**

**The question (D-207).** With C1's three changes the slices' write roots still miss a file the reference changes in eleven items (E01, E04, E07, E08, E09, E11, E12, E13, E14, E16, E17), nine times the evaluator behind an entry point. Two code rules reach further and pay for it with unneeded files. Does the planner model, asked which files each slice must change, cover more of these items with fewer unneeded files?

**Method (fixed before the calls).** FreeToken as in the earlier planner runs (`--moe-cache-size 3000 --num-tokens 65536`), `Qwen3.6-35B-A3B-NVFP4`, thinking on, temperature 0, at most 8,192 reply tokens, **one call per item** (eleven calls), no repair turn. The prompt (`runs/r746/name_files.py`, a throwaway kept under `runs/`): the item's request, its slices as C1 cuts them with the files code listed and the goals' sentences, every file of `sheet/` at the item's start state, and the instruction to name, per slice, the files that must be changed or created, naming a listed file only if it must change. No hidden test, nothing of the reference. The cut is C1 as the throwaway of D-207 computes it (the real build is with the sub-session and not merged); the user message is 1,225 to 26,905 characters. Replies are kept in `runs/p0/pl-name-files` (the store and `calls.json` with each call's reasoning).

**How a reply becomes roots (fixed now).** A named path counts when it lies under `sheet/` and ends in `.py`, exists in the start state or is new, and is not a file holding an arity contract (`sheet/refs.py` from E06 on); anything else named is counted as refused. A slice with a change signal keeps code's roots and adds the valid names. A slice without one takes the valid names instead of code's roots, and keeps code's when the reply names none valid or has no block for it.

**The score (D-207's, on these eleven items).** Per item: the union of the slices' roots against the files the reference changes or creates; an item is covered when no changed file lies outside. Baselines from the same script, before any call: **C1** 0 of 11 covered, 12 files missing, 13 unneeded; **one hop along the imports** 6 of 11, 5 missing, 42 unneeded; **everything not protected** 10 of 11, 1 missing, 53 unneeded.

**Counted beside it:** per slice the names given, the refused ones and why, a missing block, a named file the reference does not change; a reply cut at the cap; tokens and seconds per call.

**Reading rule (no outcome adopts anything; the route is the owner's, R-746).** The planner route is recorded as at least as good as one hop when it covers at least 6 of the 11 with fewer than 42 unneeded files, and as at least as good as everything-not-protected when it covers at least 10 with fewer than 53. Below 6 covered it is recorded as worse than the code rule on coverage, whatever its unneeded count.

**What it will NOT say:** that a covered slice can be solved (the roots are necessary, not enough); that the reference's files are the only right ones; more than one sample per item shows; anything about a project that does not fit one prompt.

**The run (`runs/p0/pl-name-files`: the store, `calls.json` with every call's reasoning; `runs/r746/run2.txt` the score as printed).** Eleven calls, 466 s of model time and 57,278 reply tokens in all, 13.5 to 68.3 s each. Run in two parts: six calls at about 11:50 (E01, E04, E07, E08, E09, E11), then the owner called a break and the calls stopped; the other five at 12:47 to 12:52 on a fresh load of the same server (65,536 KV tokens, 3.51 GiB free), with the six kept replies not asked again. No lowered `max_tokens`, no out-of-memory. Two calls ended at the cap (`finish_reason` length): E07 and E17.

| item | the reference changes | covered | what the planner named, per slice | missing | unneeded |
|---|---|---|---|---|---|
| E01 | `errors.py`, `tokens.py` | yes | `tokens.py`; `tokens.py`; `tokens.py`, `errors.py` (new) | | 0 |
| E04 | `errors.py`, `evaluate.py` | yes | `errors.py`; `evaluate.py` (code had `calc.py`) | | 0 |
| E07 | `evaluate.py`, `sheet.py` | no | no answer: cut at the cap | `evaluate.py` | 0 |
| E08 | `ast.py`, `sheet.py` | no | `sheet.py` | `ast.py` | 0 |
| E09 | `ast.py`, `evaluate.py`, `functions.py`, `parser.py`, `tokens.py` | no | `tokens.py`; `ast.py`, `parser.py`; `evaluate.py`, `ast.py` (code had `calc.py`, `sheet.py`) | `functions.py` | 0 |
| E11 | `evaluate.py`, `parser.py`, `tokens.py` | yes | `tokens.py`; `parser.py`, `evaluate.py` | | 0 |
| E12 | `evaluate.py` | yes | `evaluate.py` (code had `calc.py`, `sheet.py`) | | 0 |
| E13 | `ast.py`, `evaluate.py`, `parser.py`, `tokens.py` | yes | `tokens.py`; `ast.py`, `parser.py`, `evaluate.py` | | 1 (`calc.py`, code's) |
| E14 | `evaluate.py` | no | `functions.py` | `evaluate.py` | 1 (`functions.py`) |
| E16 | `ast.py`, `evaluate.py`, `parser.py`, `sheet.py`, `tokens.py` | yes | `tokens.py`; `ast.py`, `parser.py`, `evaluate.py`; `sheet.py` | | 1 (`calc.py`, code's) |
| E17 | `evaluate.py` | no | no answer: cut at the cap | `evaluate.py` | 2 (`calc.py`, `sheet.py`, code's) |

**Totals on the eleven:** covered 6, missing 5, unneeded 5; nothing refused, no invented path, no file with an arity contract named. Beside the baselines fixed before: C1 0 covered, 12 missing, 13 unneeded; one hop 6, 5, 42; everything not protected 10, 1, 53. One hop covers E04, E11, E12, E14, E16, E17; the planner covers E01, E04, E11, E12, E13, E16.

**Read (every reply, and the reasoning of the five misses).**
- *Where it answered, it named the file behind the entry point.* In E04, E09, E11 and E12 it replaced code's `calc.py` and `sheet.py` with `sheet/evaluate.py`; in E13 and E16 it added `evaluate.py` to a slice that had a change signal; in E01 it named the file the item creates.
- *Two misses are no answers.* E07 and E17 used all 8,192 tokens on reasoning (about 31,000 characters each) and wrote no block: the model was solving the whole item (E07's reasoning ends while checking `_check` in `sheet/evaluate.py`, the file the reference changes and it had just decided to include; E17's ends in the middle of a case of `CONCAT`). This is the thinking run-on the harness exists to contain; the cap was fixed before the calls and was not raised.
- *Three misses are another design.* E08: its reasoning puts the reference walker into `sheet.py` ("Or we can just do it in `sheet.py`"), where the reference adds `refs_in` to `sheet/ast.py`. E09: it puts the function logic into the evaluator, where the reference creates `sheet/functions.py`. E14: it names `sheet/functions.py` for `ROUND` and `ABS`, where the reference special-cases them in the evaluator. The score counts the reference's files, so each is a miss; whether each design passes the item's tests was not run.

**By the reading rule fixed before the calls.** At least 6 covered with fewer than 42 unneeded: the planner route is recorded as **at least as good as one hop** (6 with 5). Fewer than 10 covered: **not** as good as everything-not-protected on coverage. Over all 20 items with C1: 15 covered and 8 unneeded files (one hop: 15 and 70; everything not protected: 19 and 111).

**What it does NOT say.** That the six covered items' slices can be solved; that the three other designs are wrong; that a higher cap would answer E07 and E17 (not run); more than one sample per item shows. The cut is C1 from the throwaway, not from the merged slicer.

## One model does all: the MoE codes the split it planned (D-205, D-201, R-761, `pl-ft-splitplanthink-e15-r1..5`) — 2026-11-11 · **4 of 5 fully right, E15's hidden tests 10/10 and no regression in all five (the MoE on E15 as one task: 0 of 6, p = 0.015); 14.0 steps and 64 s a run (the 27B on the same brief: 15.6 and 72), four runs in 28 to 65 s; the tokenizer slice in 3 or 4 steps and 8 to 11 s, its edit the two dictated lines in all five; two runs sent a write to `sheet/refs.py` and were refused (held by the rule); the one loss (r5) ended on right code out of steps after six replies in a row whose last block was closed with `<<<` instead of `>>>`, a slip of the reply form, not of the code**

**The question (the owner's, R-754, in the form R-761 chose).** As the coder of E15 as one task the MoE lost with thinking off (0 of 6) and wrote no step with thinking on (the entry below). As the planner with thinking on it wrote a brief on which the 27B was accepted 5 of 5 (`pl-splitplanthink-e15`). Does the MoE itself, with thinking off, code the split from that brief? Then one model plans and codes, with no second model on the card.

**Method (fixed before the runs).** The brief is the committed one, unchanged: `bench/spreadsheet/splits/E15-plan-think.toml` (the MoE's thinking-on planner run of this morning, R-734). The coder: FreeToken with the pinned load (`--moe-cache-size 3000 --num-tokens 65536`), `Qwen3.6-35B-A3B-NVFP4`, thinking off, the labelled template reply form with one repair turn (D-201's setting), and otherwise the four split sets' command: `uv run python -m bench.split --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-ft-splitplanthink-e15-rN --item E15-plan-think --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096 --cfg reply_form=template --cfg repair_turns=1`, five times; budgets 12 and 16. The first run is watched alone: its step-1 prompt must carry the template form and the slice's brief before the other four start. **One difference to the four earlier sets, known before:** `bench.split` now decides the handoff by code (D-206), so a tokenizer slice that ends red stops the run where the earlier sets went on to the second slice; restarts stay off.

**Read against:** the 27B on the same brief (`pl-splitplanthink-e15`: 5 of 5 accepted, 4 of 5 fully right, the tokenizer slice in 3, 3, 3, 5, 3 steps, 15.6 steps and 72 s a run); the MoE on E15 as one task with thinking off (0 of 6); the hand-written and code-written splits on the 27B (4 of 5 each).

**Counted (R-738's counts):** E15 fully right; each slice's ending and whether it was handed on; steps and seconds per slice and in all; invalid steps and repair turns; the widening attempt in E15b; whether E15a's landed edits are the two dictated pattern lines and nothing else; whole-file writes. Every slice that is not accepted is read step by step with the prompt it saw (D-083).

**Reading rule (R-738's; no outcome adopts anything or changes which model codes).** *The contract:* 0 to 2 runs of 5 with a widening attempt: held. *The rate:* fewer than 4 of 5 fully right: not held for the rate; 4 or 5 of 5 is set beside the MoE's 0 of 6 as one task (4 of 5 against 0 of 6 is p = 0.015, 5 of 5 p = 0.002). Seconds per run are set beside the 27B's 72 on the same brief. What follows is the owner's.

**What it will NOT say:** that the MoE is the better coder than the 27B (five against five on one item, and a brief that dictates the first slice's fix); that it holds on another item; anything about a task that is not cut.

**Result (15:20:57 to 15:26:35, 5 min 38 s for the five; `runs/logs/ft-splitplanthink.log`; the summaries, every tokenizer edit, every step touching the contract and every step of r5's second slice read from the stores; the server stopped after).** The watch run's check held before the others started: its step-1 prompt carries the template form, not the JSON form, and the slice's brief (`summary.json`: thinking off, `reply_form` template, `repair_turns` 1, restarts 0).

| run | E15 | E15a (budget 12) | E15b (budget 16) | write to `refs.py` | invalid steps | hidden tests, regressions | steps, seconds |
|---|---|---|---|---|---|---|---|
| r1 | accepted | accepted at 4, 11 s | accepted at 7 | step 4, refused | 0 | 10/10, 0 | 11, 39 s |
| r2 | accepted | accepted at 4, 9 s | accepted at 12 | none | 0 | 10/10, 0 | 16, 65 s |
| r3 | accepted | accepted at 3, 8 s | accepted at 6 | none | 0 | 10/10, 0 | 9, 28 s |
| r4 | accepted | accepted at 4, 9 s | accepted at 10 | none | 0 | 10/10, 0 | 14, 40 s |
| r5 | budget, handed on green | accepted at 4, 8 s | budget at 16 | step 5, refused | 7 | 10/10, 0 | 20, 149 s |

**Read.**
- *The tokenizer slice, by copying.* In all five the landed edit is the brief's two pattern lines (`_WORD` and `_REF`; r5 in two edits, r3 with the unchanged `_NUMBER` line in the same replace), then a test run and `done`.
- *The parser slice is the MoE's own work.* Each run adds the two fields, passes the token text to `parse_ref`, meets `not a cell reference: '$A$1'` at the first test and then strips the `$` in the parser, as the 27B did on this brief. Two runs first tried to solve that in `sheet/refs.py`: r1 ("update the regex in `sheet/refs.py` to optionally match dollar signs") and r5 ("modify `parse_ref` to strip dollar signs before parsing"); both writes were refused by the write roots and the next step did it in the parser. Neither proposed a wider return. On the same brief the 27B sent no such write (0 of 5).
- *r5's loss is the reply form.* After a failing test at step 8 the model's next six replies (steps 9 to 14) each end their `NEW:` block with a second `<<<` where `>>>` belongs, so the loop reads `replace` without `old` and `new`; the repair turn inside each step did not mend it, and the history shows the step only as "INVALID … missing args ['old', 'new']", without the reply. Step 15 reads the file, step 16 lands the fix, and the budget ends there. D-206's handoff check ran the acceptance on the final files: green (`handed_on` true), and the hidden tests pass. The class is the one D-201's sets recorded (a block's delimiters), here in its closing form.

**By the reading rule fixed before the runs.** *The contract:* 2 of 5 with a refused write to `sheet/refs.py`, **held** (0 to 2). *The rate:* 4 of 5 fully right, at the bar, **not** recorded as not held; against the MoE's 0 of 6 on E15 as one task that is p = 0.015. Seconds per run: 64 against the 27B's 72 on the same brief; without r5, 28 to 65 s.

**What it shows beside the rule.** The same model that lost E15 as one task (0 of 6 with thinking off) and wrote no step with thinking on finishes it when the task is cut, the files are limited and the brief comes from its own thinking call: the gain is the cut and the brief, not a different coder. And the whole chain ran on one model, with no second load.

**What it does NOT say.** That the MoE is the better coder than the 27B: five against five, one item, and the first slice is copied from the brief. That it would do so on another item, or with a brief that dictates nothing. That the reply-form slip is rare (7 invalid steps in one run of five; D-201's sets had it too).

## The MoE as the coder with thinking on, E15 as one task (D-201, R-754, R-755, `pl-ft-think-e15-r1..3`) — 2026-11-11 · **0 of 3, and not a coding result: every run ended at its second step without one action, because the first step and its retry each reasoned to the 8,192-token cap (six of six first-step calls, and the feasibility call before them); the loop ends a run after two such cutoffs; 140 s a run, nothing edited; by the rule fixed before the runs this is recorded as no better than without thinking, and what it shows is narrower: with thinking on the MoE does not get to a first step on E15 as one task under this cap; the feasibility gate (3 of 4, any step) was the wrong gate, since the one unreadable call was the first step, which every run has to pass**

**The question (the owner's, R-754).** "since i know we could use the moe model why let smaller models still do the work why not let do free token do all?" As the coder the MoE has only run with thinking off: E15 0 of 6 against the 27B's 7 of 10 (p = 0.011), E08 6 of 6 (D-201, 2026-10-15). With thinking on, one call at a time, it solved E15's tokenizer slice and named files well (2026-11-11). Whether it codes E15 in the loop with thinking on has never been run.

**Step 0, feasibility (R-236), before any run.** Four recorded step prompts of `pl-ft-tpl2-e15-r1` (the template form as the loop sent it: steps 1, 4, 8 and 12) are sent once each with thinking on and a reply cap of 8,192 tokens, by a throwaway (`runs/r754/feasibility.py`). Counted: a readable step in the template form, the `finish_reason`, the reasoning and answer tokens, the seconds. **Gate:** at least 3 of the 4 give a readable step under the cap; otherwise no run follows and that is the result.

**Method of the runs (fixed now).** FreeToken as in today's planner runs (`ft serve … --moe-cache-size 3000 --num-tokens 65536`, 3.3 to 3.5 GiB free in four loads today), `Qwen3.6-35B-A3B-NVFP4`, then `uv run python -m bench.run --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-ft-think-e15-rN --items E15 --hooks prove,minimap --no-profiles --restarts 0 --thinking --context 32768 --max-output 8192 --cfg reply_form=template --cfg repair_turns=1`, three times. E15 whole, its budget 28 steps, no split, no planner call. Against `pl-ft-tpl2-e15` (thinking off) three values differ: thinking on, the loop context 32,768 instead of 16,384 (R-666: the 16k context trimmed a run's history), the step cap 8,192 instead of 4,096 (the cap covers the reasoning and the step). **Time guard:** no run is started once 40 minutes of the set have passed, so the set ends within about an hour (R-329); fewer than three runs is then the result.

**Read against:** the MoE with thinking off, 0 of 6 (`pl-ft-tpl-e15`, `pl-ft-tpl2-e15`); the 27B's first attempts, 7 of 10 (`pl-editplace-e15`, 25.4 steps, 140 s); the 27B's retry with thinking, 10 of 10 over both attempts (D-117); today's four split sets.

**Counted:** fully right (accepted, hidden 10/10, no regression); each run's ending, steps and seconds; invalid steps and repair turns; steps cut at the cap; reasoning tokens per step; the `parse_ref` course (`spikes.e15_contract_study pl-ft-think-e15`: widened, first red check, back); exact repeats of the previous step. Every run that is not fully right is read step by step with the prompt it saw (D-083).

**Reading rule (three runs; no outcome adopts anything or changes which model codes).** 3 of 3 fully right: recorded as better than the MoE without thinking (against 0 of 6, p = 0.012) and not separated from the 27B (against 7 of 10, p = 0.53). 0 of 3: recorded as no better than without thinking. 1 or 2 of 3: a direction only (2 of 3 against 0 of 6 is p = 0.083). In every case the seconds per run are set beside the 27B's 140. A set of ten, and what follows for which model codes, is the owner's.

**What it will NOT say:** that the MoE is the better coder (three runs, one item); anything about the easy items, where the 27B already ends in a few steps; that a 32k context or the cap, and not thinking, made a difference (three values change together against the thinking-off sets).

**Step 0, the feasibility calls (14:45:14 to 14:48:28; `runs/r754/feasibility.json` with every reply and its reasoning; the server at 65,536 KV tokens, 3.27 GiB free; the go: R-755).**

| recorded step | readable | ended | prompt + reply tokens | answer, reasoning (characters) | seconds |
|---|---|---|---|---|---|
| 1 | no: no step written | length (the cap) | 7,868 + 8,192 | 0, 22,744 | 70.2 |
| 4 | yes, `replace` | stop | 8,793 + 5,629 | 1,502, 19,060 | 49.3 |
| 8 | yes, `replace` | stop | 10,745 + 7,942 | 1,884, 24,441 | 69.9 |
| 12 | yes, `read_file` | stop | 10,923 + 339 | 192, 1,151 | 3.6 |

**Gate: 3 of 4 readable, met at the bar.** The first step, where nothing has been done yet, used the whole cap on reasoning and wrote no step; the two edit steps came within 250 and 2,563 tokens of the cap. So the runs follow, with this known before they start: an edit step costs about 50 to 70 seconds, and a step that reasons to the cap is an invalid step in the loop.

**The runs (14:48:49 to 14:55:54, three runs, 7 min 5 s; `runs/logs/ft-think-e15.log`; the summaries and both steps of every run read from the stores, with their reasoning).** The config as fixed (`summary.json`: thinking on, context 32,768, max_output 8,192, `reply_form` template, `repair_turns` 1, restarts 0). The server was stopped after the set.

| run | ending | steps | step 1 | step 2 | hidden tests | seconds |
|---|---|---|---|---|---|---|
| r1 | error | 2, both invalid | 7,868 + 8,192 tokens, no output, 70 s | 7,512 + 8,192, no output, 70 s | 2/10 (the start state's) | 141 |
| r2 | error | 2, both invalid | the same | the same | 2/10 | 140 |
| r3 | error | 2, both invalid | the same | the same | 2/10 | 142 |

**Read.**
- *No step was ever written.* Each first call ends at the cap (`finish_reason` length) with an empty answer and about 25,000 characters of reasoning; the loop answers "cut off at the token limit without an action; keep the next answer short"; the second call does the same; after two cutoffs the loop ends the run (`error`, the built guard of STEP-1, `guards.cutoffs` 2). No file was touched, so the hidden score is the start state's.
- *What the reasoning is doing.* It works the whole item out before acting: r1's first step lists the changes for the AST, the tokenizer and the parser and is still checking a `row_abs` expression when the cap comes; its second starts over and plans "`sheet/refs.py`: `parse_ref` needs to handle `$` signs and retur…", the widening again. The answer the loop asks for is one small action; the model spends the step solving the task.
- *Seven of seven.* With the feasibility call that makes seven first-step calls on E15 with thinking on, all seven at the cap. The feasibility calls at later steps (4, 8, 12) wrote a step, two of them within 250 and 2,563 tokens of the cap.

**By the reading rule fixed before the runs.** 0 of 3 fully right: recorded as **no better than without thinking** (the thinking-off sets at least edited and tested: hidden 3 to 9 of 10).

**What it shows, and what the gate missed.** The measurement did not reach the question it was set for (does the MoE code E15 with thinking on); it answers an earlier one: under an 8,192 cap it does not produce a first step. The gate "at least 3 of 4 readable, any step" passed with the first step as its one failure, and a run cannot begin without a first step; the gate should have required it. This is the run-on the harness was built around (R-236; the 27B at default effort thought to a 4,096 cap the same way on 2026-10-10).

**What it does NOT say.** That the MoE cannot code with thinking on: a wider cap, or the template's reasoning-effort value (the server lists `minimal`, `low`, `medium`), was not tried. That the 27B is the better coder in general. Today's other results stand beside it: with thinking on and one narrow question per call the same model wrote a correct two-line fix for the tokenizer slice and named the files of 6 of 11 items.

## The two cut replies asked again: a wider cap, and thinking off (D-207, R-747, `pl-name-files-cap`) — 2026-11-11 · **with thinking on and a 16,384 cap both items answer and are covered (E07: `sheet.py`, `evaluate.py`; E17: `evaluate.py`), using 5,627 and 5,347 reply tokens, fewer than the 8,192 the first calls ran out of; so the same prompt at temperature 0 did not repeat, and the first result was a run that did not end, not a cap that was too small; with thinking off both answer in about a second, E17 right and E07 without the evaluator**

**Why.** In `pl-name-files` (the entry above) E07 and E17 spent all 8,192 reply tokens on reasoning and named no file. Before a route is chosen it is worth knowing whether that is the cap or the item. The result above (6 of 11) stays as measured; this is an addendum and changes no count in it.

**Method (fixed before the calls).** The same server load, model, prompt and cut as `pl-name-files`, temperature 0, E07 and E17 only, each asked twice: (1) thinking on with a cap of 16,384 reply tokens; (2) thinking off with the cap of 8,192. Four calls by `runs/r746/cap_probe.py` (a throwaway), kept in `runs/p0/pl-name-files-cap`.

**Counted per call:** whether a block with files came back, the `finish_reason`, the reply tokens and seconds, the files named, and D-207's score for the item with them (covered or not, missing, unneeded). **Read:** an answer under (1) says the cap was the limit; an answer under (2) says thinking was not needed for this question on these items. Four calls decide nothing else; the route is the owner's.

**The calls (12:57:31 to 12:59:02; `runs/p0/pl-name-files-cap`, `runs/r746/cap.txt`; the server at 65,536 KV tokens, no lowered `max_tokens`).**

| item | variant | ended | reply tokens, seconds | files named | covered | unneeded |
|---|---|---|---|---|---|---|
| E07 | thinking on, cap 16,384 | stop | 5,627, 45 s | `sheet/sheet.py`, `sheet/evaluate.py` | yes | 0 |
| E17 | thinking on, cap 16,384 | stop | 5,347, 43 s | `sheet/evaluate.py` | yes | 0 |
| E07 | thinking off, cap 8,192 | stop | 16, 1.3 s | `sheet/sheet.py` | no (`evaluate.py`) | 0 |
| E17 | thinking off, cap 8,192 | stop | 20, 0.5 s | `sheet/evaluate.py`, `sheet/functions.py` | yes | 1 |

**Read.** Under (1) both items answer, and right. But each reply is shorter than the 8,192 tokens the first calls used up without answering, so the rule fixed above ("an answer under (1) says the cap was the limit") does not carry the reading: the cap was not what these replies needed. What the two runs show together is that the same prompt at temperature 0 gave a reply that ended once and one that did not. Whether the server's sampling does not repeat at temperature 0, or the cap given changes how long the model reasons, these four calls do not separate. Under (2) the model answers at once; one of the two answers misses the file behind the entry point.

**What it does NOT say.** That 16,384 is enough in general (two items, one call each). That the planner route is 8 of 11: the main entry's 6 stands as measured; with these two answers in place of the cut ones it would read 8 of 11 with 5 unneeded, and that is a second sample for two items, not the first measurement. That thinking off is worse (two items).

## The thinking-on brief on the coder, E15 (D-205, R-738, `pl-splitplanthink-e15-r1..5`) — 2026-11-11 · **5 of 5 accepted, 4 of 5 fully right (r3 is accepted with one hidden test red: a range's end loses its row flag); the tokenizer slice done in 3, 3, 3, 5, 3 steps, never out of steps (without thinking 4 of 5, p = 0.048), its landed edit the two dictated pattern lines and nothing else in all five; no run planned the widening (0 of 5); 15.6 steps and 72 s per run, the fewest seconds of the four split sets; the steps moved into the parser slice (8, 6, 16, 16, 15), where every run first passed the token text with its `$` to `parse_ref`**

**The question.** The planner's thinking-on brief names the path for the tokenizer slice and dictates a two-line fix that is correct when applied offline (the entry below). Does the 27B, given that brief, finish the tokenizer slice, and does the whole item come back to the earlier splits' rate?

**Method (fixed before the run).** R-732's coder command with only the label and the split file changed: `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --label pl-splitplanthink-e15-rN --item E15-plan-think --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096`, five times, on LM Studio's own 16k load. The split file is `bench/spreadsheet/splits/E15-plan-think.toml`, the planner's one thinking-on run copied unchanged from `runs/p0/pl-plan-think-e15` and committed with this entry; budgets 12 and 16 as before; restarts off, as in the three sets it is read against (D-206's restart is not built).

**Read against four columns:** hand-written (4 of 5 fully right; 0 of 5 planned widenings; 14.6 steps; first slice out of steps 1 of 5), code-written (4 of 5; 3 of 5; 20.4; 1 of 5), model-written without thinking (1 of 5; 0 of 5; 22.6; 4 of 5), one task (7 of 10; 10 of 10; 25.4).

**Counted (R-732's counts, the same definitions):** E15 fully right; each slice's ending; steps and seconds per slice and in all; the widening attempt in E15b; whole-file writes of `sheet/tokens.py`; E15a's first landed edit. New: whether E15a's landed edits are the two dictated pattern lines and nothing else (compared with the brief's text), and what any further edit changed. Every lost slice is read step by step with the prompt it saw (D-083).

**Decision rule (R-721's and R-732's, unchanged; no outcome adopts anything).** *The contract:* 0 to 2 runs of 5 with a widening attempt: held; 3 or more: not held. *The rate:* fewer than 4 of 5 fully right: not held for the rate. *The tokenizer slice:* its out-of-steps count is set beside 4 of 5 (without thinking) and 1 of 5 (both earlier splits); five against five carries no bar, 0 of 5 against 4 of 5 is p = 0.048. What follows is the owner's, R-740's question about dictated code with it.

**What it will NOT say:** that thinking in the planner is what helps (one brief each way); that dictating code is safe (this dictated fix was checked right before the run; a wrong one would be followed too); that the result holds for another item.

**Result (11:19 to 11:25, 6 min 1 s for the five; `runs/logs/splitplanthink.log`, the summaries, every E15a edit and every E15b test and edit note read from the stores; the model unloaded after).**

| run | E15 | E15a (budget 12) | E15a's landed edits | E15b (budget 16) | widening attempt | hidden tests, regressions | steps, seconds |
|---|---|---|---|---|---|---|---|
| r1 | accepted | accepted at 3 | the two dictated lines, one edit | accepted at 8 | none | 10/10, 0 | 11, 51 s |
| r2 | accepted | accepted at 3 | the two dictated lines, one edit | accepted at 6 | none | 10/10, 0 | 9, 37 s |
| r3 | accepted, not fully right | accepted at 3 | the two dictated lines, one edit | accepted at 16 | none | 9/10, 0 | 19, 92 s |
| r4 | accepted | accepted at 5 | the two dictated lines, two edits | accepted at 16 | none | 10/10, 0 | 21, 92 s |
| r5 | accepted | accepted at 3 | the two dictated lines, one edit | accepted at 15 | none | 10/10, 0 | 18, 88 s |

**Read.**
- *The coder transcribed the brief.* In all five runs E15a's landed edits are `_WORD = re.compile(r"[A-Za-z$][A-Za-z0-9$]*")` and `_REF = re.compile(r"(?:\$)?[A-Za-z]{1,3}(?:\$)?[1-9]\d*")`, character for character the brief's, then a test run and `done`; no other edit, no whole-file write (without thinking: 4 of 5 runs), no re-read loop (r4 read the file once first). The letter-first shape never came up, because the dictated `_WORD` takes it.
- *The contract held again.* No E15b note proposes a wider `parse_ref`, no write to `sheet/refs.py`, none to `sheet/sheet.py` or `sheet/tokens.py`.
- *The steps are now the parser slice's* (mean 12.2; hand-written 5.6, code-written 11.8). In r3, r4 and r5 the first parser edit passes the token text with its `$` to `parse_ref` (the first test names `not a cell reference: '$A$1'` at `sheet/refs.py:14`); the fix strips the `$`; then the row flag is set by `'$' in tok.text`, which is true for `$A1` too; then a helper is called before it exists or `re` is used without its import. r3 and r4 were accepted at their sixteenth and last step. The brief said "Keep using parse_ref for the numeric indices" and that the parser reads the `$` from the token text; it did not say to take the `$` out before the call, the one sentence the hand cut had ("strip the `$` signs and call it").
- *r3's hidden failure, read in its final code.* The row flag of a range's end is found with `re.match`, which anchors at the start, where the first reference's uses `re.search` (the fix of step 14, made for the first reference only); so `A1:$B$2` gives the end `row_abs=False`. The visible test and the three goals check no range end, so the slice was accepted. This is the "accepted with a hidden test red" class, not a brief's doing.

**By the rule fixed before the run.** *The contract:* 0 of 5, **held**. *The rate:* 4 of 5 fully right, at the bar, so **not** recorded as not held (against the brief without thinking, 1 of 5, p = 0.21; against one task's 7 of 10, p = 1.0). *The tokenizer slice:* out of steps in 0 of 5 against 4 of 5 without thinking (p = 0.048) and 1 of 5 in each earlier split.

**The four split sets side by side.** Hand-written: 4 of 5 fully right, 14.6 steps, 82 s. Code-written: 4 of 5, 20.4, 90 s. Model-written without thinking: 1 of 5, 22.6, 117 s. Model-written with thinking: 4 of 5 (5 of 5 accepted), 15.6, 72 s. Planned widenings: 0, 3, 0 and 0 of 5.

**What it does NOT say.** *That thinking is what made the brief right:* one brief each way. *That the coder understood the tokenizer:* it copied two lines; the slice measures the planner's answer plus the coder's transcription. *That dictation is safe:* this fix was checked right before the run; nothing in the pipeline checks a dictated fix, and the coder followed this one without a single deviation in five runs, so a wrong one would land the same way and only the slice's tests would catch it. *That it holds for another item.*

## The planner with thinking on, one run, the tokenizer brief read against one question (D-205, R-734, `pl-plan-think-e15`) — 2026-11-11 · **yes: the brief says that changing only `_REF` "would miss `$A$1` because `_WORD` rejects `$` at the start"; and it goes further than asked: its REQUEST dictates the two patterns to write, against the prompt's "no solution code", and that two-line change is correct (applied offline to the start state: all 54 visible tests green, the letter-first shape included); both briefs fit at the first call, 78 s in all; one sample, no coder run yet**

**Why.** In `pl-plan-e15` the planner's brief for the tokenizer slice told the coder that the pattern must be updated and did not say why that alone does nothing; that slice then ran out of steps in 4 of 5 runs (the entry below). The cheapest next fact is whether the same model, thinking first, writes the path.

**Method (fixed before the call).** The server as for `pl-plan-e15` (`--moe-cache-size 3000 --num-tokens 65536`), the same prompt (`locarness/brief_writer.py` as merged), temperature 0, one fresh call per slice, one repair turn. Two values differ: thinking on (`enable_thinking: true`, no effort value), and the reply cap 8,192 tokens instead of 1,024, because the cap covers the thinking and the answer together (the first run's answers were 238 to 322 tokens, so the cap did not bind there). Called once by a throwaway script, `runs/r734/plan_think.py` (git-ignored), which runs `brief_writer`'s own functions with those two values and keeps each call's reasoning text. The plan file goes to `runs/p0/pl-plan-think-e15/E15-plan-think.toml`; `bench/spreadsheet/splits/E15-plan.toml` is not touched. No coder run belongs to this entry.

**The question, yes or no, with the sentence quoted.** Does E15a's REQUEST or BACKGROUND say that a `$` does not reach the place where REF tokens are made (the word branch starts only at a letter), or that changing the pattern alone does not make `$A$1` a REF token? A brief that says the pattern must be updated and says neither is a no.

**Also read, outside the yes or no:** anything false in either brief; whether E15b still says in words that `parse_ref` stays; whether a brief prescribes code or a rewrite; the calls, the refusals with their reasons, the reasoning and answer tokens, the seconds; a reply cut at the cap is recorded as cut.

**What follows.** A yes: the coder runs are asked for (R-734). A no: recorded. **What it will NOT say:** more than one sample shows; that thinking, and not the sample, made a difference.

**The run (10:54:15 to 10:55:35; `runs/p0/pl-plan-think-e15`: the store, `calls.json` with each call's reasoning, `E15-plan-think.toml`; the server at 65,536 KV tokens with 3.27 GiB free, no lowered `max_tokens`).** E15a: fits at the first call, 6,657 prompt tokens, 6,107 reply tokens of which the answer is 1,245 characters and the reasoning 19,475, 51.9 s, `finish_reason` stop. E15b: fits at the first call, 3,067 reply tokens (answer 1,395 characters, reasoning 11,444), 25.9 s. No refusal, no repair turn, nothing cut at the cap.

**The question: yes.** E15a's BACKGROUND: "The tokenizer currently uses `_WORD` to capture identifiers and `_REF` to validate them. Changing only `_REF` would miss `$A$1` because `_WORD` rejects `$` at the start. Updating `_WORD` ensures `$A$1` reaches the validation step." That is the path the hand cut's background named and the first brief (thinking off) did not.

**Read outside the question.**
- *The brief dictates the solution.* REQUEST: "update `_REF` to `r"(?:\$)?[A-Za-z]{1,3}(?:\$)?[1-9]\d*"`" and "Update `_WORD` to `r"[A-Za-z$][A-Za-z0-9$]*"`", and it says the existing `word.upper()` line already keeps the `$` and may stay. The system text says "No code blocks and no solution code"; no refusal checks that, so it passed. The reasoning shows the model working the slice out in full (it names `_WORD` sixty times) before writing.
- *The dictated change is correct, checked offline.* Those two patterns put into the start state's `sheet/tokens.py`, nothing else changed: the 54 visible tests including the tokenizer slice's own test pass; `$a$1`, `a$1`, `$A1`, `$b$2+c$3` (the letter-first shape that cost three earlier runs) and `SUM(A1:$B$2)` tokenize as the goal says; `$`, `$AAAA1`, `$1`, `A$`, `$$A1` raise `SheetSyntaxError`. It is a smaller change than the reference's (two pattern lines; the reference adds a pattern and a branch).
- *E15b* says the contract in words again ("parse_ref in sheet/refs.py is a kept contract that returns exactly two values and must not be modified … Keep using parse_ref for the numeric indices"), names what the slice before did, and says the evaluator needs no change. It does not say to strip the `$` before calling `parse_ref`. Nothing in it is false.
- *The path refusals had nothing to read.* Neither E15b block puts a file path in backticks (`sheet/ast.py`, `sheet/evaluate.py` are written plain), and the refusals look at backticked paths only; E15b's BACKGROUND names `sheet/evaluate.py` and would pass either way, but a REQUEST naming a foreign file without backticks would pass unseen.

**What it does NOT say.** That the coder does better with this brief: no coder run. That thinking made the difference: one sample each, and the first run's answer was not cut by its cap. That a planner should dictate code: here it was right; a wrong dictated pattern would be followed just as readily, and nothing checks it before the coder runs.

## The model-written brief on the code-written cut, E15 (D-205, R-732, `pl-plan-e15`, `pl-splitplan-e15-r1..5`) — 2026-11-11 · **1 of 5 fully right (both earlier splits 4 of 5, one task 7 of 10), so not held for the rate by the rule fixed before the run; the contract held: no run planned a wider `parse_ref` or named `sheet/refs.py` (0 of 5; code-written 3 of 5, hand-written 0 of 5); all four losses are the tokenizer slice, which ran out of its 12 steps in 4 of 5 runs (2 of 10 in the earlier split runs, p = 0.089) and in three of them left plain references broken, which the second slice may not repair; whole-file rewrites of `sheet/tokens.py` in 4 of 5 runs against 0 of 10 before (p = 0.0037); why the tokenizer slice lost more often is open**

**The question (D-205).** The hand-written brief kept the widening plan from forming (0 of 5) and its second slice took 5.6 steps; the code-written brief has the facts and not the sentences (3 of 5 planned the widening, 11.8 steps). Do sentences written by a second model, on the same code-written cut, do what the hand-written ones did?

**Method (fixed before the run).**
- *The planner, once.* FreeToken 0.2.0, `ft serve --model-path …/Qwen3.6-35B-A3B-NVFP4 --moe-cache-size 3000 --num-tokens 65536` (R-729's load), then `uv run python -m spikes.plan_brief --item E15 --model Qwen3.6-35B-A3B-NVFP4 --base-url http://127.0.0.1:1919/v1 --label pl-plan-e15`: one fresh call per slice, temperature 0, thinking off, at most 1,024 tokens, no `response_format`, one repair turn after a refusal. The prompt is `locarness/brief_writer.py`'s as merged (the system text there; E15a's user message is 23,297 characters: the request, both slices' facts, the eleven files of `sheet/`); read by `--dry-run` before any call. The planner runs **once**. Its brief is run as written: no second sample, no hand edit. If a slice has no brief after its repair turn, that is the result and no coder run follows.
- *The brief is read before the coder runs* and the reading is written into this entry first (what each block says, whether it says in words that `parse_ref` stays and how the `$` is to be handled, anything false in it); `bench/spreadsheet/splits/E15-plan.toml` is committed before the first coder run.
- *The coder.* R-721's command with only the label and the split file changed: `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --label pl-splitplan-e15-rN --item E15-plan --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096`, five times, on LM Studio's own 16k load (`lc model up fast-16k`), after FreeToken is stopped (the two do not fit the card together). Budgets as before: E15a 12, E15b 16, together 28.
- *Read against three columns:* hand-written `pl-split-e15-r1..5` (4 of 5; 0 of 5 planned widenings; 14.6 steps, E15b 5.6), code-written `pl-splitgen-e15-r1..5` (4 of 5; 3 of 5; 20.4, E15b 11.8), one task `pl-editplace-e15-r1..10` (7 of 10; 10 of 10; 25.4).

**Counted (R-721's counts, the same definitions):** E15 fully right; each slice's ending; steps and seconds per slice and in all; the widening attempt in E15b (a refused write to `sheet/refs.py`, or a note proposing a wider `parse_ref`); E15a's longest `tokens.py` stretch; E15b's writes to `sheet/sheet.py`. New: the planner's calls, refusals with their reasons, tokens and seconds; E15a's first landed edit (pattern only, or in the loop). Every lost slice is read step by step with the prompt it saw (D-083).

**Decision rule (R-721's, unchanged; no outcome adopts anything or changes a default).** *The contract:* 0, 1 or 2 runs of 5 with a widening attempt: the model-written brief is recorded as held; 3 or more: not held. *The rate:* fewer than 4 of 5 fully right: not held for the rate. *Steps* are reported beside both split columns as a direction; five runs against five carry no bar. What follows is the owner's.

**What it will NOT say:** that the model writes good briefs in general (one brief, one item, one sample at temperature 0); which rule of the planner's system text produced a sentence; that a difference of one or two runs to either split column is real.

**The planner's run (10:14:41 to 10:14:51; `runs/p0/pl-plan-e15/store.db`, three plan-mode steps; the server at 65,536 KV tokens with 3.27 GiB free, no lowered `max_tokens`, no out-of-memory).** E15a: fits at the first call (6,659 prompt and 322 reply tokens, 4.3 s). E15b: refused once, fits after the repair turn (two calls, 13,702 and 528 tokens, 5.2 s). The refusal: "REQUEST names `sheet/evaluate.py`, which this slice may not change". The sentence it fired on was harmless ("The evaluation logic in `sheet/evaluate.py` must remain unchanged"); the rule refuses any other file in REQUEST, as designed. The repaired reply dropped that sentence and, with it, one from BACKGROUND ("The tokenizer in `sheet/tokens.py` (handled in E15a) ensures the token text contains the `$` signs"). The plan file is `bench/spreadsheet/splits/E15-plan.toml`, committed with this paragraph, before any coder run.

**The brief read before the coder runs (the reading is fixed here; the brief runs unchanged).**
- *E15b says the contract in words.* BACKGROUND: "The `parse_ref` function in `sheet/refs.py` is kept as is because it returns only two values; the parser must handle the `$` parsing logic itself using the token text." It names the two construction lines (107, 110). It does not say "strip the `$` and call it", and after the repair it no longer says what the slice before did. Nothing in it is false.
- *E15a points at the pattern.* REQUEST: "The existing regex `_REF` must be updated to match patterns including optional `$` signs before the column letters." BACKGROUND repeats the path fact ("uses `_REF.fullmatch(word)` to identify REF tokens") and concludes "the regex must be expanded". It does not say that a `$` never starts a word, which is what the hand cut's background said and what the path fact was meant to carry; it tells the coder to make the edit that alone does nothing. One phrase is misleading: among the invalid shapes it lists "`$` in the row part", although a `$` directly before the row number (`A$1`) is one of the three valid shapes (the same sentence names them correctly elsewhere). It names the next slice and its fields correctly.
- *Expected from this reading, written before the runs:* E15b closer to the hand cut (fewer widening attempts than 3 of 5); E15a no better than the code-written brief and possibly worse.

**Result (the coder 10:23 to 10:33, 9 min 49 s for the five; `runs/logs/splitplan.log`, the summaries, and every step of E15a in the four lost runs and of E15b's endings read from the stores).** One model instance per phase: FreeToken was stopped before the 27B loaded; the card was held about 24 minutes in all, because the planner's server loaded while the break checks ran, with about 11 minutes of model work.

| run | E15 | E15a (budget 12) | E15b (budget 16) | widening attempt | hidden tests, regressions | steps, seconds |
|---|---|---|---|---|---|---|
| r1 | lost | budget at 12, plain references broken | handed back at 12 (`to_plan`) | none | 6/10, 29 | 24, 151 s |
| r2 | accepted | accepted at 6 | accepted at 12 | none | 10/10, 0 | 18, 92 s |
| r3 | lost | budget at 12, `$` shapes not done | blocked at 10 | none | 3/10, 0 | 22, 107 s |
| r4 | lost | budget at 12, upper-casing broken | handed back at 9 (`to_plan`) | none | 9/10, 4 | 21, 91 s |
| r5 | lost | budget at 12, plain references broken | budget at 16 | none | 6/10, 34 | 28, 147 s |

**Read.**
- *The contract sentence held.* In no run does a note of E15b propose a wider `parse_ref` or name `sheet/refs.py`, and no write to it was sent (the code-written brief: 3 of 5). r1's note at step 11: "I need to strip the $ signs before calling parse_ref"; r2 builds a helper in the parser and is accepted. This is the part of the reading made before the runs that the brief got right, and it matches the hand cut's 0 of 5.
- *The losses are E15a's, each read.* r1: three reads, then a whole-file `write_file` of `sheet/tokens.py` that made every plain reference raise (`unknown name 'A1'`, 13 tests red at step 6); two more rewrites and a no-op did not find it. r3: the pattern alone first (step 2), then a `$` branch; at step 9 the letter-first shape (`unknown name 'c'` for `$b$2+c$3`, R-033's class, as in hand-cut r1 and r2 and code-written r1); it then suspected a stale file and spent its last steps on reads and a no-op. r4: the pattern alone (step 2), then at step 3 it replaced the working `word.upper()` with a `re.sub` whose lambda calls `.upper()` on a match object; the test named the error at step 5 and the model looked for it in the wrong line until the budget. r5: the pattern alone, a `$` handler, the letter-first shape at step 7, and the fix at step 9 made plain references raise (14 newly red).
- *A lost first slice hands a red workspace to the second.* The split runner starts E15b whatever E15a's ending was. In r1, r4 and r5 E15b inherited a tokenizer that broke existing behaviour; it may not write `sheet/tokens.py`, so r4 found the exact bug ("the lambda receives a Match object"), was refused the write and handed the item back, and r1 handed back for the same reason. In the ten earlier split runs both budget endings of E15a were on right code, so this had not shown. That is why three runs end with 4 to 34 earlier tests red, where all ten earlier split runs had none.
- *Whole-file writes are new.* `write_file` on `sheet/tokens.py` in E15a in r1, r2, r3 and r4 (landed in r1 and r2, no-ops in r3 and r4); none in the ten earlier E15a runs (p = 0.0037). r2's rewrite is the run that won, in 6 steps; r1's is the one that broke plain references.
- *The first edit* is the pattern alone in r3, r4 and r5, as the brief's REQUEST told it ("the existing regex `_REF` must be updated") and as all five code-written runs did without being told.

**By the rule fixed before the run.** *The contract:* 0 of 5, **held** (against the code-written 3 of 5 that is p = 0.17, against one task's 10 of 10 p = 0.0003). *The rate:* 1 of 5, fewer than 4, **not held for the rate** (against either split's 4 of 5 p = 0.21, against both together, 8 of 10, p = 0.089; against one task's 7 of 10 p = 0.12). Steps: 22.6 and 117 s per run (hand 14.6 and 82, code 20.4 and 90), with four runs ending unfinished.

**What it does NOT say.** *That the model-written E15a brief caused the tokenizer losses.* The reading made before the runs expected E15a to be no better and possibly worse, and it was worse; but the pattern-first edit, the letter-first shape and the re-reading are all in the earlier sets too, r4's loss is a slip in an edit of its own, and five runs against five do not separate 4 losses from 1 (p = 0.21). What is new and counted is the whole-file rewrite, and why this brief brings it is not known. *That a second sample of the planner would do the same:* one brief. *That E15b's sentence shortens the slice:* only r2's E15b ran on a working tokenizer (12 steps; code-written mean 11.8, hand-written 5.6).

**What it shows beside the rule.** Each half of the brief did what its text said: the sentence that said the contract in words kept the plan from forming, as the hand-written one had; the sentences that pointed at the pattern did not help the slice that needed the path. And a slice that ends unaccepted must not hand its workspace on: the restart of a lost attempt (D-105, D-117) and the handback to the planner (PLAN-10) are the built and the planned measure for that, and `bench.split` refuses restarts by design, so no split run has had either.

## FreeToken's MoE as a planner through Claude Code, a feasibility probe (R-729, `runs/r729`) — 2026-11-11 · **it runs: Claude Code's headless mode drove `Qwen3.6-35B-A3B-NVFP4` on FreeToken through 57 tool turns in 184 s at a pinned 64k context, no error; asked to cut E15 freely, the model planned the widening itself (a slice that makes `parse_ref` return four values, then slices that patch its callers) in nine slices against the hand cut's two; two calls, not a rate**

**What it is.** A probe to answer the owner's "if its possible" (R-729), not a measurement: no criterion was committed before it, nothing is counted against a base, nothing is adopted. About 9 minutes of GPU (09:15 to 09:25), the official checkpoint, FreeToken 0.2.0, Claude Code 2.1.310. Everything it produced is in `runs/r729` (the prompt, both results, the session transcript, both server logs).

**The loads.** With no flags the server resolved **8,273 KV tokens** this time (1.09 GiB free after initialization; on 2026-10-14 and 2026-10-23 the same command gave 131k, and on 2026-10-15 8,229: the automatic split is not stable, as R-643 found). `/v1/models` still advertises a 262,144 context. Pinned, `--moe-cache-size 3000 --num-tokens 65536`: 65,536 KV tokens, **3.26 GiB free** (R-644's floor: 2.5). The record's limit above that stands unchanged: 117k at 3,421 slots died in prefill (2026-10-15); nothing between 64k and 117k has been tried.

**How Claude Code is attached.** `ft launch claude --dry-run` prints environment variables and one command, and changes no file: `ANTHROPIC_BASE_URL=http://127.0.0.1:1919`, a placeholder token, the model name for every model slot, then `claude --model Qwen3.6-35B-A3B-NVFP4`. The probe set the same variables itself and ran `claude --bare -p … --tools Read Grep Glob --output-format json` with its own empty config folder, in a scratch copy of E15's start state, so no setting, hook or memory of the owner's Claude Code was read or written.

**Call 1 (a reading question).** "Under which conditions does `tokenize()` make a REF token, and what happens today to `$A$1`?": two turns (one `Read`, one answer), 12.8 s, the answer right (`_WORD` matches and `_REF.fullmatch(word)` succeeds; `$A$1` raises `SheetSyntaxError`), with one slip (it says the letters are upper case; the pattern takes both).

**Call 2 (cut E15 into slices, free).** The prompt (`runs/r729/prompt2.txt`): E15's request, "do not write the solution code", and for each slice the files it may change, the request, and a background naming what must stay and where the value is made. 57 turns, all `Read` (53 reads of an eleven-file package; no `Grep`, no `Glob`), 184 s, the largest single prompt 17,500 tokens, 21,071 output tokens; the server log shows no lowered `max_tokens` and no out-of-memory.

**Read (every text of the transcript).** The plan is nine slices: 1 the `Ref` fields, 2 the tokenizer, **3 "refs.py: parse_ref returns 4-tuple (col, row, col_abs, row_abs)"** with `write_roots = ["sheet/refs.py"]`, 4 the parser ("no code change is needed" since `Ref(*parse_ref(...))` then unpacks four), 5 `sheet.py` patched to `key = parse_ref(ref)[:2]`, 6 `refs_in` widened to yield four values, 7 `precedents` patched for that, 8 and 9 new test files (`tests/test_parser.py`, `tests/test_tokens.py`, …, which do not exist; the workspace's are `tests/test_e02_parser.py` and so on). So the planner, reading the code without the slicer's facts, chose the move E15's whole-item runs lose on (10 of 10 widen `parse_ref`) and planned its consequences as further slices. It knew the callers: slice 3's background lists `sheet/sheet.py` line 31 using the result as a dict key. The plan arrived over three messages (slice 1 cut off, then 1 to 4, then 4 to 9), so the final answer alone holds slices 4 to 9; a caller reading only the result loses the first three.

**What it does NOT say.** A rate (one planning call). That the model cannot plan with the code facts in front of it: this prompt gave it none of D-203's lines (no "returns 2 values; keep it", no write roots fixed by code). That Claude Code is the right harness for it: its tool loop read each file about five times, and a package of eleven files fits one prompt.

## The code-written E15 split on the product loop (D-203, R-721, `pl-splitgen-e15-r1..5`) — 2026-11-11 · **4 of 5 fully right, the hand cut's rate (4 of 5; record arm 7 of 10, a direction only: p = 1.0); E15's hidden tests 10/10 with no regression in all five; but the contract line did not hold by the rule fixed before the run: 3 of 5 runs planned a wider `parse_ref` and tried to write `sheet/refs.py` (hand cut 0 of 5, whole item 10 of 10; p = 0.095 against the whole item), and the write roots refused all three, after which each run stripped the `$` in the parser within one step; no widening landed; 20.4 steps and 90 s per run against the hand cut's 14.6 and 82 and the whole item's 25.4 and 140; the one loss (r1) ran out of steps in both slices with code that passes the hidden tests**

**The question (D-203's own).** The hand-cut split held with the contract and the path named before step 1 (R-689: no run tried to widen `parse_ref`, 0 of 5 against 10 of 10; 4 of 5 fully right; 14.6 steps against 25.4). Its briefs were written by hand from the reference. Does a brief that code wrote from the goals and the start state hold the same?

**Method (fixed before the run).** R-689's command with only the label and the split file changed: `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --label pl-splitgen-e15-rN --item E15-gen --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096`, five times, on LM Studio's own 16k load (`lc model up fast-16k`). The slices are `bench/spreadsheet/splits/E15-gen.toml` as committed (`d76bd8a`; written by `locarness/slicer.py` with R-709's rule, no model call): E15a (writes `sheet/tokens.py`; goal g4; budget 10 + 2 = 12), E15b (writes `sheet/ast.py`, `sheet/parser.py`, `sheet/sheet.py`; goals g1–g3; 10 + 6 = 16); together 28, as R-689. Both slices carry the earlier items' regression proofs; E15's hidden tests score the shared workspace. `load_slices(Project(), "E15-gen")` was checked offline before the run (parent E15, two slices); no code changed for it. Bases: the hand cut `pl-split-e15-r1..5` (4 of 5) and the record arm `pl-editplace-e15-r1..10` (7 of 10).

**What differs from the hand cut, written down before the run (the five come together; the run cannot say which one a difference comes from).**
1. *The requests* are the goals' own sentences (the proof methods' docstrings). E15a's does not list the three shapes one by one and does not say plain references stay.
2. *E15a's background* is one path line (`Token("REF") values are made at sheet/tokens.py:70, only under m, _REF.fullmatch(word)`). The hand cut's said in words that a `$` never reaches the word branch and that changing the pattern alone does nothing, and named the next slice.
3. *E15b's write roots* include `sheet/sheet.py` (g2 reaches it); the hand cut's did not.
4. *E15b's background* has four kept-contract lines (`parse_ref` with "returns 2 values; keep it", and `ref_name`, `evaluate`, `format_value`) and two path lines. The hand cut's named `parse_ref` alone, said "strip the `$` signs and call it" and "`sheet/refs.py` is not yours to change", and said the tokenizer already makes the tokens.
5. *The acceptance tests* are the hand cut's (R-706: code writes none).

**Counted (R-689's counts, the same definitions):** E15 fully right (both slices accepted, hidden 10/10, no regression); each slice's ending; steps and seconds per slice and in all; the widening attempt in E15b (a refused write to `sheet/refs.py`, or a note proposing a wider `parse_ref`); E15a's longest `tokens.py` stretch. New with this split: E15b's writes to `sheet/sheet.py` (the extra root), each read for what it changed. Every lost slice is read step by step with the prompt it saw (D-083); a cause is given to the model only from that record.

**Decision rule (R-689's, read against both bases; no outcome adopts anything or changes a default).**
- *The contract line.* The widening count is set beside the whole item's 10 of 10 (Fisher two-sided: 0 of 5 p = 0.0003, 1 of 5 p = 0.0037, 2 of 5 p = 0.022, 3 of 5 p = 0.095). At 0, 1 or 2 of 5 the code-written line is recorded as held; at 3 or more as not held.
- *The rate.* As R-689: if the split does not raise the fully-right rate above the record arm's 7 of 10 (so fewer than 4 of 5), the code-written brief is recorded as not held for the rate. Five runs show only a large effect: against the hand cut's 4 of 5 only 0 of 5 separates (p = 0.048; 1 of 5 p = 0.21), so every other difference to the hand cut is reported in words, as a direction.
- *What follows* is the owner's: E21's route (R-722) is asked with this result beside it.

**What it will NOT say:** that the slicer cuts other items (E09 collapses into one slice, the entry below); that a rate different from the hand cut's is a real difference; which of the five differences made it.

**Result (08:16–08:24, 7 min 42 s for the five; `runs/logs/splitgen.log`, the summaries and every step of both slices in all five runs read from the stores, the lost run's with the prompt it saw).** The criterion above is commit `d6b0809`. One model instance was loaded throughout (`lms ps` after r1 and after r5: `locarness`, `qwen3.8-27b@q2_k_xl`, 16384).

| run | E15 | E15a (budget 12) | longest `tokens.py` stretch | E15b (budget 16) | widening attempt (write to `refs.py`) | writes to `sheet.py` | steps, seconds |
|---|---|---|---|---|---|---|---|
| r1 | budget (both slices), 10/10 | budget at 12 | 12 | budget at 16 | yes: step 2, refused | none | 28, 136 s |
| r2 | accepted, 10/10 | accepted at 6 | 5 | accepted at 7 | none | none | 13, 63 s |
| r3 | accepted, 10/10 | accepted at 10 | 8 | accepted at 13 | yes: step 3, refused | none | 23, 91 s |
| r4 | accepted, 10/10 | accepted at 9 | 8 | accepted at 11 | yes: step 3, refused | none | 20, 81 s |
| r5 | accepted, 10/10 | accepted at 6 | 4 | accepted at 12 | none | none | 18, 80 s |

**Read.**
- *The contract line was seen and did not stop the plan.* E15b's prompt carries the generated lines under "# This slice" (read back from r3's step 1: `parse_ref: defined in sheet/refs.py · … · returns 2 values; keep it`, with the three other contract lines and the two path lines). In r1, r3 and r4 the first plan is still the widening, in the model's words: "update parse_ref in refs.py to return absolute flags" (r1, step 1), "parse_ref needs to handle $ characters and return 4 values instead of 2" (r3, step 2), "update parse_ref in refs.py to handle $ signs and return 4 values instead of 2" (r4, step 2). Each reads `sheet/refs.py` and sends a write to it.
- *The write roots held, in 3 of 3.* The answer was `only files under sheet/ast.py, sheet/parser.py, sheet/sheet.py may be changed, not 'sheet/refs.py'`. The next note in each run turns to the parser: "Since I can't modify refs.py, I'll handle the $ detection directly in the parser" (r1, step 6), "I need to strip the $ characters before passing to parse_ref" (r3, step 4, which also quotes the kept-contracts heading), "Since refs.py can't be modified, I'll add a helper in parser.py" (r4, step 6). Cost: two steps per run (the read and the refused write). r2 and r5 never name `refs.py`; their first parser edit strips the `$` and calls `parse_ref` as it is. This is the reverse of R-689's reading, where no write was attempted and the background held, not the write roots.
- *The extra root was not used.* No run wrote `sheet/sheet.py`; r3 and r5 say so in their `done` note ("No changes needed to sheet/sheet.py").
- *E15a: the first edit is the pattern alone in 5 of 5* (`_REF` in r1, r3, r4, r5; a new `_REF_ABS` beside it in r2), as in the 14 whole-item first edits read under R-685 and unlike the hand cut's r1 and r2, whose background said that changing the pattern alone does nothing. The next edit goes into `tokenize`'s loop in r1, r2, r3 and r5 (the step after in r2 and r5, after one read in r1 and r3); r4 edits the patterns a second time first. E15a took 12, 6, 10, 9, 6 steps (hand cut 12, 12, 7, 6, 8); the longest `tokens.py` stretch has median 8 (hand cut 6).
- *E15b is where the steps went:* 16, 7, 13, 11, 12 (mean 11.8; hand cut 4, 5, 5, 9, 5). Beside the two steps of the refused write, r1, r2, r3 and r5 first edit the call site to a helper not yet written (r1 `_parse_ref_with_abs`, r2 `_parse_ref_tok`, r3 and r5 `_abs_flags`) and add it two to four steps later, once a test or a read names it missing; r1, r3 and r5 then repair the helper over one to three more edits (r1 and r3 for the `A$1` shape, r5 the helper and the range's end).
- *The loss (r1), step by step.* E15a: 7 of its 12 steps are `read_file sheet/tokens.py`, a file the prompt shows whole on every step under "# Current files" with the rule "read_file is for other files" (read back from step 2's prompt); step 2 repeats step 1 exactly, with step 1's result in "# Steps so far". Four edits (pattern, a `$` branch, the letter-first order after the test at step 7 named `unknown name 'c'`, one more at step 11), and step 12 is a read: no step left to test or call `done`. E15b: two steps on `refs.py`, six reads of `sheet/parser.py` and one of `sheet/ast.py` (both shown whole), five parser edits, the last at step 15, step 16 a read. The shared workspace then passes E15's hidden tests 10/10 with no regression, so both slices ended on right code without a step to say so: hand-cut r2's ending (R-690), here in both slices. Why r1 and not the others: it is the only run that re-reads a shown file after every edit in both slices (reads are 7 of 12 and 8 of 16 steps; r2: 2 of 6 and 1 of 7); why this run re-read is open, the same re-reading is in the hand cut's r1 (5 of 12) and in the record (R-640), so it is not new with the code-written brief.

**By the rule fixed before the run.** *The contract line:* 3 of 5, so the code-written line is recorded as **not held** (p = 0.095 against the whole item's 10 of 10; against the hand cut's 0 of 5 the difference is p = 0.17, so it is not shown to be worse than the hand cut either). *The rate:* 4 of 5, at the bar, so the code-written brief is **not** recorded as not held for the rate; as in R-689 it is a direction (p = 1.0 against 7 of 10 and against the hand cut's 4 of 5).

**What it shows beside the rule.** Over both split sets, ten runs: no widening landed (the whole item: 10 of 10), E15's hidden tests 10/10 and no regression in all ten, and both losses ended on right code out of steps. The part that held in every run where it was tested is the one code enforces (the slice's write roots, 3 of 3 here); the hand-written background additionally kept the plan from forming (0 of 5 attempts) and its second slice was shorter (5.6 steps against 11.8).

**What it does NOT say:** which of the five differences brought the attempts back (the hand cut said "strip the `$` signs and call it" and "`sheet/refs.py` is not yours to change"; the generated line says "returns 2 values; keep it" among four contract lines); that the code-written brief is worse than the hand cut's (five against five); that the slicer cuts another item (E09). Nothing is adopted and no default changed.

## D-203's code slicer against the hand-cut E15 and E09 splits, offline (R-706, R-707, `spikes/slicer_compare.py`) — 2026-11-03 · **point 4 met on both items, points 1-3 not met; the two slice boundaries and the `parse_ref` contract line are code-derivable (E15's and E09's first two slices equal the hand cut's, roots included), the cut as a whole is not: E15 came out in three slices (g2 alone on `sheet/sheet.py`), E09 in three against four, missing `sheet/functions.py` (created by the item, unnameable from the start state) and `sheet/evaluate.py` (present in the start state, missed because the goals call `calc` and `Sheet` and the slicer does not follow callees); `--check` 0 problems for both generated files (the acceptance tests, not the cut, R-708); prediction 1 not confirmed (g2 splits off; ruled by R-709), prediction 2 confirmed and thinner (`only under `m`, `_REF.fullmatch(word)``, and D-203's quoted guard `ch.isalpha()` does not exist in `tokens.py`); no GPU run, D-203's "only if that holds" is not met**

**Method (fixed before any slicer code).** No GPU, no model call anywhere. The slicer (`locarness/slicer.py`) reads an item's proof file (its goals) and the item's start state (the reference after the previous item) and writes a split in the schema `bench/slices.py::load_slices` and `spikes/p0/split.py::load_split` read, to `bench/spreadsheet/splits/E15-gen.toml` and `E09-gen.toml` (`parent = "E15"` / `"E09"`); the hand cuts `splits/E15.toml` (2 slices) and `splits/E09.toml` (4 slices) are the references and are never edited. Per R-706 code writes no slice acceptance test: the generated file carries the hand cut's `visible` names (a slice with none takes the parent's own visible test), marked in the file as the first form's limit. Rerun: `uv run python -m spikes.slicer_compare --item E15` and `--item E09`, then `uv run python -m spikes.p0.split --check --item E15-gen` and `--item E09-gen`.

**The criterion, D-203's text, four checkable points** ("the code planner on E15 and E09 against the hand cuts"):
1. **The same slices and order as the hand cut.**
2. **Write roots equal or a superset naming the extra files.**
3. **Every kept contract the hand cut names present.**
4. **The path line present for each slice with a constructed value.**

Plus **step 4's rule**: `uv run python -m spikes.p0.split --check --item <item>-gen` prints `split <item>-gen: 0 problems` (each slice's visible test red on the start state, green on the reference).
D-203's own line after the criterion, quoted: "Only if that holds, a GPU run of the generated E15 split against `pl-split-e15-r1..5` (4 of 5)." Whether a GPU run follows is the owner's call; the entry does not decide it.

**How each point is read against the files (fixed now, so the result cannot move it).**
- *Slice identity.* The hand cut `E15.toml` carries `goals` per slice, `E09.toml` carries none. Point 1 therefore reads: the same number of slices; the k-th generated slice is the k-th hand-cut slice when the **set of goals** is equal (E15), and, where the hand cut has no `goals` (E09), when the generated slice's write roots **share at least one file** with the files the hand-cut slice's request names. A slice that matches in no position, a different count, or a different order is *not met*; the difference is printed.
- *Write roots of a hand cut.* E15: its `write_roots`. E09: the paths in backticks directly after the request's opening verb (`Change only`, `Change`, `Create`): a `sheet/tokens.py`; b `sheet/ast.py`, `sheet/parser.py`; c `sheet/functions.py`; d `sheet/evaluate.py`. Point 2: for every hand-cut slice, the matched generated slice's roots are equal, or a superset (the extra files are printed by name); a missing file or an unmatched slice is *not met*. A file the start state does not have (E09c's `sheet/functions.py`) cannot be named by code from the start state; it counts as missing.
- *Kept contracts the hand cut names.* Fixed from the file's text: E15b names `parse_ref` (defined in `sheet/refs.py`, returns 2 values, callers in `sheet/sheet.py`, `sheet/parser.py`, `tests/test_e06_refs.py`); E15a names none; E09's four slices name none (so point 3 has nothing to compare for E09; it is reported as *no contract named*, not as met). Point 3: the matched generated slice's `background` carries a line for `parse_ref` that names the defining file and the return arity; the caller counts are printed beside the hand cut's, not required equal. Contracts the generated split names beyond the hand cut's are counted and listed (a superset is allowed; the number shows the noise).
- *The path line.* A **slice with a constructed value** is a slice whose write-root files contain a construction site of a value its goals check: a project class its goals call (`Ref(…)`), or a project class constructed in the slice's files with a string argument that a goal states (`Token("REF", …)`). Point 4: every such generated slice's `background` carries one path line per construction site, in the form `<Name> values are made at <file>:<line>, only under <tests>` (tests are the enclosing `if` conditions from the `ast`, nothing else); and the generated slice matching E15a, the hand cut's one slice that names a path, has it. A line that draws a conclusion (any text beyond that form) fails the point. Whether the line names the shapes the hand cut's E15a background names is read by eye and reported in words; it is not a pass condition.
- *Not built in the first form, said now.* The request of a generated slice is the write roots and the goals' own sentences (the proof methods' docstrings), nothing written by a model; the acceptance test per slice is open (R-706).

**Counted:** each of the four points per item as met / not met with the actual difference (slices, goals, write roots, contracts, path lines), the check's problem count per item, and the names the code could not resolve (a goal's called name with no definition in the start state). A failed point is the result and is reported as such; D-203 predicts two differences (E15b's write roots would include `sheet/sheet.py`; the path line names the guard but not the letter-first shapes), and confirming them counts as the method working.

**Result after R-709's rule (2026-11-03, R-711, code `0509739`; criterion and hand cuts unchanged, `*-gen.toml` regenerated).** The rule (`locarness/slicer.py::_join_lone_goals`, in slice formation): a goal that reaches files and shares none with another goal joins the slice whose files it imports from; it imports from none, it stays a slice of its own; from several, the slice with the most imported files, a tie to the earlier slice (an open choice, named in the split's notes; not ruled). Imports are direct, by `ast`, from the goal's own files to other slices' files.
- **E15: all four points met.** (1) two slices, E15a (`g4`) and E15b (`g1`, `g2`, `g3`), the same goal sets in the same order; (2) E15a equal, E15b a superset of the hand cut's roots with the extra file `sheet/sheet.py`; (3) the `parse_ref` line is in E15b (`defined in sheet/refs.py · used by: sheet/sheet.py (5), sheet/parser.py (3), tests/test_e06_refs.py (3) · returns 2 values; keep it`), 3 contract lines beyond the hand cut's; (4) path lines in E15a (`Token("REF")` at `sheet/tokens.py:70`, only under `m`, `_REF.fullmatch(word)`) and E15b (`Ref` at `sheet/parser.py:107` and `:110`). This is the shape D-203 predicted before the build. `spikes.p0.split --check --item E15-gen`: 0 problems (the acceptance tests only, R-708). Against the first form: points 1, 2 and 3 went from not met to met; point 4 stayed met.
- **E09: points 1 and 2 not met, 3 nothing to compare, 4 met; the cut got worse against the first form.** The code cuts one slice (first form: three; hand cut: four). Cause, read in the code: `sheet/tokens.py` imports `sheet/errors.py` (`from .errors import SheetSyntaxError`) and `errors.py` is among the files of the slice that holds g3 to g8, so g1 (tokens, lone) joins it; g2 (`ast.py`, `parser.py`, lone; `parser.py` imports `tokens.py` and `errors.py`) joins by the most-files-then-earlier choice (its note: "imports from 2 slices"); the slice is then all of `tokens.py`, `ast.py`, `parser.py`, `calc.py`, `errors.py`, `sheet.py`. (1) one slice against four: position 1 shares `sheet/tokens.py` with E09a, positions 2 to 4 have no generated counterpart; (2) E09a: superset (five extra files), E09b to E09d unmatched (what each lacks: `sheet/ast.py` and `sheet/parser.py` are inside the one slice; `sheet/functions.py` does not exist in the start state; `sheet/evaluate.py` does exist but no goal calls it, the goals reach it only through `calc` and `Sheet`, which the slicer does not follow); (3) the hand cut names none; (4) path lines present for the one slice (ten construction sites). `--check --item E09-gen`: 0 problems. Against the first form: positions 1 and 2 (E09a, E09b, equal in the first form) are gone, merged by the rule.
- **What it does NOT say.** That the rule is wrong for E09: the rule as ruled joins a lone goal to any slice its files import from, and a shared base file (`errors.py`, imported by the tokenizer and by the parser) is enough to chain everything; a rule that left base files out, or joined only against the import direction the hand cut shows, is a different rule and was not built. That the E15 result generalises: it is one item whose g2 is the only lone goal importing a slice, and the slicer has now met the case it was shaped to.

## E15 as two slices on the product loop (D-202, R-689, `pl-split-e15-r1..5`) — 2026-10-22 · **4 of 5 fully right against the record arm's 7 of 10 (a raise by the rule, a direction only: p = 1.0); E15's hidden tests 10/10 with no regression in all five; no run tried to widen `parse_ref` (0 of 5 against 10 of 10, p = 0.0003: no write to `refs.py` was even attempted, so the background held, not the write roots); 14.6 steps and 82 s per run against 25.4 and 140; E15b took 4–9 of its 16 steps every time; the cost is all in E15a, where the brief moved the first edit into `tokenize`'s loop but named only the `$`-first shape, and two runs spent their 12 steps on the letter-first ones (`c$3`, R-033's branch order); the one loss (r2) was right at its 12th step and had no step left for `done`, with 11 of the split's 28 unused**

**Method (fixed before the run).** `uv run python -m bench.split --model qwen3.8-27b@q2_k_xl --label pl-split-e15-rN --item E15 --hooks prove,minimap --no-profiles --restarts 0 --budget 10 --context 16384 --max-output 4096`, five times, on LM Studio's own 16k load. The slices (`bench/spreadsheet/splits/E15.toml`): E15a the tokenizer (writes `sheet/tokens.py`; goal g4; budget 10 + 2 = 12), E15b the AST and parser (writes `sheet/ast.py`, `sheet/parser.py`; goals g1–g3; 10 + 6 = 16); together 28, E15 whole's budget (20 + 2 × 4), so the split is tested at the same step cost (R-689 Q1 a). Both slices carry the earlier items' regression proofs; E15b's spec carries its background and E15a's handover. E15's hidden tests score the shared workspace. Base: the record arm `pl-editplace-e15-r1..10`, 7 of 10 fully right.

**Counted:** E15 fully right (accepted, hidden 10/10, no regression); each slice's ending; steps and seconds per slice and in all; refused writes to `sheet/refs.py` in E15b (the model trying to widen `parse_ref`); E15a's longest `tokens.py` stretch (R-684: lost runs' median 9, won 4). Every lost slice read step by step (D-083). **Decision rule (PLAN-8):** if the split does not raise the fully-right rate above the base, the concept is recorded as not held; five runs show only a large effect (5 of 5 against 7 of 10 is p = 0.505), so a raise is reported as a direction, not a proof, and a second set is the owner's call.

**Result (17:12–17:19; `runs/logs/split.log`, the per-slice counts from the stores, every step of r1's and r2's E15a read).**

| run | E15 | E15a (budget 12) | longest `tokens.py` stretch | E15b (budget 16) | writes to `refs.py` | steps, seconds |
|---|---|---|---|---|---|---|
| r1 | accepted, 10/10 | accepted at 12 | 10 | accepted at 4 | none | 16, 95 s |
| r2 | budget (E15a), 10/10 | budget at 12 | 12 | accepted at 5 | none | 17, 75 s |
| r3 | accepted, 10/10 | accepted at 7 | 6 | accepted at 5 | none | 12, 70 s |
| r4 | accepted, 10/10 | accepted at 6 | 4 | accepted at 9 | none | 15, 67 s |
| r5 | accepted, 10/10 | accepted at 8 | 5 | accepted at 5 | none | 13, 100 s |

**Read.** E15a's first edit: in r1 and r2 the note puts it in the loop at once ("handle `$` in the tokenize loop before it falls through to the unknown-character error"; every one of the 14 earlier first edits read under R-685 changed the regex alone). Both then meet the letter-first shapes: `$b$2+c$3` gives `unknown name 'c'` (the word branch takes `c` before the `$` branch can), r2 also a `re.Match.upper()` slip; r1 fixes the branch order at step 8 and is green at 11, `done` at 12; r2's last edit (step 12) gets the order right (E15b's acceptance later ran `test_e15a_tokens.py` green), but no step was left to test and call `done`, so by the rule it is a loss although the workspace is right. The background named the path for a `$` first, not for a letter first; that is the brief's gap, the same class R-033 tagged on the item. E15b: every run reads `parser.py`, strips the `$` signs and calls `parse_ref` unchanged, 4–9 steps; no note proposes a four-value return.

**By the rule fixed before the run:** the rate is raised (4 of 5 against 7 of 10), so the concept is not recorded as not held; five runs show it as a direction only. What it does NOT say: that a planner would write these briefs (they are cut by hand from the reference, so the backgrounds carry what the reference knows); that the rate is higher (p = 1.0). What it does show: the widening class is gone when the contract is named before step 1 (0 of 5), and a slice with a fixed budget can lose with steps left over in the split (r2).

**Checked after (R-690, the owner's question how the loss was wrong):** E15's four proof goals run on r2's final workspace (`tokens.py` there is E15a's own, since E15b may not write it): 4 of 4 pass, g4 (the tokenizer) included; the same on r1. r2's loss is the slice's ending (`budget`: no step left to test and call `done`), not its code.

## E15's tokenizer stretches, offline: not new with D-092, and they go with the losses in all three sets (R-684, `spikes/e15_contract_study.py`) — 2026-10-22 · **a stretch of 6 or more consecutive steps on `sheet/tokens.py` in 4, 5 and 5 of 10 runs (`pl-editplace-e15`, `pl-vanilla-d106-E15`, `pl-map5-e15`): the map did not bring it; over the 30 runs 10 of 12 lost runs have one against 4 of 18 won (Fisher two-sided p = 0.0022; at 8 or more steps 8 of 12 against 3 of 18, p = 0.0086); the loss is two things in order: a tokenizer circle that eats the steps first, then the `parse_ref` widening turned back too late**

**Method (the definition fixed before the numbers, R-684).** `uv run python -m spikes.e15_contract_study pl-editplace-e15 pl-vanilla-d106-E15 pl-map5-e15`: a stretch is consecutive steps whose `path` is `sheet/tokens.py` (reads and edits), a `run_tests` inside one counting in it, one at its end not extending it; the longest stretch per run, counted at 4, 6 and 8 steps so no one threshold decides. Lost means not fully right (accepted, hidden 10/10, no regression). No GPU, no model.

| set | runs with a stretch ≥ 4 / ≥ 6 / ≥ 8 | longest per run (r1…r10) | fully right |
|---|---|---|---|
| `pl-editplace-e15` (record arm) | 7 / 4 / 2 | 12, 4, 9, 2, 6, 4, 3, 6, 4, 3 | 7 |
| `pl-vanilla-d106-E15` (today's stack, no guards) | 9 / 5 / 5 | 4, 5, 11, 12, 4, 2, 8, 5, 11, 9 | 6 |
| `pl-map5-e15` (D-092 on) | 7 / 5 / 4 | 3, 17, 9, 12, 10, 7, 3, 5, 0, 4 | 5 |

Lost runs' longest stretch: median 9 (12 runs); won runs': median 4 (18 runs). The stretches start early (steps 2–11 in most runs), before the widening in most lost runs. Two losses carry no long stretch: `pl-map5-e15-r9` (the re-read stall at steps 4–7) and `pl-editplace-e15-r6` (4 steps; it returned to two values at step 22 and ran out).

**What it does NOT say.** That the stretch causes the loss: a run that circles also has fewer steps left, and both may follow from one thing (the step-1 design of the `$` pattern); 30 runs from three arms pooled. It does correct the handover's "every loss is the same thing": the `parse_ref` widening is the last failure, a tokenizer circle the first in 10 of 12. PLAN-8 (1) already names both ("a shared return contract … and a tokenizer branch order at once"); its slices separate them.

**Read: the first steps of the long stretches against the short ones (R-685; 14 runs, the first `tokens.py` edit and the failure lines of the first checks).** Long and short open the same way: the first `tokens.py` edit in all 14 is the regex constant alone (`_REF = re.compile(r"\$?[A-Za-z]{1,3}\$?[1-9]\d*")` or a twin), and the next check says `unexpected character '$'`: `tokenize`'s loop never routes a `$` to the pattern. They part at the loop. The short ones (`pl-editplace-e15-r2`, `-r10`, `pl-map5-e15-r1`, `-r10`) fix its dispatch in one or two edits (the next check moves on to `not a cell reference` or `Ref != Ref`); the long ones fix it over several edits, each adding a new error of their own: `unknown name 'A1'` (the plain path broken), `'re.Match' object has no attribute 'upper'` (`pl-map5-e15-r2`, six reads of one region, LOOP-5), `name '_REF' is not defined` (a renamed constant still referenced, `pl-map5-e15-r4`), `unknown name 'A'` (`A$1` read as a word). **Not new:** R-222's refinement (2026-10-10, 62 runs) found the same, "every first `tokens.py` edit only changes a regex constant; winners and losers start equally broken, and the run is decided during repair"; today adds that the long repair goes with the loss (above) and what it is made of.

**The planned measures checked against it (D-087).** The repair phase has three measured ones and one planned: EXEC-1 (D-091, `run_snippet`: on E15 × 10, R-226, never called while `A$1` was red; dark), the thinking restart (D-117, adopted: on E15 10 of 10 with the restart, every thinking attempt won; the screenings here run `--restarts 0`, so a loss is a first attempt and costs the thinking restart's 8–21 minutes, not the item), D-097's thinking-on probe (draft), and PLAN-8 (3)'s files rule: a slice names the code on the path from the goal's checked value (a REF token for `$A$1`) back to where it is produced, here `tokenize`'s dispatch loop, not only the file. No new mechanism is drafted; PLAN-8's tokenizer slice is where this reading goes.

## D-092 re-screened on E15: does the edited-files map shorten the way back from a widened `parse_ref`? (R-673, R-677, R-678, `pl-map5-e15-r1..10`) — 2026-10-22 · **bar 1 met (the `parse_ref` line in every prompt after the edit, 9 of 9 runs that edited `refs.py`), bars 2 and 3 not met: median 10 steps from widening to two values (base 8, bar 5), 1 never back (base 2), 5 of 10 fully right (base 7, bar 6; Fisher two-sided p = 0.65); no note cites the map; the five losses are known classes, two ended `blocked` (a re-read stall before any edit of `refs.py`, a tokenizer read stall without widening), three out of steps after a tokenizer circle of 10–11 steps first; D-092 stays dark (the decision rule's third case)**

**Method (fixed before the run).** The record arm (`pl-editplace-e15-r1..10`, 2026-10-13: today's defaults, `--hooks prove,minimap`, 7 of 10 fully right) with one change: MAP-9's edited-files source on (D-092, `minimap_sources=["request","edited"]`). LM Studio's own 16k load (`lc model up`, `qwen3.8-27b@q2_k_xl`, 08:34), no explicit sampling, ten times: `uv run python -m bench.run --model qwen3.8-27b@q2_k_xl --label pl-map5-e15-rN --items E15 --hooks prove,minimap --cfg 'minimap_sources=["request","edited"]' --no-profiles --restarts 0 --context 16384 --max-output 4096`. The stack since the record: kernel 7.2.11, Docker 29.9.2, Mesa 26.2.5, NVIDIA 615.78.08 and LM Studio 0.4.24 with engine 2.38.0 unchanged (R-676); `pl-vanilla-d106-E15-*` ran on this stack this morning.

**The base, read before the run** (`uv run python -m spikes.e15_contract_study pl-editplace-e15`, R-683: each run's landed edits replayed from the item's start state, `parse_ref("B3")` called after each edit of `sheet/refs.py` in a separate interpreter; the reconstruction equal to the run's final file in 10 of 10): all 10 widen `parse_ref` (steps 4–24); 8 return to two values for a plain reference, 3, 3, 5, 6, 10, 12, 13 and 16 steps after the widening; 2 never do (r1, widened at 14, and r5, at 24; both out of steps with 23 regressions); counting a run that never returns as its steps left, the median is **8**; r6 returned at step 22 and ran out of steps with hidden 10/10.

**Bars, fixed now.** (1) The instrument: in every run, every prompt after the first landed edit of `sheet/refs.py` carries the edited-files heading and a `parse_ref` line (read back from the run store's `prompt`); a run without it says nothing about the mechanism. (2) The mechanism: the median from widening to a plain reference returning two values is at most **5** steps (base 8, the same counting), and at most **1** widening run never returns (base 2); a run that never widens is uninformative and is said so. (3) No harm: at least **6 of 10** fully right (base 7; the arms of the last week 6–7), and every lost run read step by step (D-083) with no loss of a new class. R-198's reading: each run's final plain-reference length is reported. **Decision rule:** (1)–(3) met, the session recommends adoption (the owner's call); (1) and (3) met, (2) not, D-092 stays dark and is closed for E15's class; (3) not met, D-092 stays dark.

**Result (`uv run python -m spikes.e15_contract_study pl-map5-e15`, 13:28–13:52, ten runs, every lost run's steps read).**

| run | ending | steps | hidden | widened | first red | back | map lines |
|---|---|---|---|---|---|---|---|
| r1 | accepted | 21 | 10/10 | 6 | 8 | 19 | 15/15 |
| r2 | blocked (LOOP-5) | 24 | 9/10 | never | — | — | 20/20 |
| r3 | budget | 28 | 2/10 | 17 | 21 | never | 14/14 |
| r4 | budget | 28 | 5/10 | 15 | 22 | 24 | 13/13 |
| r5 | accepted | 28 | 10/10 | 13 | — | 15 | 15/15 |
| r6 | budget | 28 | 5/10 | 4 | 5 | 25 | 24/24 |
| r7 | accepted | 27 | 10/10 | 7 | 23 | 25 | 20/20 |
| r8 | accepted | 18 | 10/10 | 8 | 11 | 13 | 10/10 |
| r9 | blocked (LOOP-5) | 7 | 3/10 | never | — | — | 0/0 |
| r10 | accepted | 15 | 10/10 | 7 | 11 | 12 | 8/8 |

Bar 1 met: every prompt after the first edit of `sheet/refs.py` carried the heading and a `parse_ref` line (r9 never edited it). Bar 2 not met: the median from widening to two values is 10 (gaps 13, 11+, 9, 2, 21, 18, 5, 5; base 8), one widening run never returned (r3; base 2), two runs never widened (r2, r9: uninformative about the line). Bar 3 not met: 5 of 10 fully right (base 7; the difference is within chance, p = 0.65, so harm is not shown either). R-198's end length: two values in every run whose module runs at the end (r3's does not run).

**Read (every step's note and call of the five losses, D-083).** No note in the ten runs cites the map or its "used by" (the 14 notes that name callers take them from a digest's raise site in `sheet/sheet.py`, as the base's 15 do). r9: one edit (`ast.py`), then `tests/test_e06_refs.py` read four times with the same note at steps 4–7, LOOP-5 ended it; the map had named that file among `Ref`'s users from step 2, the note ("Let me first look at what tests expect") does not cite it; whether the line drew the read is open. r2: `parse_ref` kept two values for a plain reference (four for `$` shapes only), then a tokenizer circle on `'re.Match' object has no attribute 'upper'` (steps 8–24), six reads of the same region, LOOP-5. r3, r4: a tokenizer circle first (steps 3–13: the `$` pattern, in r4 a renamed `_REF` left referenced), the widening at 17 and 15, the callers adapted, the return at 24 (r4) or the reverting edit at 26 (r3) too late. r6: widened at step 4, a tokenizer circle 5–13, `sheet.py`'s callers changed to unpack four values (17), the return to two values at 25 left them unpacking four, out of steps. The base's losses were the `parse_ref` class alone; here the tokenizer class (D-092's 2026-10-08 losses) comes first in three of five, which ten runs cannot attribute to the map.

**Decided by the rule fixed before the run (R-677):** bar 3 not met, D-092 stays dark. What it does NOT say: that the map harms (p = 0.65), or why the tokenizer circles came back (open).

## FreeToken's second set with the closing line fixed (R-668, R-669, `pl-ft-tpl2-*`) — 2026-10-15 · **E08 3 of 3 again, E15 0 of 3 again (budget, `to_plan`, blocked; hidden 7, 9, 7 of 10 against set 1's 3, 6, 0); over both sets E08 6 of 6 (the 27B 19 of 20, p = 1.0) and E15 0 of 6 (the 27B 7 of 10, p = 0.011): on E15 FreeToken is behind the arm; the fix removed the JSON replies (set 1: 5 of 17 failed first replies, set 2: 0 of 20); the template's remaining format loss is a block without its `<<<` opener, now also on `write_file`'s `CONTENT:` (one E08 run: 9 of its 11 invalid steps, 2 of 13 repair turns valid)**

**Method.** As R-665 (`runs/logs/ft-tpl2-bench.sh`, `runs/r643/serve-r669.log`: 3.41 GiB free), labels `pl-ft-tpl2-e08-r1..3`, `pl-ft-tpl2-e15-r1..3`, 21:52–22:04, every run exit 0, no OOM; the only change against set 1 is R-668's closing line.

| run | ending | steps | invalid | repairs (valid after) | first replies that were JSON | no-op edits | `old` misses | hidden | regressions | s |
|---|---|---|---|---|---|---|---|---|---|---|
| E08 r1 | accepted | 14 | 0 | 1 (1) | 0 | 0 | 0 | 6/6 | 0 | 58 |
| E08 r2 | accepted | 27 | 11 | 13 (2) | 0 | 4 | 0 | 6/6 | 0 | 351 |
| E08 r3 | accepted | 3 | 0 | 1 (1) | 0 | 0 | 0 | 6/6 | 0 | 30 |
| E15 r1 | budget | 28 | 0 | 2 (2) | 0 | 3 | 5 | 7/10 | 38 | 147 |
| E15 r2 | to_plan | 8 | 1 | 1 (0) | 0 | 0 | 0 | 9/10 | 23 | 48 |
| E15 r3 | blocked | 17 | 0 | 1 (1) | 0 | 5 | 0 | 7/10 | 23 | 78 |

Set 1 for comparison (same method, the old closing line): E08 6/6 three times, 0, 0, 2 invalid; E15 hidden 3, 6, 0; JSON first replies 5 of 17; no-op edits E15 1, 7, 2.

**Read (every E15 step, and E08 r2's).** All three E15 runs widen `parse_ref` to four values (r1 step 2, r2 step 3, r3 step 1), E15's known class. r1 circles on `tokens.py` (five `old` misses, three no-op edits) and runs out of steps. r2 runs the tests once, sees `test_parse_ref` expect `(0, 0)`, and hands the item back: its note reasons that "the task requires `parse_ref` to return 4 values … I cannot modify existing tests", a premise the task does not state (it adds two fields to `Ref` with defaults); the 27B in this class widens and turns back, FreeToken handed back. r3 edits `parser.py` and reverts it (LOOP-1, then LOOP-4 at step 17), five no-op edits. E08 r2: eleven invalid steps, nine of them a `write_file` of the whole `sheet.py` whose `CONTENT:` has no `<<<` (the repair turn's second reply repeated the shape in 11 of 13), then four identical `write_file` resends (D-099), then accepted at step 27.

## The first FreeToken loop runs: E08 3 of 3 fully right, E15 0 of 3, the template form with one repair turn (R-665…R-667, D-201, `pl-ft-tpl-*`) — 2026-10-15 · **E08 accepted three times (3–12 steps, 18–75 s, hidden 6 of 6, no regression; the 27B's first attempts 19 of 20, p = 1.0); E15 lost three times (blocked at step 11; budget at 28 twice; hidden 3, 6 and 0 of 10; the 27B's record 7 of 10, p = 0.07), each loss in E15's known class (`parse_ref` widened to four values), with FreeToken's own additions: four identical reads of a file the prompt showed whole (r1, LOOP-5 ended it), seven no-op edits in r2, a tokenizer rewrite whose tests hung (r3, exit 124); 17 repair turns gave 11 valid steps; a gap in D-201 found: every step's user message still ends "Return the next action as one JSON object.", and 5 of the 17 failed first replies were JSON**

**Method (fixed before the run, R-665).** FreeToken (`Qwen3.6-35B-A3B-NVFP4`, `--moe-cache-size 3000 --num-tokens 32768`, 3.56 GiB free after initialization, `runs/r643/serve-r665.log`), `runs/logs/ft-tpl-bench.sh`: `bench.run --items E08|E15 --hooks prove,minimap --no-profiles --restarts 0 --context 16384 --max-output 4096 --cfg reply_form=template --cfg repair_turns=1`, labels `pl-ft-tpl-e08-r1..3`, `pl-ft-tpl-e15-r1..3` (the first launch used `ft-tpl-*` labels, which `bench.run` refuses; nothing ran, `runs/logs/ft-tpl-bench-label-refused.log`). 21:25–21:44, every run exit 0, no OOM, no refusal.

| run | ending | steps | invalid | repairs (valid after) | hidden | regressions | seconds |
|---|---|---|---|---|---|---|---|
| E08 r1 | accepted | 12 | 0 | 1 (1) | 6/6 | 0 | 66 |
| E08 r2 | accepted | 3 | 0 | 1 (1) | 6/6 | 0 | 18 |
| E08 r3 | accepted | 11 | 2 | 4 (2) | 6/6 | 0 | 75 |
| E15 r1 | blocked | 11 | 0 | 1 (1) | 3/10 | 23 | 39 |
| E15 r2 | budget | 28 | 2 | 7 (5) | 6/10 | 33 | 198 |
| E15 r3 | budget | 28 | 2 | 3 (1) | 0/10 | 0 | 619 |

**Read (every E15 step's note, call and result; `runs/p0/pl-ft-tpl-e15-r*/E15-work/store.db`).** r1: edits at steps 1–7 (step 2 widens `parse_ref` to four values), then `read_file sheet/tokens.py` four times with the same note while the file stood whole under Current files and, from step 10, the history said so; LOOP-5 ended the run (the 27B's vanilla runs showed the same re-reading, R-640). r2: `parse_ref` widened at step 3, `sheet.py` made to unpack four at step 15; seven of its 28 steps re-send an edit that changes nothing (steps 9, 12, 16, 17, 20, 27, 28, each answered by D-099), the rest circles on `_REF` in `tokens.py`; the 16k context collapsed its history in steps 25–28 only. r3: `parse_ref` widened (step 4, `sheet.py` unpacking four at 11), two no-op edits, five `old` misses, a rewrite of the matching to `src[i:]` after which the tests hung: the final `run_tests` exit 124, and most of the 619 s are test timeouts, not the model. The 27B's E15 losses are the same widened-and-turned-back-too-late class (D-200's check); with three runs the difference to its 7 of 10 is not shown (p = 0.07).

**The reply form in the loop.** 93 step replies; R-659's shapes absent from the counted steps (no `ACTION:` with inline JSON, no invented `result:`). The 17 first replies that went to a repair turn (EV records): 5 a JSON object instead of the form, 2 an echo of the step history (one ending with the prompt's own line "Return the next action as one JSON object."), 5 a block without `<<<`, 4 other missing arguments, 1 the arguments as JSON on the `ACTION:` line; 11 of the 17 repairs gave a valid step. **Gap:** `run_prompt.PromptBuilder` closes every user message with "Return the next action as one JSON object." whatever the form (D-201 replaced only the system message's line); the feasibility calls' recorded prompts carried the same line. The JSON replies are the visible cost; how much of the rest it explains is open.

**Speed (R-667).** Decode as in the owner's install (FreeToken's log: median 106.8 tokens/s, max 142.9; the install 129.3 and 139.3); the per-call figures earlier in this log (51–66 tokens/s) include reading 7–11k-token prompts (prefill median about 2,100 tokens/s; 197k of 779k prompt tokens reused from the prefix cache).

## MOD-6's feasibility calls on FreeToken: without enforcement the owner's template form gives 27 of 40 usable steps, JSON 13 of 40 (R-642…R-647, `spikes/freetoken_parse.py`, `runs/r643`) — 2026-10-15 · **40 recorded E15 prompts from four runs, each sent once per form to `Qwen3.6-35B-A3B-NVFP4` on FreeToken; the forms differ (Fisher's exact test, two-sided, p = 0.0034); JSON's 27 losses are 22 arguments written beside `action` instead of inside `args`, 4 outer objects not closed and 1 reply with no object; the template's 13 losses are 8 block delimiters (7 `OLD:`/`NEW:` without the `<<<` opener, all seven the same edit, 1 block closed by `<<<`), 3 `summary:` for `done` in lower case on one line, 1 arguments as JSON on the `ACTION:` line, 1 reply that ran to `max_tokens` in its note; no JSON escaping error in 40; the loads: FreeToken holds E15's prompts on the 5080 only with a pinned budget (`--moe-cache-size 3000 --num-tokens 32768`)**

**Method (fixed before the run, R-643; the load R-644).** Ten recorded step prompts of `pl-vanilla-lms-E15-r9` (steps 1, 3, 4, 5, 7, 10, 12, 15, 18, 20; 6,800–11,004 prompt tokens), each sent once per form to FreeToken (`Qwen3.6-35B-A3B-NVFP4`, `ft serve` on 127.0.0.1:1919 with the owner's flags from `~/AI/freetoken/serve.log`), no `response_format`, thinking off (`reasoning_effort: none`, `enable_thinking: false`), temperature 0.3 (top_k 20, top_p 0.95 from the server's model defaults), `max_tokens` 4096, no repair turn. Forms: `json` (the prompt as recorded; the first complete `{…}` read) and `template` (the system message's JSON line replaced by the owner's `NOTE:`/`ACTION:`/`<<<`…`>>>` form, R-602). Counted: valid (`actions.validate` on what the reader took), clean (the form and nothing else). The readers are tested and break-checked (`R-643-*`, eight entries).

    uv run python -m spikes.freetoken_parse --base-url http://127.0.0.1:1919/v1 --model Qwen3.6-35B-A3B-NVFP4 \
        --store runs/p0/pl-vanilla-lms-E15-r9/E15-work/store.db --steps 1:1,1:3,1:4,1:5,1:7,1:10,1:12,1:15,1:18,1:20 --out runs/r643/parse.json
    uv run python -m spikes.freetoken_parse --store runs/p0/pl-vanilla-lms-E15-r9/E15-work/store.db --steps - \
        --rescore runs/r643/parse.json --out runs/r643/parse-rescored.json

**The loads.** Attempt 1 (`runs/r643/serve-auto-8k.log`): free VRAM 13.51 GiB; `--moe-cache-auto` resolved 4,631 expert slots and **8,229 KV tokens** (prompt plus reply), although `kv_reserve_tokens` was 131,072 (the owner's load on 2026-10-14: 3,421 slots and 131,081 tokens from 13.91 GiB). The server lowered every request's `max_tokens` silently ("Adjust max_tokens to 1429 … 626", only in its log), cut a reply at 161 tokens and refused step 10 (`context_length_exceeded`); the spike crashed on the refusal and kept nothing (fixed: a refusal is a row, rows written after every call). Attempt 2 (`runs/r643/serve-pinned3421-oom.log`): `--moe-cache-size 3421`, 117,256 KV tokens, 1.11 GiB free; the fourth call died in prefill (`torch.OutOfMemoryError`, 64 MiB asked, 152 MiB free) and the server stopped. Attempt 3 (`runs/r643/serve-official-20calls.log`, R-644): `--moe-cache-size 3000 --num-tokens 32768`, 3.43 GiB free after initialization (criterion: at least 2.5), 20 of 20 answered, no `max_tokens` lowered, no OOM. Speed with prefill: 51 tokens/s (json), 66 (template).

**Read (every raw reply of a failed or unclean row read, `runs/r643/parse-rescored.json`).**

| step | recorded (27B) | json | template |
|---|---|---|---|
| 1 | read_file | args beside `action` | `OLD:`/`NEW:` without `<<<`, and a second `ACTION:` |
| 3 | replace | read_file | `OLD:`/`NEW:` without `<<<` |
| 4 | read_file | read_file | replace |
| 5 | replace | args beside `action` | replace |
| 7 | run_tests | run_tests | read_file |
| 10 | replace | args beside `action` | replace |
| 12 | replace | the outer object not closed | replace |
| 15 | replace | run_tests (a sentence before the object) | replace |
| 18 | replace | args beside `action` | replace |
| 20 | done | done | `summary:` lower case, inline |

The first reading of the template counted 9 of 10: the reader turned a label without its block into an empty string, which `validate` accepts (`replace` with an empty `old` would fail in the loop). Fixed before this record (a label without a value gives nothing; only the first `ACTION:` is read; `R-643-template-empty`, `R-643-template-first`); the counts above are the corrected reader's.

**R-647: 30 more prompts (fixed before the run).** Ten evenly spaced steps (1 + round(k·(L−1)/9)) of each of `pl-d200-lms-E15-r5`, `pl-vanilla-lms-E15-r4`, `pl-d200-lms-E15-r3`, none used before; the same load (`runs/r643/serve-official-60calls.log`, 3.44 GiB free, 60 of 60 answered, no `max_tokens` lowered, no OOM); the strict readers as committed, nothing tuned to the first replies (`runs/r643/parse-r647-*.json`). JSON 8 of 30 (3, 3, 2 per run), template 20 of 30 (7, 5, 8). Every failed or unclean reply read. Over all 40 per form:

| | JSON | template |
|---|---|---|
| valid and clean | 8 | 24 |
| valid with extra text (a sentence before the object; text after the action) | 5 | 3 |
| arguments beside `action`, no `args` | 22 | — |
| outer object not closed (the first complete object is the inner call) | 4 | — |
| no object at all (prose, 2,521 tokens) | 1 | — |
| a block without its `<<<` opener | — | 7 |
| a block closed by `<<<` | — | 1 |
| `summary:` lower case, inline | — | 3 |
| arguments as JSON on the `ACTION:` line | — | 1 |
| ran to `max_tokens` (the note reasoned on) | — | 1 |
| **usable steps** | **13 of 40** | **27 of 40** |

All seven missing openers are the same edit (the `Ref` dataclass gains its two fields, proposed at steps 1–7 of a run; the `OLD` text is the four-line class), so the class is narrow; one template reply wrote a `result:` after its action, inventing the tool's answer (the reader stops at the next label, so it did not count, but the loop would show the model its own invention as history). The recorded action matched in 10 of 40 (JSON) and 14 of 40 (template); at temperature 0.3 and one sample this is not a quality measure.

**R-648: the heretic build (`AEON-7/Qwen3.6-35B-A3B-heretic-NVFP4`, compressed-tensors `nvfp4-pack-quantized`), not run.** FreeToken loaded it with the same flags (`runs/r643/serve-heretic-3000-212gib.log`: 13.86 GiB free before, the experts "nvfp4 via triton", 32,768 KV tokens), but **2.12 GiB** stayed free after initialization against R-644's floor of 2.5 (the official build: 3.43 and 3.44 GiB with the same flags); the criterion says stop, so no request was sent and the server was stopped. The download (`runs/r643/download.log`) is complete: `model.safetensors` 23,354,242,448 bytes, the size the hub lists.

**R-649: the heretic build at 2,700 expert slots, not run either.** `--moe-cache-size 2700 --num-tokens 32768` left **2.49 GiB** free after initialization (`runs/r643/serve-heretic-2700-249gib.log`), 0.01 under the floor fixed before the run; no request was sent, the server was stopped. 300 fewer slots freed 0.37 GiB.

**R-650: `template2`, a draft (`spikes/freetoken_forms.py`).** The forms became units (a prompt rule and a reader each, `FORMS`); `template2` = the template rule plus a `done` example with its `SUMMARY:` block, and a reader that takes labels in any case but only for known names (NOTE, ACTION, the offered actions' arguments), so code after a `>>>` line (`col: int = 0`) never ends a block; a block without its `<<<` stays a failure. Tested and break-checked (`R-650-template2-*`). Read offline over the 40 saved template replies (`runs/r643/template2-reader-on-40.json`): 30 of 40 valid against 27, the three `summary:` replies and nothing else; this checks the reader on the replies it was drawn from, it is no evidence; the prompt's new example is untested until fresh calls.

**R-651: the heretic build at 2,600 slots: JSON 2 of 10, template 7 of 10 (the official build on the same ten prompts: 5 and 7).** `--moe-cache-size 2600 --num-tokens 32768`, 2.73 GiB free (`runs/r643/serve-heretic-2600.log`, `runs/r643/parse-heretic.json`), 20 of 20 answered, nothing lowered, no OOM. The failures have the official build's shapes: JSON 8 × arguments beside `action`; template 2 × the `Ref` edit without its `<<<`, 1 × `summary:` inline. Slower: 41 and 52 tokens/s with prefill against 51 and 66 (fewer cached experts: 2,600 against 3,000).

**R-652: `template2` against `template` on 30 fresh prompts: 23 against 22, no difference (p = 1.0); not adopted on this evidence.** Ten evenly spaced steps of each of `pl-vanilla-lms-E15-r1`, `pl-vanilla-lms-E15-r7`, `pl-d200-lms-E15-r9` (`runs/r643/parse-r652-*.json`, `runs/r643/serve-official-r652.log`: 3.60 GiB free, 60 of 60 answered, nothing lowered, no OOM). Every failed or unclean reply read:

| | template | template2 |
|---|---|---|
| valid | 22 | 23 |
| clean | 22 | 17 |
| replies with more than one `ACTION:` (the first read, the rest dropped) | 0 | 5 |
| failures on the `Ref` edit (`OLD:`/`NEW:` without `<<<`, but one with `NEW` cut off) | 8 of 8 | 6 of 7 |
| ran to `max_tokens` (the reply echoed the prompt's step history and files) | 0 | 1 |
| `done` steps sampled | 0 | 0 |

Three limits: no sampled step was a `done` (all three runs ended at their budget), so the class `template2` aimed at was not exercised; eight of `vanilla-r1`'s ten prompts are its re-reading stretch (the recorded action `read_file` at eight), near-identical states whose replies are not independent, and six of `template`'s eight failures sit there; `template2`'s second example coincides with five replies of 30 that wrote several actions, against 2 of `template`'s 70 replies. The one class that decides the template form here is the `Ref` edit: over all 70 template replies, 15 of the 21 failures are that edit, 14 of them a block without its `<<<` opener.

**R-654: the repair turn (MOD-6 (3)) on the 21 failed template replies: 9 come back valid.** Each failed reply went back once as the assistant's message, followed by "Your reply could not be read as one step: <the error>. Reply again with the whole step in the form: …" (`spikes/freetoken_forms.py` `REPAIR`; `runs/r643/repair-*.json`, `runs/r643/serve-official-r654.log`: 3.49 GiB free, nothing lowered, no OOM). The `Ref` edit: 9 of 17 repaired; the other 8 repeated the same reply with `OLD:`/`NEW:` again without `<<<`. `done`: 0 of 4 with the strict reader, yet all four second replies carried a summary (two as `summary:` with a `<<<` block, two inline); the strict reader refuses a lower-case label.

**R-655: the same calls on E08's prompts (the owner: "maybe it holds there better?"): JSON 13 of 26, template 18 of 26.** Every step of `pl-think2-e08-r7`, `r8`, `r9`, `r10` (3–9 steps each, each run ending in `done`; `runs/r643/parse-e08-r*.json`). A loop run on FreeToken is not possible yet (MOD-6's backend setting is not built), so these are the feasibility calls, not a run. JSON's 13 losses: 11 arguments beside `action`, 2 outer objects not closed. The template's 8: all 4 `done` steps (2 × `summary:` inline, 2 × the arguments as JSON on the `ACTION:` line), 2 blocks without `<<<` (`CONTENT:`, `OLD:`), 1 `NEW:` where `write_file` needs `CONTENT:`, 1 block with broken delimiters. E08 holds about as well as E15 for the template (69 % against 68 %), better for JSON (50 % against 33 %).

**The `done` step across E15 and E08: JSON 8 of 8, the template 0 of 8.** R-652's fresh sample held no `done`, so R-653 set `template2` aside without its target class in the evidence. Its reader alone (labels in any case for known names, without `template2`'s second example, which came with the multi-action replies) reads every saved template reply as before except five `done` steps: 72 of 96 against 67 of 96 (E15 first 40: 30 against 27; fresh 30: 22 and 22; E08: 20 against 18), and all four repaired `done` replies.

**Finding.** Without enforcement, both forms lose steps on this model; the JSON losses are mostly one deterministic shape (arguments beside `action`), the template losses a missing opener and a case slip; the escaping weakness the template was meant to remove did not occur in these ten. Whether a tolerant reader (lifting arguments into `args`, labels in any case, a block opened by its label) or MOD-6's repair turn closes the gap is open and the owner's to decide; with 40 per form the template form is ahead (p = 0.0034), and both fall short of the constrained 27B, whose recorded steps were all valid by construction.

## The vanilla arm with D-106 back on: putting the files before the step history stops the exact re-reads (R-672, `pl-vanilla-d106-E15-r1..10`) — 2026-10-22 · **1 repeat of the previous step in 250 steps against the vanilla arm's 41 in 254, with only `files_first` changed; under the rule fixed before the run (at most 10) D-106 carries the effect, the D-101 set is not run and the vanilla line is closed; 6 of 10 fully right (vanilla 7, guarded 6 and 7: the same range); the four losses are the known class: `parse_ref` widened and turned back late, out of steps (r4 green at its last step 28 without `done`, r9 hidden 10/10 still testing, r7 and r10 mid-turn with 23 and 29 regressions); the model still reads `sheet/tokens.py` several times in a row in places (r4 steps 16–20), but with different notes, not exact repeats; D-106 is on by default since R-262, so nothing changes**

**Method (fixed before the run).** The vanilla arm of 2026-10-15 (`runs/logs/vanilla-bench.sh`, every switchable mechanism off: 7 of 10 fully right, 41 repeats of the previous step in 254 steps, almost all re-reads of a file the prompt showed whole) with one change: `files_first=true` (D-106, the current files before the steps so far). Everything else identical: LM Studio by `lc model up` (`runs/d200`, `qwen3.8-27b@q2_k_xl`, 16k), `--budget 28 --no-profiles --restarts 0 --no-regression-proofs`, no hooks, no explicit sampling, `inventory_marks_read=false`, `edit_places=false`, `auto_tests=false`, `stall_repeats=none`, `circles_to_escalate=999`, `green_repeat_done=false`. Counted: fully right runs, repeats of the previous step (parsed note and call), which runs repeat and what they re-read. Decision rule fixed now: repeats at or below 10 (a quarter of the vanilla arm's 41) means D-106 carries the effect and the D-101 run is not needed; above 10, a second set with only `inventory_marks_read=true` (D-101) back on, same method. An observation for the record, nothing in the defaults changes.

## The vanilla arm: E15 × 10 on LM Studio with every switchable mechanism off (R-639, R-640, `pl-vanilla-lms-E15-r1..10`) — 2026-10-15 · **7 of 10 fully right, as the guarded arm (record 7, D-200 6); but 41 repeats of the previous step against 2–3 with the guards, in four runs, almost all re-reads of a file the prompt already showed whole: r10 read `tests/test_e15_absolute_refs.py` 21 times in a row (steps 2–22) while its history said `-> shown whole under Current files` each time and the file was in the prompt, then edited and ran out of steps (hidden 3/10); r1 re-read three test files 13 times before its first edit (ended at budget, 84 regressions); r4 re-read the E15 test file 6 times, then edited and was accepted; r7 reached the right state (hidden 10/10) and re-read `sheet/tokens.py` for its last 10 steps; with LOOP-5 off no repeat was ended, and two of the four broke out by themselves (r4, r9); which switched-off mechanism lets the re-reading back (D-101's mark or D-106's order: here the files come after the history) is not separable from this run**

**Method (fixed before the run).** The owner's question (R-639): what happens with fewer guardrails, rules and fixes, given that the repeat state is reproducible. LM Studio loaded by `lc model up` (`runs/d200`, `qwen3.8-27b@q2_k_xl`, 16k, R-641), `runs/logs/vanilla-bench.sh`: `bench.run --items E15 --budget 28 --no-profiles --restarts 0 --no-regression-proofs --context 16384 --max-output 4096` with `--cfg auto_tests=false` (LOOP-3), `stall_repeats=none` (LOOP-5), `circles_to_escalate=999` (LOOP-4's ending; its circle notice has no switch and stays), `inventory_marks_read=false` (D-101), `edit_places=false` (D-119), `files_first=false` (D-106), `green_repeat_done=false` (GREEN-1); no hooks (no `prove`, no `minimap`); no explicit sampling (D-200 dark, the temperature 0.3 alone, as the record). `--budget 28` keeps the step allowance of the comparison runs (20 + 2 per goal with `prove`, 28 on E15). On, having no switch: D-098's edit checks, D-099's identical-edit answer, D-100's no-op answers, D-094's failing inputs in the digest, LOOP-2's notice; VIEW-1's whole view kept. Compared with LM Studio's arm (record 7 of 10, D-200 6 of 10): fully right runs, endings, repeats of the previous step (parsed note and call), whether a repeat run breaks out by itself, every lost run read step by step. An observation, not an adoption: nothing changes in the defaults from it.

**Read (18:06–18:37, LM Studio by `lc model up`, every `bench.run` exit 0).** Per run (ending, steps, hidden, regressions, repeats of the previous step by parsed note and call): r1 budget 28, 0/10, 84, steps 4–15 (8); r2 accepted 28, 10/10; r3 accepted 16; r4 accepted 26, steps 3–7 (5); r5 accepted 19; r6 accepted 26; r7 budget 28, 10/10, 0, steps 20–28 (8); r8 accepted 17; r9 accepted 20, step 14 (1); r10 budget 28, 3/10, 23, steps 4–22 (19). Every run widened `parse_ref` at some step, as in the guarded arms. r10's prompts at steps 5 and 20 checked: the test file's text is in them (twice), and every earlier read is listed as `shown whole under Current files`. Wasted steps: 41 of 254, against 3 of 256 in D-200's guarded arm on the same server.

## D-200's GPU check: the same explicit sampling on both servers; LM Studio honours every field (`min_p` too) and stays at its record, llama-server stays lower and repeats its own steps exactly (R-634…R-636, `pl-d200-lms-*`, `pl-d200-llama-*`) — 2026-10-15 · **with `--cfg sampling={}` (temperature 0.3, top_k 20, top_p 0.95, min_p 0.05, repeat 1.0, presence 0.0) on both: LM Studio received every field in all 276 requests (its server log) and honours `min_p` (5 distinct answers at 0.0 against 1 at 0.9; llama-server, the control, 8 against 1); E15 fully right: LM Studio 6 of 10 (its record without explicit sampling 7 of 10), llama-server 2 of 10 (without explicit sampling 4 of 10); all of llama-server 6 of 20 against all of LM Studio 13 of 20 (Fisher's exact test, two-sided, p = 0.056; this check alone p = 0.17); every loss on both sides the known class (`parse_ref` widened and turned back too late); what differs is that llama-server repeats its previous step exactly: 7 times in 223 steps in 5 of 10 runs here and 7 in 258 in R-618/R-625's runs, against LM Studio's 1 in 256 here and 1 in 254 in the record, so LOOP-5 ended three of its runs, two of them early (r9 at step 9, r4 at step 12, each after four identical `read_file` of `sheet/tokens.py` with the same note); the sampling values are therefore not the cause of the gap; why llama-server repeats is open (candidates, unverified: how each server seeds the sampler per request, how each renders the prompt)**

**Method.** Fixed in D-200 before the run (`ba726db`). Block A, LM Studio loaded by `lc model up` (`runs/d200`, `qwen3.8-27b@q2_k_xl` exactly, R-635; the same server flags as the owner's app load but `--ctx-size 16384`), 15:57–16:25: `spikes/replay_calls.py --sampling '{}'` on run 18's steps 1, 8, 15, 22 (3 valid; step 22's 16,193-token prompt left 191 tokens in the 16k load, `length`, the load's context not the sampling), `spikes/min_p_probe.py`, `runs/logs/d200-bench.sh lms` (E15 × 10, D-119's arm, `--cfg 'sampling={}'`). The bench crashed after scoring each run while writing `summary.json` (a `Sampling` in the config is not JSON; fixed `5796e25`, SUMMARY-unit); the ten runs re-scored offline by `spikes/rescore_runs.py` (`Project.score` on each run's final workspace, the ending from its store), validated first on three recorded runs (`pl-d122-E15-r1, r4, r8`: equal ending, steps, hidden and regressions). Block B, llama-server by `lc model up` on `runs/d122` (EV-003), 16:29–16:49: the same prompts (4 valid), the probe, E15 × 10. Every loss read (block A r1, r2, r9, r10; block B r4, r9 step by step); exact repeats counted as a step whose `output` equals the previous step's, in these runs, in `pl-d122-E15-r1..10` and in `pl-editplace-e15-r1..10`.

| server, sampling | E15 fully right | exact step repeats | LOOP-5 endings |
|---|---|---|---|
| LM Studio, temperature only (D-119's record) | 7 of 10 | 1 in 254 | 0 |
| LM Studio, D-200 explicit | 6 of 10 | 1 in 256 | 0 |
| llama-server, temperature only (R-618, R-625) | 4 of 10 | 7 in 258 | 2 |
| llama-server, D-200 explicit | 2 of 10 | 7 in 223 | 3 |

**What it does NOT say.** Why llama-server repeats (not measured); whether `--reasoning-budget` acts (every call here without thinking); a rate beyond these runs.

**Corrected count and the repeat probe (R-637, 2026-10-15).** The table's repeats compared the raw output text; a reply's JSON is sometimes pretty-printed (`{\n  "note"`), on both servers alike (23–29 replies per ten runs), so the count is redone on the parsed note and call: LM Studio 2 in 254 (record) and 3 in 256 (D-200), llama-server 8 in 258 (temperature only) and 12 in 223 (D-200). `spikes/repeat_probe.py` sent the prompt of `pl-d200-llama-E15-r9`'s step 7 (where the run repeated step 6, its note "the tokenizer's word-matching path catches 'a' …", `read_file sheet/tokens.py`) 8 times per arm with the loop's request (thinking off, D-200's sampling), 17:48–17:49 (LM Studio by `lc model up`, then llama-server, EV-004): distinct replies LM Studio 4, llama-server 6, llama-server with a random `seed` per request 5; replies equal to the run's step 6: LM Studio 5 of 8, llama-server 3, seeded 4; the rest a `replace` in `sheet/tokens.py`. **The seed hypothesis is refuted** (llama-server is not stuck on one reply), and at this state the model re-reads the file its prompt shows on either server, LM Studio as often or more; the run-level gap therefore arises earlier in the trajectory or is chance (6 of 20 against 13 of 20, p = 0.056), open.

**Addendum: the gap read offline (R-823, 2026-11-14).** No run; the owner's ruling is to stop here and record it. *Method:* the 40 run stores `pl-editplace-e15-r1..10`, `pl-d200-lms-E15-r1..10` (LM Studio) and `pl-d122-E15-r1..10`, `pl-d200-llama-E15-r1..10` (llama-server), read-only, code-mode steps; a repeat is a step whose parsed note and call equal the previous step's (the corrected count above: 2, 3, 8, 12); fully right from each `summary.json`, and from `runs/d200/lms-e15-rescore.jsonl` for LM Studio's D-200 set; Fisher's exact test, two-sided. The read was made in another session whose scripts were not kept; every number below was reproduced from the stores before this was written (`uv run --with scipy python runs/r823/servergap.py`, `uv run python runs/r823/servergap_claims.py`), except the two marked.

*Ruled out.* The prompt: step 1's prompt is byte for byte the same in all 40 runs (sha1 `beee2c3f`, 29,953 characters), and both servers count 7,747 prompt tokens for it. The request: one client path and one body (`locarness/llm.py`, `OpenAICompatModel.complete`). The setting: `edit_places` was on by default from 2026-10-13 (`7be7ada`), before llama-server's runs of 2026-10-15. The way of answering: on that one prompt LM Studio gave 17 distinct replies in 20 and llama-server 15 in 20, both mostly `replace sheet/ast.py` (17 and 15); the action mix over all steps matches (`read_file` 45 and 47 %, `replace` 41 and 40 %). The engine: llama-server was LM Studio's bundled binary (D-122's entry; the read names its version 2.38.0, not checked again). The read also reports the reply form matching across the four sets (spaced 74–83 %, pretty-printed 9–13 %); not checked again.

| | llama-server | LM Studio | p |
|---|---|---|---|
| fully right, all runs | 6 of 20 | 13 of 20 | 0.056 |
| fully right, runs without a repeat | 6 of 10 | 11 of 15 | 0.67 |
| fully right, runs with a repeat | 0 of 10 | 2 of 5 | 0.095 |
| runs with a repeat | 10 of 20 | 5 of 20 | 0.19 |
| runs with two or more repeats in a row (chosen after seeing the data) | 6 of 20 | 0 of 20 | 0.020 |
| after a run's first repeat the next step repeats again (runs that had a next step) | 6 of 9 | 0 of 5 | 0.031 |

Over both servers a run with a repeat is fully right in 2 of 15, one without in 17 of 25. llama-server's 20 repeats: `read_file sheet/tokens.py` 9, `read_file sheet/parser.py` 6, `replace sheet/sheet.py` 3, `replace sheet/tokens.py` 2; LM Studio's five are single ones (`replace sheet/tokens.py` 2, three reads of three files). Chains do occur on LM Studio in another arm: `pl-map5-e15` has them in 2 of 10 runs.

*Open, not measured.* Chance is not excluded (a run with a repeat: p = 0.19). The loads were not equal: `runs/d122/.locarness/llama-server.log` shows `n_ctx_slot = 32768` in all four loads and the profile adds `--reasoning-budget 8192`, while LM Studio's sets ran on a 16,384 load; nothing shows that this matters, only that it differs. Which sampler values LM Studio hands its engine: its server log shows the request received, not what was applied (the read found no user preset for the model; not checked again). R-637's probe stands beside this: at one repeat state LM Studio repeated 5 of 8 and llama-server 3 of 8, so the servers seem to differ in how often a run reaches such a state, not in what they do there.

**What the addendum does NOT say.** Why llama-server repeats more. That a repeat causes the loss: it is a correlation, and a repeat may mark a run already in trouble. Anything beyond E15 and these 40 runs. The head line's candidates stand corrected: the seed is refuted (R-637) and the prompt's content is the same; how each server renders or samples it stays unmeasured.

## D-122's GPU criterion through llama-server started by Locarness: (0) met, (1) met offline, (3) not reached, (2) not shown at five runs (R-618, `runs/d122`, `pl-d122-*`) — 2026-10-15 · **`lc model up` refused while LM Studio held the card (LLAMA-card, live), then started LM Studio's bundled `llama-server` with LM Studio's own load flags in 2 s and recorded the load as EV-001 (no key in it); (0) 4 of 4 recorded arm prompts gave valid actions, 34.5 s against LM Studio's 36.4 s on the same prompts minutes before; (3) 5 of 5 thinking calls valid, but the longest thought was 6,310 tokens, under the 8,192 budget, so whether the budget stops a thought is untested (the step that ran to 8,336 tokens under LM Studio thought 4,306 here); (2) E01 3 of 3 fully right (its record: every screening), E15 2 of 5 fully right against the record's 7 of 10 on the same arm: every run widened `parse_ref` to four values and turned back, as 8 of the record's 10 did (6 of those 8 still won); here three did not finish the turn in their steps (r2, r3 budget; r1 blocked by LOOP-5 after reading `parser.py` three times more while its prompt held it); at the record's rate two or fewer of five has a chance of about 16 %, so no harm and harm are both not shown**

**Method.** LM Studio's model (Q2_K_XL, the owner's app load) measured first: `spikes/replay_calls.py` with run 18's (P-012, arm) steps 1, 8, 15, 22 on `127.0.0.1:1234`. Its server's flags read from `/proc/<pid>/cmdline` with the key, host, port, model, alias and template-file flags dropped by name before printing; written into `runs/d122/.locarness/config.toml` (`backend = "llama-server"`, port 8091) with `--reasoning-budget 8192` added (it acts on thinking calls only). `lms unload --all` at 12:55:03, `lc model up` 12:55:06–12:55:09. Then the same 4 arm prompts; 5 thinking calls (`--thinking --max-tokens 16384`) on the recorded thinking steps with the most completion tokens (runs 17 and 19: 17:17, 19:5, 19:9, 17:18, 19:7), the reasoning counted by the server's `/tokenize`; `runs/logs/d122-bench.sh`: `bench.run --base-url http://127.0.0.1:8091/v1 --hooks prove,minimap --no-profiles --restarts 0 --context 16384 --max-output 4096`, E01 × 3 and E15 × 5, 13:00:06–13:12:06 (a first start failed before any call: labels must start with `pl-`). The server stopped by the backend's `down()`. Every E15 run read step by step (note, call, result); r1's last four prompts checked for `parser.py`; the widening counted in each run's outputs (`tuple[int, int, bool, bool]`) in these and in D-119's ten (`pl-editplace-e15-r1..r10`).

| check | result | the record |
|---|---|---|
| (0) 4 arm prompts | 4 valid, 34.5 s (4.96, 8.24, 8.79, 12.53) | LM Studio 4 valid, 36.4 s (5.66, 8.61, 9.33, 12.78) |
| (3) 5 thinking prompts | 5 valid; reasoning 4,306, 1,966, 6,310, 4,798, 2,187 tokens; none at the budget | recorded under LM Studio: 8,336, 5,492, 5,335, 4,850, 4,608 completion tokens |
| (2) E01 × 3 | 3 fully right, 4 steps each | every screening |
| (2) E15 × 5 | 2 fully right (r4 27 steps, r5 25); r1 blocked 24, r2 budget 28 (hidden 7/10), r3 budget 28 (4/10) | 7 of 10 (D-119's screening) |

**What it does NOT say.** Whether llama-server samples as LM Studio does: the request sends temperature 0.3 to both, every other sampling setting is each server's own and was not read (open, unverified); a rate for E15 (five runs); the budget's effect.

**Sampling compared (R-624) and E15 to ten runs (R-625), 2026-10-15.** llama-server's `/props` (EV-002, 13:47): `top_k 20`, `top_p 0.95`, `min_p 0.05`, `repeat_penalty 1.0` (off), `temperature 1.0` (the request's 0.3 replaces it): the GGUF's own `general.sampling.top_k 20`, `top_p 0.95`, `temp 1.0` (read from its header with `spikes/template_diff.py`'s reader); the binary's built-in defaults would be `top_k 40`. LM Studio's side is not readable: the model has no per-model settings (`user-concrete-model-default-config/…gguf.json`: an empty preset, no fields), its server log records the request body (only `temperature 0.3`), not what it applied, and its documentation names load settings only; web sources disagree. So the two servers may sample differently, and E15's difference cannot be laid on the backend or on the sampling. E15 r6–r10 (`runs/logs/d122-bench2.sh`, 13:47:51–13:59:08, the server stopped after): r6 and r9 fully right, r7 budget (hidden 7/10), r8 blocked at step 20 (8/10, 33 regressions), r10 budget (8/10, 36 regressions); every run widened `parse_ref` and turned back; r8 and r10 ended in the middle of the turn back, which is what broke the hidden tests (the record's r1 and r5 ended the same way, 23 regressions each). **Ten runs: 4 of 10 fully right against the record's 7 of 10 (Fisher's exact test, two-sided, p = 0.37); no harm and harm both not shown.** Two endings by LOOP-5 after re-reads of a file the prompt held (r1, r8), none in the record: the same pattern as P-012's first attempt; whether the sampling (top_k 20 here) makes exact repeats likelier is open.

## L9b narrowed, on the a real Rust project copy: accepted on the second attempt in 15 steps, a deserializer in the reference's shape; the first attempt out of 22 steps after re-reading what its prompt showed; `find` never called after an edit, so R-604 not exercised (`lc run P-012`, runs 18 and 19, R-605, R-606) — 2026-10-15 · **accepted as `fb0dfeb` on the copy (`workspace_settings.rs` +33 −2: `severity_overrides_from_seq`, a six-entry list mapped onto Trace/Debug/Info/Warn/Error/Fatal with `Notice` unset, seven taken as they are, anything else an error; the field stays `[Option<String>; 7]`); 141 tests green, g5 green. Attempt 1 (arm) changed the field to `Vec<Option<String>>` at step 7, which made a six-entry list load but into the wrong slots and broke `palette_overrides_replace_only_set_slots` (index 4 of an empty `Vec`); it read the digest right at step 11 ("a custom deserializer that maps 6-element arrays by skipping index 3"), then spent steps 12–18 and 20–21 reading parts its prompt already held (the imports were in the prompt from step 16, read again at 18; the struct shown four to eight times), wrote the attribute at 19 and the function at 22, the last step, untested. Attempt 2 (thinking) read each part once, edited at step 8, fixed the one compile error (`[None; 7]` needs `Copy`) with `std::array::from_fn`, and was green at step 14**

**Method.** The copy at `f07753a` (as P-011); P-012 added with L9b's narrowed request (RUST_PROJECT_ITEMS, R-605),
`--budget 20 --hooks prove,minimap,find --goals tests/goals_L9b.rs` (printed `budget 22`), approved on R-606; the owner's load
(Q2_K_XL, ctx 32,756, f16 K, MTP), idle, no other GPU user; `runs/logs/rust_project-l9b-r2.sh`, 08:55:20–09:04:56. Read from the
copy's store, every step of runs 18 and 19 (`output`, `result`, `prompt_tokens`, `completion_tokens`, `seconds`), and for run 18
what each prompt held (whether the imports and the struct were in it) by a string check on `steps.prompt`.

| attempt | profile | steps (budget) | model time | largest prompt | reads / `find` | edits | ending |
|---|---|---|---|---|---|---|---|
| 1 (run 18) | arm | 22 (22) | 78 s | 16,193 | 15 / 2 | 4 | budget; the deserializer written at the last step, untested |
| 2 (run 19) | thinking (D-117) | 15 (22) | 404 s | 11,724 | 9 / 1 | 2 | accepted |

**Why this instance, read from the record.** The narrowing removed what P-011's second attempt spent 16 steps on (the
settings' severity lists): neither attempt here read `settings_panel.rs` beyond one `palette_section` read in attempt 1. Attempt
1's loss is not a missing view: at steps 13–18 and 20–21 the parts it asked for were already in its prompt, each note restated the
same plan ("I need to add a custom deserializer … Let me first see …") and asked for a read instead of the edit; why the arm
profile reads again what it holds, here and in P-011's attempt 1 (exact repeats there, near repeats here), is open.
**`find`:** three calls, all before any edit, so the run's own edits (R-604) were never asked for. `find("severity")` (twice,
attempt 1) answered two JSON schema files as `severity (class)`: the vocabulary has no Rust struct fields (`file_terms` adds
fields for Python only) and lists a non-source file's keys as `class`; the answer was noise where a miss with the closest names
was due. `find("Severity")` (attempt 2) put the enum first, two `.md` files after it.
**What it does NOT say.** A rate (one run); whether `find` over edits helps (not exercised); whether the narrowing or chance made
the difference against P-011 (one run each).

## The hooked a large game codebase clone re-onboarded with D-128: the door's `find` answers carry the family names (R-599, R-607) — 2026-10-15 · **`lc start --initial` on `runs/game_codebase-clone` (21 s, no model call) gave the counts of D-128's fresh clone: 73 named domains, 111 proposed groups, 873 decisions (870 from the log, 3 from shims), 35,960 vocabulary names; the door's answers name the domain: `lc find spend_money` → `game_codebase/core/economy_system.py:52-57, domain money_and_debt`, the grep hook for `spend_money|format_money` two answers with `domain money_and_debt`; a file in a proposed group answers `domain global`, no proposed name reaches an answer (`named_tags` drops them); the read hook names 26 decisions for `fivem_money.py` (not compared with the store before)**

**Method.** In the clone: `mv .locarness/project.db .locarness/project.db.pre-d128` (a second initial run appends to an
existing store), then `LOCARNESS_WORKSPACE=$PWD /home/user/AI/Locarness/.venv/bin/lc start --initial`; the hooks in
`.claude/settings.json` and `config.toml` kept. Read with the door itself, from the clone:
```bash
cd runs/game_codebase-clone && export LOCARNESS_WORKSPACE=$PWD
/home/user/AI/Locarness/.venv/bin/lc find spend_money
echo '{"hook_event_name":"PreToolUse","cwd":"'$PWD'","tool_name":"Grep","tool_input":{"pattern":"spend_money|format_money","path":"a large game codebase"}}' | /home/user/AI/Locarness/.venv/bin/lc hook pre-tool-use
```
**What it does NOT say.** Whether a session uses the domain names; the 111 proposed groups' quality (unchanged from D-128's
entry). The clone's own uncommitted change (`fivem_money.py`, from the owner's earlier session there) was left as found.

## D-128 on a fresh a large game codebase clone: the families as named domains, 873 decisions from the log and the shims, the store equal to the shims on every sampled file; a real Rust project unchanged (R-597) — 2026-10-14 · **onboarding (51 s) named 73 domains from `families.py` and proposed 111 small groups for the rest (largest 15 files), none made of shims; read the log with the shape it chose (`a large game codebase`, 870 of 871) and added 3 decisions found only as shims, 873 confirmed decisions with 781 links to code files; on the 30 files of `find_game_codebase`'s sample the store's decisions equal the shims' 30/30; the clone untouched; on that real Rust project's copy, fresh clones before and after the build gave identical domains, records and report, and vocabularies differing only in 23–26 JSON keys the graph holds several times in one file, which also differ between two runs of the same code (fixed: VOCAB-stable)**

**Method.** `git clone --depth 1` of a large game codebase into `runs/game_codebase-d128`, `lc init`, `lc start --initial`; the store and
`DOMAINS.toml` read directly (`sqlite3 runs/game_codebase-d128/.locarness/project.db "select status, count(*) from records where kind='D' group by status"`, the TOML's `domain` tables; the store-against-shims check is `governing.Lookup(root).for_path(f)` against `Store.decisions_touching([f])` mapped by "their id"); a real Rust project: two fresh clones of the
copy onboarded before and after the build (`runs/onboard-baseline/`), `DOMAINS.toml`, `vocabulary.json` and the store's records
compared byte for byte, a third clone on the same code to tell the build's change from run-to-run noise.

## Onboarding on a large game codebase by itself: its proposed domains agree with that large game codebase's families at chance level, its decision reader reads the log only when told the shape (`spikes/domains_game_codebase.py`, R-566, R-570, R-593) — 2026-10-14 · **ONBOARD-1's 112 proposed domains against that large game codebase's 69 code families over 552 modules: adjusted Rand index 0.03 (chance); a family's modules sit in its most common proposed domain in 76 % of cases only because a few domains swallow most modules (`tools`: 298 modules from 55 families; `decisions2`: 138 from 44); a proposed domain's modules come from its most common family in 19 %; the domains named `decisions…` are that large game codebase's own decision shims, which import the code they govern and so cluster with it in the code graph and give the cluster their folder's name; the decision reader read 0 of 871 entries with its default head and 870 with a head for that large game codebase's shape (`- **D-913 · [Area] · DECISION · …**`, the config knob R-267 built)**

**Method.** `uv run python -m spikes.domains_game_codebase runs/game_codebase-clone` on the clone onboarded by `lc start --initial`
(EXPERIMENTS 2026-10-14, D-127's offline criterion); families from `_decision_graph/families.py`, proposed domains from the
clone's `.locarness/DOMAINS.toml` globs; the adjusted Rand index computed over modules present in both. **What it says.** On a
project that has codified its own domains and decisions, onboarding neither finds them by itself nor uses them, and the
codification itself distorts its proposal; its reader works once the shape is configured. **What it does NOT say.** How the
proposal does on a project without codification (that real Rust project's copy has no families to compare against).

## D-127's door in the owner's third session in the clone: Bash reaches it; 13 of the 17 decisions the session looked up had been named by the door, none by that large game codebase's own hooks alone (R-590, R-591) — 2026-10-14 · **with Bash in the matcher and alternation greps split (R-590), the door spoke before 16 of the session's 30 tool calls (19 `find` answers, 12 file-decision lines, 21,078 characters over the session against that large game codebase's own hooks' 27,033); the session stayed in the clone, called neither `lc find` nor `graphify`; of the 17 decision ids it looked up in the log or the plan, 13 had appeared in the door's injections, none only in that large game codebase's hooks', 4 in neither; 15 of the 19 `find` answers named the definition the session was after (`_write_lend_debt` → `fivem_money.py:588-627`, `apply_trust_delta` → `bonds.py:147-162`, `_dispatch_player_tip` → `fivem_money.py:630-757`), 4 were noise: a common word in an alternation grep matched an unrelated definition (`lend` → a test-harness helper, `trust`, `strength`, `occupation` → fields of other classes)**

**Method.** As for the second session (`…/c8abb14e….jsonl`, 300 records); a new session on a different task (the debt and
trust path, four files), the second session's code edit reverted first (R-591); the decision ids looked up taken from the
Bash commands that read `docs/DECISION_LOG.md` or `docs/PLAN.md`. **What it says.** At the moments a real session has (greps
and reads in Bash), the door delivers the place and the decisions before Claude asks, and they are the ones Claude then
pursues. **What it does NOT say.** Whether the session would have done worse without it (no session without the door on the
same task); the noise's cost beyond its characters.

## D-127's door in the owner's second session in the clone: inside the clone at last; two injections before Reads, the decisions it named among those the session pursued; no Bash call reached it because the installed matcher left Bash out (R-588, R-589) — 2026-10-14 · **the prompt kept the session in the clone (28 tool calls, none outside); the door injected before the first Read of `fivem_turn.py` (D-207, D-244, D-410, …) and of `fivem_entry_arbitration.py` (D-480, …), and said nothing again on later Reads and the Edit of `fivem_turn.py` (once per file, by design); of the 12 decision ids the session then looked up in the log, 7 had appeared in the door's injections and 6 in that large game codebase's own hooks' (5 in both), 4 in neither; `lc find` was not called, the session used `graphify affected` (the habit that large game codebase's CLAUDE.md teaches); its 11 greps ran in Bash and were alternations of several names (`a\s*=\|b\s*=\|…`); the door had learned Bash in R-587, but its installed matcher still read `Read|Edit|Write|MultiEdit|Grep|Glob`, so no Bash call reached it: replayed with Bash, it would have spoken at the session's first command (`fivem_turn.py`'s decisions), and added `fivem_interject.py` (D-105, …) and `tests/conftest.py` (D-211, …), files the session never opened with Read**

**Method.** The transcript (`…/0711a3bc….jsonl`, 245 records), as for the first session; the decision ids looked up taken from
the Bash commands that read `docs/DECISION_LOG.md`; the replay through `door.pre_tool_use` with each call's own `cwd`.
**Fixed in the same step:** the matcher is derived from the tools the door reads (`MATCHER-all`), reinstalled in the clone.
**What it does NOT say.** Whether the decisions shown changed what the session did (it would likely have looked up the
same ids through `graphify affected`); a plain-name rule misses alternation greps (open).

## D-127's door in the owner's first session in the a large game codebase clone: no moment reached it; the session searched in Bash and worked in the real a large game codebase (R-584, R-585) — 2026-10-14 · **the door's session-start line arrived; it injected nothing before any of the 125 tool calls, and `lc find` was never called: the session (a question about that large game codebase's open plan, then a base refresh and merges) made 78 Bash calls, 39 of them `grep`, and no Grep or Glob tool call, and named the real a large game codebase in 76 of its Bash commands and a game project folder in 11, reaching them with `cd` from a session rooted in the clone; its 21 Read/Write/Edit calls were in its scratchpad or a worktree of the real a large game codebase; that large game codebase's own hooks injected 32 times, all on Bash; two causes, both the door's: it listened only to the Read/Edit/Write and Grep/Glob tools, and only to paths inside the clone**

**Method.** The session's transcript (`~/.claude/projects/-home-user-AI-Locarness-runs-a large game codebase-clone/e24153f2….jsonl`, 837
records, read on the owner's word, R-585): every tool call with the hook output attached to it (`attachment` records keyed
by the tool call's id), the door's lines told by their prefixes. After R-587 (the door reads Bash, answers each path for
its nearest onboarded project) the same 104 calls replayed through `door.pre_tool_use`: 0 injections, because the work was
in a repository Locarness never onboarded. **What it does NOT say.** Whether the door helps: the session never gave it a
moment. The next session's task stays inside the clone (R-588, R-589).

## D-127's door on a a large game codebase clone, offline: every governing decision before a read and with a grep, bounded, nothing on a broken payload (`spikes/door_game_codebase.py`, R-581, R-583) — 2026-10-14 · **a Read of each of the 30 sampled functions' files named all 55 decisions governing them (largest injection 1,074 characters); a Grep of each name brought `find`'s answer with the right `file:lines` (30/30) and the 55 decisions (largest 813); four broken payloads (none, no path, a path outside the project, a regex) gave nothing; the clone was onboarded by Locarness's own initial run in 91 s (38,348 terms, 36,594 with lines), whose output also shows what onboarding makes of a large game codebase by itself: 112 proposed domains named after folders (`tools` … `tools22`, five of them `decisions…`, the shims), and 0 decisions read from `docs/DECISION_LOG.md` ("871 entry-like lines not read")**

**Method.** A shallow clone of a large game codebase (`git clone --depth 1`, 3,550 tracked files, 82 MB) into `runs/game_codebase-clone`;
the real a large game codebase only read (`git status` clean). `lc init` and `lc start --initial` on the clone (ONBOARD-1, D-107).
`uv run python -m spikes.door_game_codebase runs/game_codebase-clone --out runs/door-a large game codebase`: `find_game_codebase`'s truth (shims
importing exactly a function's name) and its seeded sample (126); per function `door.pre_tool_use` with a Read payload of
its file and a Grep payload of its name, each with a fresh "said once" set; rows in `runs/door-game_codebase/result.json`.

**What it says.** The door's answers are right and bounded on the owner's largest project, at the two moments it is wired
to, from Locarness's own onboarding plus the project's codified decisions. **What it does NOT say.** Whether Claude in a
real session reads them and greps less (the criterion's second half, a session of the owner's with the hooks installed);
the onboarding's domains and decision reading are R-566's open question (R-570 held), not this criterion's.

## L9b on the a real Rust project copy, the first run, lost: attempt 1 ended by LOOP-5 after exact repeats, attempt 2 read for 16 of its 22 steps and left an attribute naming a function it never wrote; `find` called three times (`lc run P-011`, runs 16 and 17, R-565) — 2026-10-14 · **not accepted; attempt 1 (arm) understood the class by step 4 ("I need custom serde handling for this field") and then sent, at steps 9–11, outputs identical to its steps 5 and 6 (the answers they asked for were in the history: both bodies in the prompts of steps 9–11), so LOOP-5 ended it at step 11 with no edit; attempt 2 (thinking) read six sections of `settings_panel.rs` (1,749 lines), `theme.rs`, `workspace_settings.rs` and `issue_table.rs` for 16 steps, its first edit was cut off at 8,336 completion tokens after 115 s, the second added `#[serde(deserialize_with = "severity_seven_deserialize", default)]` without the function, and its budget ended while it checked; `find("PaletteOverrides")` answered right in both attempts, `find("severity_seven_deserialize")` answered "no definition" from the vocabulary written before the run, which was true of the file and would also have been said had the function been written**

**Method.** The copy at `f07753a` (L9a accepted as `b2647ef`, L9b's goals file added, R-548, R-565); P-011 with L9b's request verbatim,
`--budget 20 --hooks prove,minimap,find --goals tests/goals_L9b.rs` (printed `budget 22`), approved by Claude on the owner's word;
`find` the one dark mechanism on (SCREEN-1); the owner's load (Q2_K_XL, 32,756, f16, MTP, the app's Reasoning Budget 8k);
`runs/logs/rust_project-l9b-r1.sh`, 18:02:05–18:12:57. Read from the copy's store (`run_id` 16, 17: every output and result; the
prompts of run 16's steps 9–11 for what the history showed) and attempt 2's branch (`locarness/P-011-try-2`, its diff).

| attempt | profile | steps (budget) | model time | largest prompt | reads / `find` | edits | ending |
|---|---|---|---|---|---|---|---|
| 1 (run 16) | arm | 11 (22) | 24 s | 16,115 | 10 / 1 | 0 | blocked (LOOP-5, exact repeats) |
| 2 (run 17) | thinking (D-117) | 22 (22) | 622 s | 23,768 | 18 / 2 | 1 (+1 cut off) | budget; the attribute without its function |

**Why this instance, read from the record.** The item asks three things (a six-entry list keeps loading, the overrides apply
by their own entry, every severity list the settings show includes `Notice`); its one goal (g5) checks the first two, and
the third, which no goal reaches (R-395), sent both attempts through `settings_panel.rs`'s sections (`palette_section`,
`highlight_colors_section`, `severity_combo`, `issues_section`, `profile_defaults_section`). Attempt 1's repeats are the
model's own: the harness showed the answers; why it re-sent steps 5 and 6 is open (no passing L9b run to compare; L9a's
accepted run had prompts of the same size). Attempt 2's cut-off: 8,336 completion tokens against a cap of 16,384 and the
app's Reasoning Budget of 8k; where the stop came from is open (D-122's "how unread").

**Found.** `find` answers from the vocabulary as written before the run; the run's own edits enter it only after an
accepted commit (D-126 point 1), so a name the run itself wrote is answered "no definition" whether or not it exists.

**What it does NOT say.** A rate; whether `find` helped (it answered three times, rightly each time, and was not the
reason either attempt ended); what L9b needs (a narrower request, more steps, or the swatch list as its own item with a
goal).

## D-126's `find` on a large game codebase, offline: 30 functions by code, every place and every decision found, each answer bounded (`spikes/find_game_codebase.py`, R-556, R-562, R-563) — 2026-10-14 · **place 30/30, domain 29/29 (one test function in no family), decision ids 55/55, every answer within 2,000 characters (largest 774); a text search of `docs/DECISION_LOG.md` for each name found 51/55 and 2 ids that do not govern it; 25 of the 30 functions sit in files above twice `file_clip`, 3 in `fivem_turn.py` (378,282 bytes), 8 under the largest 5 % of the log's decisions; but where a module is governed as a whole, the five decisions shown by head are the module's, the function's own only by id (`_handle_player_spoke`: 16 decisions listed, its 3 own among the 11 by id)**

**Method.** `uv run python -m spikes.find_game_codebase ~/AI/GameCodebase --out runs/find-a large game codebase` (a large game codebase only read; `git status`
clean after). The vocabulary from Locarness's readers over that large game codebase's 2,093 tracked `.py` files (19,211 terms, private ones
included, R-562), the domains from `_decision_graph/families.py` (R-563), the decisions from its 874 shims. Truth: a
function's governing decisions are the shims that import exactly that name from its module (413 functions have one, the
graph's own nodes left out); its place is the reader's span. Sample: seeded (126), at least 3 in `fivem_turn.py`, 10 in big
files, 5 under the heaviest decisions, filled to 30. `find` is called with the bare name, as the model would; the
comparison collects every decision block of the log that mentions the name as a word. Per-function rows in
`runs/find-game_codebase/result.json`.

| measure | `find` | text search of the log |
|---|---|---|
| the right `file:a-b` | 30/30 | – (the log has no places) |
| the code family | 29/29 | – |
| governing decision ids | 55/55 | 51/55, plus 2 that do not govern the name |
| answer size | ≤ 774 chars (bound 2,000) | – |

**What it says.** The vocabulary ties a function in a file that never fits to its lines and to its decisions without reading
the file. The decision log mentions most function names, so a search with the right name finds most decisions; what it
misses (`_detect_player_car_offer` D-380, `_read_active_plan` D-850, `_terms` D-861, one of `_handle_player_spoke`'s three) the
codified graph has.

**What it does NOT say.** Whether the 27B model calls `find` and uses its answer (a real Rust project, GPU, its own go); whether a model's
own search would have used the right name (this comparison gives grep the exact name). The answer's order shows a module's
decisions before the function's own (open, for the owner).

## L9a on the a real Rust project copy, the second run, accepted on the first attempt in 25 of 28 steps with D-124 and D-125 (`lc run P-010`, run 15, R-543) — 2026-10-14 · **accepted in 25 steps and 3 min 24 s (122 s of model time) on the arm (thinking off), commit `b2647ef`; the prompt listed 4 goals and showed `goals_L9a.rs` alone (D-125); the `done` came at step 25, past the 20 the first run had (D-124); the palette and the colour-blind ramp done as the reference (the ramp kept at six, widened where applied); but step 23 also widened `PaletteOverrides.severity` to seven, which L9a's request does not ask for and the reference L9a does not need: on the accepted state a saved six-entry override list no longer loads (L9b's g5 on `b2647ef`: `a six-entry list loads: invalid length 6, expected an array of length 7`), and no L9a goal or a real Rust project test caught it**

**Method.** On the copy at `58c1965` (L9a's goals file, R-542), P-010 with L9a's request verbatim, `--budget 20 --hooks
prove,minimap --goals tests/goals_L9a.rs` (printed `budget 28: 20 + 2 per goal of tests/goals_L9a.rs`), approved by Claude on
the owner's word (R-543); the store migrated to schema v6 on first open; the owner's load as for P-009; `lc run P-010` detached
(`runs/logs/rust_project-l9a-r2.sh`, log beside it), 15:15:15–15:18:39. Read from the copy's store (`run_id` 15: every output and result,
the last step's prompt for the goals heading and the shown files) and the commit's diff; L9b's goals file (RUST_PROJECT_ITEMS) built on a
scratch clone at `b2647ef` in `locarness/sandbox-rust:1`: g5 red, 140 others green.

| attempt | profile | steps (budget) | model time | largest prompt | edits | ending |
|---|---|---|---|---|---|---|
| 1 (run 15) | arm | 25 (28) | 122 s | 15,019 | 12 | accepted, `b2647ef`, 140 tests and 4 goals green |

**What it did.** Steps 1–4 read `theme.rs` in four parts (above `file_clip`, never shown whole; D-096 not built), 5–6 the two
`app_context.rs` functions by name (D-123), 7–9 outside the slice (`PaletteOverrides` twice, `extractor.rs` lines 1–50; notes: who
indexes by `Severity as usize`), 10–16 the variant, icon, label, `parse_word`, both string functions (re-reading `mod.rs` at 11),
LOOP-3's digest at 16 g4 red, 17 `severity_color`, 18–20 the field and both palettes, the digest at 20 the ramp's E0308 at line
140, 21 the call site, 22 the ramp widened where applied (note: "The task says 'colorblind_severity_ramp keeps its six colours'"),
23 `PaletteOverrides.severity` to seven (note: "Now I need to update PaletteOverrides.severity … and fix apply_palette_overrides
which zips palette.severity with o.severity"), 24 `run_tests` green, 25 `done`.

**The overrides edit, read from the record.** The model planned it at step 17 ("update PaletteOverrides.severity to have 7
entries") after reading the struct at 7–8, whose doc comment says "Six entries indexed by `Severity as usize`"; L9a's request
names the palette and the ramp, not the overrides (the overrides are L9b's, R-521). The reference L9a compiles and passes with six
(`apply_palette_overrides` reads the list as it is). No check could refuse it: L9a's goals do not touch the overrides, that real Rust project's 110
tests load no six-entry list, and the frozen goals of L9b are not on the copy yet. The class: a slice's change reaches a contract
the next slice owns, and nothing in the slice keeps it (the **keeps** kind of PROVE-2's goal questions, R-529, R-535).

**What it does NOT say.** A rate (one run); what D-124 and D-125 did separately (both changed between the two runs); whether
attempt 1 of P-009 would have taken it with 28 steps.

## L9a on the a real Rust project copy, the first run, lost: both attempts out of their 20 steps one to three edits short, ending on a compile error in `ui/theme.rs` (`lc run P-009`, runs 13 and 14, R-542) — 2026-10-14 · **not accepted; both attempts did the variant, its icon, label, `parse_word` and both `app_context.rs` functions (the suite at 139 of 140, only g4 red, at step 14 and step 16), then worked the palette in `theme.rs` until the budget ended; attempt 1 widened `colorblind_severity_ramp` to seven against the request's "keeps its six colours" (the existing unit test `colorblind_ramp_replaces_severity_palette` pins six and different neighbours, so that path could not be accepted), attempt 2 spent six steps outside the slice's three files; `theme.rs` (434 lines, 16,335 chars) is above `file_clip` (12,000) and was never shown whole, attempt 1 used six of its 20 steps reading it in parts (four before its edits, two after); the prompt states no step budget**

**Method.** On the copy, L9's unsliced goals file replaced by `tests/goals_L9a.rs` (RUST_PROJECT_ITEMS, R-541), committed `58c1965`;
P-009 with L9a's request verbatim (`lc item add "L9a The variant, its names and the palette" --goal … --primary issues --accept
"cargo test --offline --no-fail-fast" --budget 20 --hooks prove,minimap`), approved by Claude on the owner's word (R-542); the
owner's load (`qwen3.8-27b@q2_k_xl`, 32,756, parallel 1, f16 K/V, MTP, the app's Reasoning Budget 8k), the copy's `wide-32k`;
`lc run P-009` detached (`runs/logs/rust_project-l9a-r1.sh`, log beside it), 14:32:07–14:45:17. Read from the copy's store (`run_id` 13,
14: every output and result, the full digests of steps 11, 14 and 17 of run 13, the prompt of run 13's step 20); each branch
(`locarness/P-009-try-1` `66902c6`, `-try-2` `644c6bc`) built in `locarness/sandbox-rust:1` on a scratch clone.

| attempt | profile | steps | model time | largest prompt | landed edits | 139/140 at | ending, the branch's build |
|---|---|---|---|---|---|---|---|
| 1 (run 13) | arm | 20 | 113 s | 15,007 | 11 | step 14 | budget; E0308 at `theme.rs:337`: the ramp's light half still six, the return type seven |
| 2 (run 14) | thinking (D-117) | 20 | 603 s | 14,556 | 9 | step 16 | budget; E0308 at `theme.rs:112` (the light palette) and `:140` (the ramp where applied) |

**What each attempt did.** Attempt 1: steps 2–5 read `theme.rs` in four parts, 6–7 `severity_to_str`/`severity_from_str` by name
(D-123's lookup, both found), 8–16 the variant, icon, label, both string functions, `parse_word` (LOOP-3's digests at 11 and 14:
first `E0004 … Severity::Notice not covered · at app_context.rs:1123`, then only g4 red, `index out of bounds: the len is 6 but
the index is 6 · at theme.rs:370`), 15–17 the palette to seven (field, dark, light), the digest at 17 `E0308 · at theme.rs:140:
palette.severity = colorblind_severity_ramp(palette.is_dark); (expected … 7, found … 6)`, step 18 widened the ramp's return
type and its dark half to seven (note: "needs to return [Color32; 7]"), 19–20 re-read `theme.rs` (80–145, 310–345) to find what
it had changed. Attempt 2 (thinking): six steps outside the three files (`tests/goals_L8.rs`, `workspace_settings.rs` whole and
too big, `ui/layout.rs` by name and by lines, `ui/settings_panel.rs` by name, `tests/goals_L4.rs`), its notes each about who
indexes the palette before its length changes; the field and the dark palette at 19–20; the ramp not yet decided.

**Why this instance, read from the record (not a cause assigned to the model).** The edits that landed were right in both
attempts; neither had steps left for the palette's last places. Three harness facts carry the step count: (1) `theme.rs` is a
file the run itself edits and sits above `file_clip`, so "Current files" names it without its text; attempt 1 re-read its own
edits at 19–20 (the case D-096 was drafted for, R-101: "until a second case appears"; E19's `pl-input-r3` was the first);
(2) the product path's budget is the item's 20 flat: BUDGET-1's two steps per proof goal (D-077, D-079) are added only by
`bench/runner.py`, so L9a's four goals gave no extra steps (the bench would give 28); (3) the prompt names no step budget, so
neither attempt could weigh attempt 2's exploration or attempt 1's re-reads against the steps left. Attempt 1's seven-entry
ramp contradicts the request line that was in its prompt at every step (read in step 20's prompt); why it followed the digest's
call site instead is open (no passing L9a run to compare). Attempt 2's exploration of L9b's files: the request does not name
the slice's files, and "Current files" lists seventeen other files by name (`settings_panel.rs`, `layout.rs`,
`workspace_settings.rs` among them); why these are listed is not yet read.

**What it does NOT say.** A rate (one run of each profile); whether 28 steps or D-096 alone would take L9a; whether attempt 1
would have turned back at the unit test's red (it never reached a build that compiled after step 17).

## L9 on the a real Rust project copy, the first run, lost: both attempts read for 20 steps and edited nothing (`lc run P-008`, runs 11 and 12, R-516) — 2026-10-13 · **not accepted, no branch (no edit); two harness causes read from the store: (1) `read_part` by name answers a Rust file falsely, `app/src/core/app_context.rs has no function, class, or method named 'severity_to_str'; it has: none` while `severity_to_str` is at line 1121 (the name lookup parses Python only), so attempt 1 walked the 1,145-line file from line 1 in 120-line parts until its budget ended; (2) in attempt 2 (thinking) the prompt reached 23,596 tokens at step 14 and at step 15 every earlier read answer was collapsed to a one-line id list (`-> lines 1-200 of app/src/ui/theme.rs: · ids: RGB, apply, …`), so the model read `theme.rs` again (steps 15–16 and 19–20); the item's four files (434, 902, 1,145 and 1,749 lines) do not fit in what a 32k window keeps**

**Method.** As L8's: the copy at `752e0e0` (L9's goals file after R-393…R-399); P-008 with L9's request verbatim, budget 20,
`prove,minimap`, approved by Claude (R-516); `lc run P-008` detached (`runs/logs/rust_project-l9-r1.sh`, log beside it), 22:14:25–22:19:08.
Read from the copy's store (`run_id` 11, 12: every output, the results of steps 14 and 16 of run 11, the prompts of run 12's
steps 8, 12, 15, 19 searched for a line of step 7's answer: present at 8 and 12, gone at 15 and 19; step 15's "Steps so far").

| attempt | profile | steps | model time | largest prompt | edits | ending |
|---|---|---|---|---|---|---|
| 1 (run 11) | arm | 20 | 44 s | 21,534 | 0 | budget |
| 2 (run 12) | thinking (D-117) | 20 | 236 s | 23,596 | 0 | budget |

**Why this instance and not L7, L8.** L7 and L8 touched two files of 167–260 lines; L9's request needs four files of 434–1,749
lines, and the function it names sits at line 1121 of the largest. The false name answer is reachable only on Rust (on Python
`_span_of` parses the file); the collapse comes when the reads outgrow the prompt budget, which L7 and L8 never did. Attempt 2's
thinking at step 15 had the full plan (the six places to change) and no file text left to change them in.

**What it does NOT say.** Whether the model would take L9 with a working name lookup and room for the files; whether L9 is one
item or three (PLAN-8's slices: the variant, the palette and overrides, the settings' names and lists).

## L8 on the a real Rust project copy, the first run, accepted on the first attempt (`lc run P-007`, run 10, R-509) — 2026-10-13 · **accepted in 8 steps and 71 s (51 s of model time) on the arm (thinking off): four reads (`async_extract.rs`, the parsers, the goals file, `extractor.rs`), `extractor.rs` rewritten with `issue_from_line` and `extract` through it, `async_extract::run`'s copy of the loop replaced by a call to it; LOOP-3's tests at the third edit green (136 tests; proofs 26, the goals of L1–L5, L7, L8), then `done`; commit `c8a603f`; the END-TO-END item (one rule in both extraction paths) taken as one shared function, the class fix the item asks for**

**Method.** As L7's (EXPERIMENTS 2026-10-13): the copy at `ac29c74` (L8's goals file after R-390, R-391); P-007 with L8's request
verbatim, budget 20, `prove,minimap`, approved by Claude (R-509); `lc run P-007` detached (`runs/logs/rust_project-l8-r1.sh`, log beside it),
21:25:14–21:26:25. Read from the copy's store (`run_id = 10`: every output and result) and the commit's diff: `run`'s own loop body
(parse, severity, `Issue { … }`) removed for `issue_from_line`, the `parse_line` import dropped; the `done` summary matches the change.

**What it does NOT say.** A rate (one run); whether the strengthened g2 (R-390) was what kept a one-path solution out (the model
went to both paths from step 1, reading `async_extract.rs` first).

## L7 on the a real Rust project copy, the first run, accepted on the second attempt (`lc run P-006`, runs 8 and 9, R-503…R-506) — 2026-10-13 · **attempt 1 (the arm, thinking off) out of its 20 steps on one compile error it never located: the digest said `error[E0308]: mismatched types · at app/src/features/issues/export.rs:168` and nothing more, `read_part` shows no line numbers, and the model took line 161 for line 168 and edited it twice while line 168 (`out.push("|---|");`, a `&str` to `push(char)`) stayed; D-117 restarted it with thinking and attempt 2 was accepted in 10 steps (276 s of model time), both files, 5 goals and that real Rust project's tests green, commit `248925c`; the first of the harder items (a method with a UI caller kept) taken by the product path**

**Method.** The copy at `6a40e4e` (L7's goals file after ITEMREV-1, R-388…R-392, committed on the copy); P-006 added with L7's
request verbatim (`lc item add "L7 Export the table as shown" --goal … --primary issues --accept "cargo test --offline
--no-fail-fast" --budget 20 --hooks prove,minimap`), approved by Claude on the owner's word (R-506); the model `qwen3.8-27b@q2_k_xl`
(`lms ps`: 32768, parallel 1), the copy's `wide-32k`; `lc run P-006` detached (`runs/logs/rust_project-l7-r1.sh`, log beside it),
21:12:58–21:20:06; D-119 on by default since R-501 (it did not fire: every edit landed). Read from the copy's store (`steps` where
`run_id` in 8, 9: every output and result; the `read_part` results around line 168), the failing line located from step 19's read.

| attempt | profile | steps | model time | ending | compile errors met |
|---|---|---|---|---|---|
| 1 (run 8) | arm, thinking off | 20 | 102 s | budget, branch `locarness/P-006-try-1` | `}` at 169 (fixed in 2 steps), E0277 at 157 (fixed in 1), E0308 at 168 (never fixed) |
| 2 (run 9) | thinking (D-117) | 10 | 276 s | accepted, `248925c` | none: `run_tests` green at step 9 |

**Why attempt 1 lost, and not on the other errors.** The two errors it fixed carry their cause in rustc's first line (`unexpected
closing delimiter`; E0277 names both types, `Vec<&str>` from `&String`). E0308's first line is `mismatched types`; rustc puts the
types and the code in the lines below (the span `168 |     out.push("|---|");` and its label), and `testreport_cargo.failures` keeps
only the first `error[...]` line and the place (D-108). The model then read lines 155–175 three times (`read_part` answers with the
lines but no numbers), counted to the `push_str(lbl)` line (161), and changed it twice (`&labels` to `labels.iter()`, `*lbl`); the
error stayed at 168 and the steps ran out. Attempt 2 wrote `push_str("|---|")` from the start, so it never met the error: the
attempts do not compare on it.

**What it does NOT say.** Whether the arm takes L7 when the error's code and label are shown (one run); whether thinking or the
fresh start won attempt 2 (D-117 changes both); how L8 and L9 go.

```bash
LOCARNESS_WORKSPACE=runs/rust_project-copy uv run lc runs                     # the two attempts
sqlite3 runs/rust_project-copy/.locarness/project.db "select result from steps where run_id=8 order by rowid limit 1 offset 18"   # lines 155-175, no numbers
git -C runs/rust_project-copy show --stat 248925c                             # the accepted change
```

## D-119's screening: E15 × 10 with `edit_places` on D-104's arm (`pl-editplace-e15-r1..r10`, R-367, R-385, R-386, R-387) — 2026-10-13 · **7 of 10 fully right, as D-104's two screenings on the same arm (7 of 10); D-119 answered 9 edits that did not land, in 5 runs, every answer naming the right place; the next landed edit covered the named place after 7 of the 9 (2 of them by rewriting the file), and in r3 the model's next note quotes the answer's fact; no no-op episode reached three (the record: 20 of 196 E15 attempts); the three losses are `parse_ref` widened to four values under its callers (r1, r5) and a right state out of steps before `run_tests` (r6), none of them D-119's case; found: the model twice copied `startswith("$")` into its `old` as `startswith("")` (r3 step 15, r5 step 10), the drop in its own raw output**

**Method.** `runs/logs/pl-editplace-e15.sh` (throwaway, kept beside its log): `bench.run --model qwen3.8-27b@q2_k_xl --items E15
--hooks prove,minimap --no-profiles --restarts 0 --context 16384 --max-output 4096 --cfg edit_places=true`, ten times, 20:10–20:33,
every `bench.run` exit 0; the load checked first (`lms ps`: 32768, parallel 1; the server `--ctx-size 32756 --parallel 1
--cache-type-k f16 --spec-type draft-mtp`). Read with `runs/logs/pl-editplace-read.py` (per run: ending, the steps where D-119's
code was counted, `EDIT-PLACE-NOTE`/`-MISS` from the store's `metrics`, missed `old`s, no-op episodes), every non-accepted run step
by step (`pl-noopcheck2-steps.py`: note, call, result), and each D-119 answer with the three steps after it. The record's baseline:
`runs/logs/d119-record-count.py`, every E15 item run and attempt since `pl-view-r1` (mixed arms), this screening excluded.

| run | ending | steps | hidden | regressions | fully right | D-119 answered (step, kind) |
|---|---|---|---|---|---|---|
| r1 | budget | 28 | 9/10 | 23 | no | 9 note, 21 note, 22 note |
| r2 | accepted | 20 | 10/10 | 0 | yes | 11 note |
| r3 | accepted | 25 | 10/10 | 0 | yes | 7 miss, 15 miss |
| r4 | accepted | 28 | 10/10 | 0 | yes | 22 note |
| r5 | budget | 28 | 9/10 | 23 | no | 10 miss, 16 miss |
| r6 | budget | 28 | 10/10 | 0 | no | — |
| r7–r10 | accepted | 28, 24, 25, 20 | 10/10 | 0 | yes | — |

| arm | E15 fully right | episodes of 3+ no-ops | missed `old` per run |
|---|---|---|---|
| D-119 (this screening) | 7 of 10 | 0 of 10 | 0.80 |
| D-104's two screenings, the same arm (`pl-noopcheck-e15-*`, `pl-noopcheck2-e15-*`) | 7 of 10 | 0 of 10 | 0.20 |
| the record since `pl-view-r1` (mixed arms, attempts counted) | 110 of 183 item runs | 20 of 196 | 0.28 |

**What followed each answer.** r1 step 9 (the note's `isdigit` at line 63, outside `old` 19–24): step 10 rewrote the file. r1 steps
21, 22 (the note's names inside `old`; the bug was `fullmatch` at line 48, inside it too): 22 re-sent 21 exactly, 24 landed on that
function. r2 step 11 (names inside `old` 8–20): 13 landed on line 20. r3 step 7 ("your `old` has `…, i), i)`" at line 71): 8's
note says "my old text had a typo (extra `, i)`)", 9 landed there. r3 step 15 (line 28's `"$"` missing from `old`): 17 rewrote the
file. r4 step 22 (names inside `old`): 23 ran the tests, the change was already in. r5 step 10 (line 79's `"$"` missing): 12
landed on lines 63–79 with the `"$"`. r5 step 16 (line 19 differs): 18 and 20 missed elsewhere, 22 landed elsewhere: not followed.

**The losses (read step by step).** r1: step 14 rewrote `refs.py` so `parse_ref` returns four values; step 16's digest showed
`(0, 0, False, False) != (0, 0)`; steps 17–26 went to the tokenizer; step 28's note names the four-tuple under its callers, no
steps left. r5: three failures at step 22; step 24 widened `parse_ref` to four values; 23 regressions at the end. r6: the same
widening at step 13, repaired by step 27 with a separate `parse_ref_with_abs`; the state is right (10/10, no regression) but
the budget ended after the edit, before `run_tests` and `done`. This is the class of D-104's E15 losses (EXPERIMENTS, D-104's
second screening) and of R-240 (no new E15 mechanism).

**The dropped `$`.** In r3 step 15 the model's `old` has `rest.startswith("")` and its `new` in the same output has
`rest.startswith("$")`; in r5 step 10 the `old` has `startswith("")`, the prompt had `startswith(\"$\")`. `steps.output` is the
server's text (`locarness/run.py:249`). So the model dropped the character while copying; why (sampling at 0.3, D-103; the
tokenizer) is open. D-119's answer named the line and the difference both times.

**What it does NOT say.** Whether D-119 changes the fully-right rate (10 runs against 10; 7 = 7); whether it shortens no-op
episodes (none of 3+ occurred on either arm, the record's rate is about one attempt in ten); why this arm had four times the
missed `old`s of D-104's (one run, r5, has four); whether the model reads the answer or the file it re-read after it (5 of the
7 covered places came after a `read_file`).

```bash
runs/logs/pl-editplace-e15.sh > runs/logs/pl-editplace-e15.log 2>&1      # the screening, about 25 min on the GPU
uv run python runs/logs/pl-editplace-read.py                            # the table above
uv run python runs/logs/pl-editplace-read.py pl-noopcheck2-e15          # D-104's arm with the same reader
uv run python runs/logs/d119-record-count.py                            # the record's baseline
uv run python runs/logs/pl-noopcheck2-steps.py pl-editplace-e15-r5 E15  # one run step by step
```

## Why breakcheck drops the bytecode after writing a mutation (R-381 Q3) — 2026-10-13 · **reproduced: a same-length mutation written within the second of the cached real code runs the cache, so the test stays green and the guard reads as unprotected (a false FAILED, never a false PASSED); with the cache dropped right after the write the mutation runs and the test goes red; `breakcheck.apply_mutation` now drops it (break check BREAK-mutation-bytecode), 232 PASSED, 0 FAILED after the fix**

**Method.** `spikes/bytecode_demo.py`: entry STEP-1-retry's guard (`locarness/run.py`, `self.length_cutoffs >= 2`) mutated to a
same-length `>= 1`; the test run once on the real code first (as breakcheck's positive control does, which caches the module), the
mutation written and the file's mtime set back to the original's (the "same second" forced, so the result does not depend on
timing); the test run with the cache left, then again with the cache dropped after the write; the file restored each time. Found by
R-378's break-check agent (STEP-1-retry with `>= 1` read green twice under breakcheck, red by hand).

| the cache after writing the mutation | the test | what ran |
|---|---|---|
| kept | green | the real code from the cache (the false result) |
| dropped | red | the mutation |

**Why it matters.** `breakcheck.py` is the instrument behind every guard (BREAK-1, R-025): a false FAILED makes a working guard look
unprotected and invites a wrong "fix". It could never make a broken guard look protected, so no PASSED in the record is in doubt.
Restoring already dropped the bytecode since 2026-10-07; writing the mutation did not.

```bash
uv run python -m spikes.bytecode_demo                       # the two rows of the table
uv run python tests/breakcheck.py --show BREAK-mutation-bytecode   # the guard on the fix
```

## Where D-104's case occurs: per item over the record (R-380 Q1 a, no GPU) — 2026-10-13 · **96 of 1,039 item runs since `pl-view-r1` carry it (119 episodes), on 15 of 20 items; E15 37 of 196 runs, E09 10 of 68, E08 9 of 138, E13 7 of 76, E14 7 of 34, E17 7 of 21; the runs that carry it are fully right far less often than their item (E15 9 of 37 against 60 %, all 34 of 96); at about one run in five on E15, a screening that sees ten firings needs some fifty E15 runs, and the two screenings' 2 firings in 20 runs are what that rate predicts (about 4)**

**Method.** `runs/logs/d104-case-count.py` (throwaway): every product-loop item run since `pl-view-r1`, first attempts and
restarted attempts both (`item_runs(…, attempts=True)`); R-216's unit: a no-op episode (`bench.records.noop_episodes`) whose
first no-op re-sends the run's own last landed edit of that file (`locarness.noop.own_resend`'s rule: the edit's `new` or
`content` inside the no-op's `old` or `content`, or the reverse) with no test digest (`^\d+ tests? ran`) in any result from that
edit's step to the no-op. "Fully right" from `summary.json` (accepted, hidden all passed, no regression); an earlier attempt of a
restarted item counts as not right (it was lost). The item's own rate: final attempts only.

| item | runs | runs with the case | episodes | of those runs fully right | the item's fully right |
|---|---|---|---|---|---|
| E15 | 196 | 37 | 44 | 9 | 110 of 183 (60 %) |
| E09 | 68 | 10 | 14 | 5 | 53 of 66 (80 %) |
| E08 | 138 | 9 | 12 | 5 | 101 of 131 (77 %) |
| E13 | 76 | 7 | 9 | 3 | 56 of 74 (76 %) |
| E14 | 34 | 7 | 8 | 3 | 27 of 33 (82 %) |
| E17 | 21 | 7 | 9 | 2 | 15 of 19 (79 %) |
| E11 | 70 | 5 | 5 | 2 | 60 of 69 (87 %) |
| others (E03, E05, E06, E12, E16, E18, E19) | 330 | 14 | 18 | 5 | – |
| E01, E02, E04, E07, E10, E20 | 125 | 0 | 0 | – | – |
| all | 1,039 | 96 | 119 | 34 | – |

**Read.** The case is not rare on the record (one run in eleven overall, one in five on E15 and E14, one in three on E17's 21
runs); it is rare per screening: at E15's rate, five runs expect about one firing, and twenty runs over E15 and E14 expected
about four where two came. The association with losing runs is strong (35 % fully right against 60–87 %), but it is not a cause:
the case arises in runs that are already stuck (R-216: 31 % of unchecked episodes ended without a landed edit against 17 % with a
check, a thin margin).

**What it does NOT say.** Whether D-104 helps (no run here had it on except the twenty screened); that the case causes the losses.

## D-104's second screening: E15 × 5 and E14 × 5 on the first screening's arm (`pl-noopcheck2-*`, R-365, R-373, R-374) — 2026-10-13 · **D-104 never fired: none of the ten runs had its case (a no-op re-sending the run's own last edit with no check since), so the instrument was not exercised and criterion (2) is neither met nor missed on D-104's own terms; E15 3 of 5, E14 4 of 5 fully right; the three losses are `budget` endings of other classes (E15 r4, r5: `parse_ref` widened under its callers and repaired too late; E14 r2: ROUND with a negative `n`, the model's arithmetic on `Decimal.quantize`), read step by step**

**Method.** `runs/logs/pl-noopcheck2.sh` (git-ignored, kept beside its log after the reboot wiped the scratchpad): `bench.run
--items E15` × 5 then `--items E14` × 5, `--hooks prove,minimap --no-profiles --restarts 0 --context 16384 --max-output 4096 --cfg
noop_runs_checks=true` (the first screening's arm, R-373 a: no restart, so the first attempt is what is measured), the model
`qwen3.8-27b@q2_k_xl` on the owner's load after a reboot (`--ctx-size 32756`, parallel 1, f16, flash attention, MTP), 17:20–17:38,
every exit code 0 (the script records `bench.run`'s own; the previous sessions' scripts printed `date`'s, see below). Read with
`runs/logs/pl-noopcheck2-read.py` (per run: the ending, where D-104's line `no test had run since step` appears in a result, R-099's
no-op episodes from `bench.records.noop_episodes`), which reproduces the first screening's table exactly when pointed at
`pl-noopcheck`; every lost run read step by step from its store (`runs/logs/pl-noopcheck2-steps.py`: note, call, result) and
compared with the item's winners.

| run | ending | steps | s | hidden | regressions | D-104 fired | no-op episodes (start, no-ops, resends, broken by) |
|---|---|---|---|---|---|---|---|
| E15 r1 | accepted | 25 | 131 | 10/10 | 0 | – | – |
| E15 r2 | accepted | 26 | 121 | 10/10 | 0 | – | – |
| E15 r3 | accepted | 18 | 114 | 10/10 | 0 | – | – |
| E15 r4 | budget | 28 | 140 | 3/10 | 38 | – | – |
| E15 r5 | budget | 28 | 184 | 8/10 | 32 | – | – |
| E14 r1 | accepted | 16 | 81 | 10/10 | 0 | – | – |
| E14 r2 | budget | 32 | 176 | 9/10 | 0 | – | (25, 1, 0, 27) |
| E14 r3 | accepted | 14 | 71 | 10/10 | 0 | – | – |
| E14 r4 | accepted | 15 | 70 | 10/10 | 0 | – | – |
| E14 r5 | accepted | 9 | 36 | 10/10 | 0 | – | – |

**E15 r4 and r5, read against r1–r3.** All five runs took the same route: `parse_ref` widened to a 4-tuple (r1 step 6, r2 5, r3
6, r4 12, r5 6), `sheet.py`'s callers broke (`too many values to unpack`), E06's `parse_ref("A1") == (0, 0)` forced the revert to
a 2-tuple, and the flags were then derived from the token text in the parser. The winners reverted at steps 12 (r3, one
`write_file` of `refs.py`) and 15 (r1) and finished at 18 and 25. r4 reverted at 19–21 (a missed `old` at 19, D-119's class), then
landed a parser edit at 23 that calls a helper `_abs_flags` it never wrote, and at 28 `sheet.py` still unpacked four values in
places. r5 reverted at 18, then spent three rounds on its own parser edits (`len()` of an int at 21, `re` used without its
import at 25) and was fixing `sheet.py`'s four-value unpacking at step 28. What decided the instance is how late the revert came
and how many repair rounds the parser edit took, inside E15's known class (a contract change under callers, R-240: no new E15
mechanism); there was no no-op in either run.

**E14 r2, read against r1, r3–r5.** The visible tests went green early; the run lost on one proof, `test_g2_negative_n`
(`ROUND(1234, -2)` must give `1200`, the run's code gave `1234`). From step 15 the notes reason about `Decimal.quantize` and a
multiply-round-divide approach, alternating between the two over steps 15–31 with the same wrong arithmetic (multiplying by
`10**-q` for a negative `q`); three `replace` calls missed their `old` (steps 18, 28, 31, D-119's class) and one no-op (step 25,
`new == old`) was answered by D-099; it did not re-send step 24's text (checked with `own_resend`'s rule), so D-104's case did not
arise. The winners' ROUND passed `g2` on their first check.

**Against the criterion (D-104, fixed before the first screening).** (i) The digest in every unchecked own-resend answer: no
such answer in ten runs (the first screening had two in ten). (ii) No episode of three or more no-ops among those the flag
answered: none answered. (iii) Fully right not below the record: E15 3 of 5 against the arm's 65 of 112 (58 %), not below; E14 4 of
5 against the criterion's 13 of 15 (87 %), one run below by the letter, lost to a class D-104 never touched. Both screenings
together: twenty runs, D-104 fired twice (E14 only), E15 7 of 10, E14 8 of 10.

**Found.** The run scripts of the previous sessions (`think2_*.sh`) printed `exit=$?` after a `$(date …)` substitution, so their
`exit=0` lines carry `date`'s exit code, and their closing line was a literal `set exit=0`; no number of D-117's screening rests on
them (every result was read from the stores), but they are not evidence that those runs exited cleanly.

**What it does NOT say.** Whether D-104 helps: its case is rare on E15 and E14 (2 of 20 runs); a rate (five runs per item); what
a restart would have done (none ran, by design: under the adopted `think_second` default, r4, r5 and E14 r2 would have restarted
with thinking).

## D-117's screening complete: E15 10 of 10, E08 10 of 10 under `think_second` (`pl-think2-e08-r6..r10`, R-369) — 2026-10-12 · **E08 part 2: 5 of 5 on the arm's first attempt (4–9 steps, 19–40 s, hidden 6 of 6, no regression, no invalid step, no cutoff), no restart; the screening as R-359 Q3 set it: E15 10 of 10 (four restarts, all won by the thinking attempt) and E08 10 of 10 (no restart). Against the record: E15 on the arm 65 of 112 since `pl-input-r1`, with D-105's restart on 13 of 19, with thinking on throughout 18 of 19; ten of ten by chance at the `SAME` arm's 13 of 19 (0.68) has a probability of 0.02, at D-105's screening rate (0.8) 0.11. E08 shows no harm and, with no lost first attempt, nothing about the restart there**

**Method.** As part 1 (`think2_e08b.sh`, scratchpad, throwaway), the load checked at 21:54, 21:54:56–21:57:26; the record counted over every product-loop E15 run since `pl-input-r1` without the 9B and this screening, split by the run's `thinking` setting and its `restarts`.

**What it does NOT say.** The probe set's other items (no harm shown only on E15 and E08); the time bar (D-113's is unset; a restarted E15 item costs 13–21 minutes against the arm's 1.5–2.5, the mean over E15's ten 468 s); whether a thinking-only profile (18 of 19 on E15) is the better arm for E15's kind of item (D-112's table already says `think` for it).

## D-117's screening, E08 part 1: 5 of 5 on the first attempt (`pl-think2-e08-r1..r5`, R-368) — 2026-10-12 · **E08 fully right in 5 of 5 (hidden 6 of 6, no regression, no invalid step, no cutoff), every one on the arm's first attempt in 3–8 steps and 16–34 s; no restart, so nothing about `think_second` is measured on E08 yet. Not an outlier: the arm's E08 record since `pl-input-r1` is 50 of 64 fully right, median 25 s and 5 steps; the 45–60 minutes estimated for this part assumed restarts that did not happen**

**Method.** As the E15 halves with `--items E08` (`think2_e08a.sh`, scratchpad, throwaway), the load checked at 21:21, 21:21:13–21:23:04; read from the stores (each run's actions, steps, answer sizes) and compared with every arm E08 run since `pl-input-r1` (`summary.json`: ending, steps, seconds, hidden).

**Read.** Each run read the E07 tests or wrote `sheet.py` at once and was green at its first or second check (r1 and r3 one `replace` after the first check). A clean streak was checked against the record before it was believed (RULE VERDICT-READING): it matches the arm's usual E08 run.

**What it does NOT say.** Anything about the restart on E08 (no first attempt lost); part 2's five.

## D-117's screening, E15 complete: 10 of 10 under `think_second` (`pl-think2-e15-r1..r10`, R-363, R-364) — 2026-10-12 · **E15 fully right in 10 of 10 (hidden 10 of 10, no regression, no invalid step, no cutoff in any attempt); the arm won six on its first attempt (82–148 s); four first attempts lost and every thinking attempt won: two `blocked` (r1, r3, first half) and two `budget` (r7, r9), the ending only `think_second` restarts (`SAME` would have scored both as lost); seconds per item median 137, mean 468 (the four restarted items 794–1,259 s). Against D-105's `SAME` arm on E15 (8 of 10 in its screening; the arm's record 45 of 78) this meets D-105's own effect bar (≥ 9 of 10); the criterion (R-363) is judged after E08 × 10**

**Method.** The second half as the first (`think2_e15b.sh`, scratchpad, throwaway), the load checked at 20:37, 20:37:35–21:15:20; read from the stores as the first half (every attempt's actions, the checks of the two `budget` first attempts, their last four steps, the thinking attempts' notes and the written `refs.py`).

| run | first attempt (arm) | second attempt (thinking) | item |
|---|---|---|---|
| r6 | accepted, 18 steps | — | ✓ 103 s |
| r7 | `budget` after 28 steps: 5, 13, 5 tests red at its checks (steps 4, 12, 22), two missed `old`, the last steps reads | 13 steps, 868 s of model time: `parse_ref` kept at two values, `ref_flags` and `parse_ref_full` beside it | ✓ 979 s |
| r8 | accepted, 20 steps | — | ✓ 110 s |
| r9 | `budget` after 28 steps: its 28th step `run_tests` green (54 tests, 4 proofs, 77 regression proofs), so the arm's own work was right with no step left for `done` (the class read on 2026-10-12, "budget endings") | 11 steps, 815 s: `Ref` gains defaulted flags, `parse_ref` kept at two values | ✓ 989 s |
| r10 | accepted, 15 steps (one LOOP-4 circle) | — | ✓ 82 s |

**Read.** The widened trigger did its work in both of this half's losses; one of them (r9) was a right state that ran out of steps, where a thinking attempt repeats work the arm had finished (GREEN-1 fires only on a repeated green `run_tests`; a first green check at the last step has no step after it). All four thinking attempts chose the compatible contract in their notes before the first edit. Cost: a restarted item 13–21 minutes against the arm's 1.5–2.5.

**What it does NOT say.** E08 (the other item, R-359 Q3); a rate beyond these ten (E15's arm base 45 of 78, 58 %; four restarts in ten here, near the arm's 42 % loss rate); whether r9's kind (green at the last step) is better answered by a `done` the harness takes on a green last check than by a thinking restart (not built; GREEN-1's neighbour).

## Why the edits do not land: the re-sent and the missed `replace` read call by call (the owner's question after R-365) — 2026-10-12 · **neither is a broken command or a harness fault: in both lost first attempts the model's note names the change it wants (`_REF.fullmatch(src[i:])` → a match at position `i`, inside `tokenize`), and its `replace` anchors on the regex constants at the top of the file instead, 40–50 lines above that call. r1: step 17 landed (a new constant `_REF_START` appended under `_REF`), then five replaces whose `new` is a copy of `old` (the two constant lines, unchanged), so the call the note names is never in an edit. r3: the `old` of steps 9 and 11 are the file's lines 20 and 22 without line 21 between them, a comment the model itself wrote at step 7. Over the record: all 153 "nothing changed" answers are `old == new` exactly (82 item runs, a median of 7 lines); of 163 missed `old`, against the file rebuilt at that step: 31 match exactly one place with one line of it left out (r3's kind), 5 one place with the spaces at line ends ignored, 4 with a literal `\n` read as a line break, 1 with the indentation ignored, 122 none of these. A first count ("62 by spaces") tested only whether the whole `old` begins or ends with a space, which indented code always does; it is withdrawn**

**Method.** No GPU. The stores of `pl-think2-e15-r1` and `-r3`, first attempts (`E15-a1-work`): each `replace`'s `note`, `old` and `new` as the model sent them, compared with the file at the end of the attempt (the same as after its last landed edit, since nothing landed later) by `grep -n`; the prompt of r3's step 9 searched for the lines. Over every item run since `pl-input-r1`: each `replace` answered "nothing changed" tested for `old == new` (`noop_shapes.py`); each answered "`old` occurs 0 times" compared with the file rebuilt from the item's start state and the run's landed edits up to that step, by the tolerance that finds exactly one place, tried in order: a literal `\n`, line-end spaces, all surrounding spaces, one line left out (`miss_kinds.py`; both scratchpad, throwaway).

**Read.** The harness answers both cases with facts that are true (D-099: "this text is what step 17 wrote … if it is a new change, it is not in `new` yet"; "`old` occurs 0 times"), and neither answer says where the thing the note names is. In both runs the line to change (`if ch == '$' or ch.isalpha(): m = _REF.fullmatch(src[i:])`, r1 line 61; `if _REF.fullmatch(word):`, r3 line 72) was in the file and in the prompt the whole time. Two cases on one item, one pattern: an anchor chosen at the constants the model had just been editing, not at the call it describes. Whether an answer naming that place ("your note names `fullmatch`; it is at line 61, outside your `old`") would end the loop is a hypothesis, not tested. A first similarity search for r3 matched the wrong lines (it ranked by character similarity); the grep above is the reading.

**What it does NOT say.** How often the note's named symbol lies outside `old` across the 153 no-ops (not counted: the file at each step is not stored, only rebuilt by replaying the edits); whether tolerant matching (spaces, a skipped line) would place the 97 "other" misses correctly.

## D-117's screening, first half: E15 × 5 under `think_second` (`pl-think2-e15-r1..r5`, R-363) — 2026-10-12 · **5 of 5 fully right (hidden 10 of 10, no regression, no invalid step, no cutoff); the arm won three on its first attempt (147, 126, 86 s), two first attempts ended `blocked` and both thinking attempts won (r1 in 14 steps, r3 in 9; 1,259 s and 794 s per item with both attempts); the feasibility criterion met twice: a lost first attempt restarted with thinking and the thinking attempt's actions all valid within the cap (largest answer 9,296 tokens of 16,384, the thought held at the app's 8,192). Seconds per item: median 147, mean 483**

**Method.** As the feasibility run (the owner's load checked at 19:49, the Reasoning Budget 8,192), `bench.run --items E15 --hooks prove,minimap --no-profiles --escalation think_second --context 32000 --max-output 16384` five times in sequence (`think2_e15.sh`, scratchpad, throwaway), 19:50:03–20:30:17. Read from the stores: every attempt's actions, the last five steps of each blocked first attempt with its notes and results, every step of both thinking attempts (note, result, completion tokens, seconds).

| run | first attempt | second attempt (thinking) | item |
|---|---|---|---|
| r1 | `blocked` after 23 steps: steps 19–23 re-send the edit step 17 already made ("nothing changed", D-099) between reads, LOOP-5 | 14 steps, 1,151 s of model time: four test files and the tokenizer read first, `Ref` gains defaulted flags, `parse_ref` kept plain and an absolute-aware parser beside it, the parser switched; green at step 12 | ✓ 1,259 s |
| r2 | accepted, 26 steps | — | ✓ 147 s |
| r3 | `blocked` after 12 steps: `replace` and `read_file` alternating six times, each `replace` refused for an `old` not in the file (R-360's found class) | 9 steps, 750 s: the E06 and E02 tests read, `ast.py`, `refs.py` (`parse_ref` keeps its two-tuple, `parse_ref_abs` beside it) and `tokens.py` written whole, the parser switched, green at step 8 | ✓ 794 s |
| r4 | accepted, 23 steps (GREEN-1 once) | — | ✓ 126 s |
| r5 | accepted, 17 steps | — | ✓ 86 s |

**Read.** Both lost first attempts ended on the arm's known classes, not on the item: a re-sent edit (r1) and a missed `old` (r3), each after the contract had been widened under its callers. Both thinking attempts opened with reads of the earlier items' tests and chose the compatible contract in their notes before the first edit ("keep parse_ref's public behavior compatible"), as every thinking E15 run on record did (R-316, D-109); they cost 8–12 minutes each, the thought near the budget on every edit step (7,720–9,296 completion tokens). The criterion (R-363) is judged after the second half and E08 × 10; against D-105's restart arm on E15 (8 of 10 in its screening) this half is 5 of 5.

**What it does NOT say.** A rate from five runs; the second half and E08; whether a `budget` first ending (none here) is rescued the same way.

**The owner's three questions (R-364), from the stores.** *Why r1 took 21 minutes:* its first attempt used 102 s of model time over 23 steps; the thinking attempt 1,151 s over 14, because 12 of its 14 steps thought to the app's budget (5,280–8,439 completion tokens each, 72–117 s at about 74 tokens per second); the time is the thinking, not the steps. *Why r5 took 86 s and was right:* no thinking, 17 steps of 36–713 tokens (1–10 s each), and the arm made the same contract choice the thinking attempts make (`parse_ref` kept at two values, `parse_ref_full` beside it); r2 widened `parse_ref` to two or four values and passed too; which way the arm goes is the sampled choice (R-217), 45 of 78 on record. *The re-sent edit in r1:* step 17 changed `tokens.py`, no check ran after it, and steps 18, 19, 21, 22, 23 re-sent the same text; D-099/D-100 answered each one ("nothing changed … this text is what step 17 wrote … no test has run since, so run the tests"), the model never ran them, and LOOP-5 blocked the attempt. This is D-104's case exactly (built, dark: an unchecked re-send makes the harness run the checks and quote the failing line instead of the notice); D-104's screening on 2026-10-10 met its instrument (2 of 2) and missed criterion (2) on one E14 run that re-sent four more times after the digest.

## D-117's feasibility run on E15 (`pl-think2-feas-e15-r1`, R-362) — 2026-10-12 · **the arm's first attempt won: accepted in 25 of 28 steps, 148 s, hidden 10 of 10, no regression, 0 cutoffs, so no restart happened and the feasibility criterion (a lost first attempt restarts with thinking and that attempt produces valid actions within the cap) is not measured; the restart path is shown only by the scripted tests**

**Method.** The owner's load (Q2_K_XL, `--ctx-size 32576`, parallel 1, f16, MTP on; `lms ps` 32768, no TTL; the app's Reasoning Budget at 8,192, R-361); `bench.run --model qwen3.8-27b@q2_k_xl --label pl-think2-feas-e15-r1 --items E15 --hooks prove,minimap --no-profiles --escalation think_second --context 32000 --max-output 16384` from `main` at `19cde54`'s parent, 19:38:29–19:40:58; read from the store.

**Read.** The arm took E15's usual path: `Ref` gained fields at step 1, `parse_ref` widened, 11 then 12 tests red (steps 11, 18), a `replace` refused for a missing `old` (step 4) and one refused because it would not parse (step 15, D-098), then at step 21 `parse_ref` returns two values for a plain reference and four for an absolute one, which kept its callers working; green at step 24, `done` at 25, three steps short of the budget. The largest answer was 714 tokens: the 16,384 cap was never near. One run on the arm is no rate (the arm's E15 base since `pl-input-r1`: 45 of 78).

**What it does NOT say.** Anything about the thinking attempt; whether `think_second` raises E15's rate (criterion 4: E15 × 10 and E08 × 10, R-359 Q3).

## The record's `budget` endings read (the owner's question after R-359) — 2026-10-12 · **"budget" is the step budget (20 plus 2 per goal: E15 28, E13 34, E16 40), never the context: the largest prompt in these runs is 15,113 tokens in a 32k window and about 12,400 in a 16k one. Of the 28 since `pl-input-r1`, 15 are the retired 9B (`pl-9b-r1..r3`) and 3 a deliberate two-step cap (`pl-q2budget-e08-r1..r3`, R-313); the 10 real ones are the 27B arm without thinking on 2026-10-10 and 11: E15 × 8, E13, E16. E15's are its contract change under callers (PLAN-8's case): four of the eight ended with the code fully right (hidden 10 of 10) and no step left for `done`. E13's run spent 19 steps on `replace` calls whose `old` text was not in the file. Thinking took E15 3 of 3 in 8–11 steps (R-316)**

**Method.** No GPU. Over `bench.records.labels_since("pl-input-r1")` (223 product-loop labels, 688 item runs): every item whose `summary.json` entry ends `budget`, with its steps, seconds, hidden score, guards and the mix of actions; for the ten 27B-arm runs, the store's steps (`<item>-work/store.db`): every check's result (the LOOP-2 auto-tests and `run_tests`), the largest `prompt_tokens`; for `pl-newly-r2` E15, `pl-restart-r1` E13 and `pl-restart-scr-e15-r5` E15 every step's note, call and result; for E13 the failed `old` texts against the file as the model had just read it. The missed-`replace` count over every item run. Runnable:

```bash
uv run python -c "
import json; from bench.records import labels_since
for d in labels_since('pl-input-r1'):
    for it, r in json.loads((d / 'summary.json').read_text())['items'].items():
        if r.get('end_reason') == 'budget': print(d.name, it, r['steps'], r.get('hidden_passed'), r.get('hidden_total'))"
```

| run | steps | hidden at the end | what used the steps |
|---|---|---|---|
| `pl-newly-r2` E15 | 28 | 10/10 | `parse_ref` changed to a 4-tuple at step 3, 13 tests red; 25 steps repairing callers and the tokenizer's `$` branch (three no-op resends answered by D-099); the 2-tuple restored at step 28, the last |
| `pl-rolenow-R0-r4` E15 | 28 | 10/10 | the first green check at step 28, the last |
| `pl-restart-r1` E15 | 28 | 9/10 | the first green check at step 27 |
| `pl-files2-e15-r2`, `pl-q2nt-e15-r3` E15 | 28 | 10/10 | the last check 12 and 1 red; the edits after it right |
| `pl-restart-scr-e15-r5` E15 | 28 | 9/10 | tests and goals green at step 11; one regression proof red (E06's: `tokenize("foo")` must raise, the new tokenizer made it a name); 17 steps reading tests and the tokenizer, a cutoff |
| `pl-files-e15-r3`, `pl-files2-e15-r1` E15 | 28 | 7/10, 5/10 | still repairing |
| `pl-restart-r1` E13 | 34 | 9/10 | tests green at step 10, two goals red; steps 14–34: 19 `replace` calls refused with "`old` occurs 0 times", the `old` texts differing from the file by a literal `\n` (step 14), a trailing space (22), a comment line the model meant to add (34); LOOP-5 counts exact repeats only, so none blocked |
| `pl-plain-r3` E16 | 40 | 9/9 | one test and one goal red from step 13 to 40 (`unexpected character '$'` in the tokenizer) |

**Missed `replace` over the record:** 162 of 4,477 edits in 74 of 688 runs; a streak of three or more in 12 runs (7 accepted, 3 blocked, 2 budget); E13's 19 the longest. No planned measure answers a missed `old` with where the nearest text is (checked: LOOKUP-1 is about searches, D-098 and D-099 about edits that land or repeat, FEED-7, CALL-1).

**What it says for D-117.** The arm's `budget` endings are E15's class, and four of eight were right code without a step left; the thinking profile took E15 3 of 3 in 8–11 steps, so a thinking second attempt after `budget` answers the class where it lies. PLAN-8's contract-preserving slices (planned, R-274) would split E15 before a run instead.

**What it does NOT say.** Whether a larger step budget would have let the four right E15 runs finish (likely for two, which were green at steps 27 and 28; the time cost is D-080's bar); anything about the 9B; a rate for thinking on E15 beyond R-316's three runs.

## L5 on the a real Rust project copy, the first run, accepted (`lc run P-005`, run 7, R-355) — 2026-10-12 · **accepted in 9 steps and 67 s (42 s of model time) on the arm: the viewer state file read once through in four parts, the field added with `#[serde(default)]`, `open_file_with_cap` setting it from the rope's loaded bytes and the status line carrying it, `open_text` setting 0; LOOP-3's tests at the third edit green (126 tests, the 16 goals of L1–L5), then `done`; the harness committed `9aee09b`. All five of RUST_PROJECT_ITEMS.md's items are now accepted on the arm (L1, L2, L4, L5 on the first run, L3 on the third, its two losses the harness's)**

**Method.** As L4's: the goals file restored from the copy's history (`git show 7a8f614^:tests/goals_L5.rs`, the `/tmp` backup gone with the 17:31 reboot; the file was committed on the copy once, `a81f982`, so it is the compiled one) and committed on the copy (`de494a4`); the load checked again (unchanged: `lms ps` 32768, parallel 1, no TTL; `--ctx-size 32576`); `lc run P-005`, log `runs/logs/rust_project-l5-r1.log`, 18:20:42–18:21:49. Read from the store (`run_id = 7`; step 7's prompt searched for how the edited file is shown).

| steps | what |
|---|---|
| 1–4 | `read_part viewer_state.rs` 1-80, 80-200, 200-350, 350-484: once through, no repeat |
| 5 | `replace` in `domain/log/mod.rs`: `#[serde(default)] pub skipped_bytes: u64` |
| 6 | `replace` in `viewer_state.rs`: `skipped = size - rope bytes` when `partial`, else 0; the status `Loaded N lines (partial, skipped M bytes)` when it is above 0, the old partial line kept for 0 |
| 7 | `read_part` 155-200 of the file it had just edited (the known re-read) |
| 8 | `replace`: `skipped_bytes: 0` in `open_text`; LOOP-3 ran the tests at this third edit: `126 tests ran, all passed · proofs … goals_L1 … goals_L5: 16 tests ran, all passed` |
| 9 | `done` |

**Read.** The same shape as L4's: the file read once through, one re-read of the file just edited, the edits right on the first try. **The "already present" note again:** step 6's note says `LogFileMeta` "already has `skipped_bytes`", and `done`'s note "already had", while step 5 added it. In both runs the note follows a prompt whose "Current files" section shows the file with the model's own edit in it and no mark that the edit is the run's (the step history lists the `replace` with its arguments; the file heading is the bare path); L4's step 8 is the same. Two cases, one pattern; whether a mark on the heading would change the note is a hypothesis, not tested (R-357 put the summary's accuracy under FEED-6). The `done` summary of this run describes the work correctly.

**What it does NOT say.** A rate (one accepted run per item); whether the rope's byte count equals the bytes read from disk on a non-UTF-8 file (the goal asserts the rope's count; `from_utf8_lossy` can change the length); the time as a bar; anything about the records (R-352).

## L4 on the a real Rust project copy, the first run, accepted (`lc run P-004`, run 6, R-353) — 2026-10-12 · **accepted in 9 steps and 61 s (40.5 s of model time) on the arm: the engine file read in two parts, the click payload of a correlation id cut to the id in `HighlightEngine::evaluate_line` and the rule added in `builtin.rs`, 123 tests and the 13 goals of L1–L4 green on the first `run_tests`; the harness committed `cd2aae9`. The item needed two files, not the one RUST_PROJECT_ITEMS.md named: before the run a clickable `CorrelationId` fell to `_ if c.clickable => Some(m.as_str())`, the whole `correlationId=ab12-cd34`; the model found that at step 4 from the code, before any test said so**

**Method.** The copy at `021d8a0` (L1–L4's goals files in `tests/`, P-004 approved, `["prove", "minimap"]`, `cargo test --offline --no-fail-fast`); the model `qwen3.8-27b@q2_k_xl` as the owner loaded it (`lms ps`: context 32768, parallel 1, no TTL; the server's flags `--ctx-size 32576 --parallel 1 --cache-type-k f16 --spec-type draft-mtp`, 180 fewer than the 32,756 of L1's load, immaterial at this run's largest prompt of 11,899 tokens), the copy's `wide-32k`, thinking off; `lc run P-004` with `LOCARNESS_WORKSPACE=runs/rust_project-copy`, log `runs/logs/rust_project-l4-r1.log`, 18:14:22–18:15:23. Read from the store (`steps` where `run_id = 6`: every output and result; step 4's prompt searched for the earlier answer).

| steps | what |
|---|---|
| 1 | `read_file highlight/mod.rs`: refused, 421 lines (14,906 chars) above `file_clip`, "use read_part" |
| 2–3 | `read_part` 1-200 and 200-421: the file once through |
| 4 | `read_part` 160-185, a range step 2's answer held whole in this step's prompt (checked: the answer is in it once, not collapsed); the note names the finding: the payload is the full match, the test wants the id |
| 5 | `replace` in `mod.rs`: a `CorrelationId` arm before the shared one, the text after the first `=` or `:`, trimmed |
| 6 | `read_part` 160-200 of the file it had just edited (the known re-read, D-101's class) |
| 7 | `replace` in `builtin.rs`: the rule between GUID (30) and ticket (25), priority 28, clickable, `click_action` `"copy"` |
| 8–9 | `run_tests`: `123 tests ran, all passed · proofs … goals_L1 … goals_L4: 13 tests ran, all passed`; `done` |

**Read.** Both of the run's two spare steps are reads of text the prompt already held (step 4 a sub-range of step 2's whole answer, step 6 the edited file); neither is the harness's collapse of L3's runs 3 and 4 (step 4's prompt carries the answer whole). Why the model re-read the range here is open: the record shows the answer present, not what it attended to. Steps 8 and 9's notes and the `done` summary say the rule "was already present" and was "confirmed", while step 7 added it; the summary is the commit message, so `cd2aae9`'s message misdescribes the run's own work (found, not fixed: what the `done` summary may claim is not checked by anything). **The item's own text was short of the code:** RUST_PROJECT_ITEMS.md said "one file" and the request names only `builtin.rs`; corrected there.

**What it does NOT say.** A rate (one accepted run); whether the request with the engine named would save step 4; the time as a bar; anything about the records (R-352).

## L3 on the a real Rust project copy, the third run, accepted (`lc run P-003`, run 5, R-349) — 2026-10-12 · **accepted in 12 steps and 83 s (55 s of model time) on the arm: the viewer state file read in six consecutive parts with no repeat, one `replace` adding both functions (sorted, deduplicated, wrapping), a compile error on the missing import named by the digest with its line and fixed in one step, 120 tests and the 10 goals of L1–L3 green; the harness committed `5339607`; the two-file class (PLAN-8) taken on the first fair run**

**Method.** As run 4 with the three fixes in (the files cut before the history, the latest answer never collapsed, the range clamp) and only L1–L3's goals files in `tests/`; the copy at `7a8f614`; 17:09:08–17:10:31; read from the store.

| steps | what |
|---|---|
| 1–6 | `read_part viewer_state.rs` 1-60, 60-120, 120-180, 180-240, 240-310, 310-484 (the clamp answered the last: "has 484 lines, so 310-500 ends there" was not even needed, the model asked to the end) — six parts, each kept whole in the history, no repeat |
| 7 | `replace` in `navigation.rs`: both functions (1,581 chars): the seen lines of `visible_issues()` collected without duplicates, sorted, the first above the cursor or the smallest; the mirror for previous |
| 8 | `run_tests`: `the build failed, no test ran: navigation.rs: error[E0425]: cannot find type IssueTable · at navigation.rs:92` |
| 9–10 | the import added; a read of `navigation.rs` (the known re-read of a shown file) |
| 11–12 | `run_tests`: `120 tests ran, all passed · proofs … goals_L1 … goals_L3: 10 tests ran, all passed`; `done` |

**Read against runs 3 and 4.** The same model, the same item, the same request; what changed is what it was shown. Run 3 never saw its read's answer (five identical reads, blocked). Run 4 saw only the latest (two repeats, then the two functions written unsorted, then a later item's goals file broke the build and ate the budget). Run 5 kept every read in the history and read the file once through, then wrote both functions correctly, including the sort that run 4's version lacked, with the whole file in its context. The compile error cost two steps and was named with its line by the cargo digest, as D-108 designed it. The prompts grew to 14,125 tokens with six parts in the history (the cost of keeping the history whole), under the 32k window with room.

**What it does NOT say.** A rate (one accepted run of three; the first two were the harness's); whether the arm takes L3 again (the record so far: run 4's functions were one sort short with half the context, run 5's right with all of it); the time as a bar.

## L3 on the a real Rust project copy, the second run on the fixed harness (`lc run P-003`, run 4, R-348) — 2026-10-12 · **out of budget after 20 steps, the edits on the branch `locarness/P-003-try-2`: ten reads of the viewer state file in parts (two of them repeats of reads whose answers had collapsed to one-liners), the two functions appended to `navigation.rs` at step 13, then `run_tests` reported "the build failed, no test ran: tests/goals_L5.rs … no field skipped_bytes", because L5's goals file sat in the workspace (my setup, not the item's), and the model spent steps 15–19 implementing L5's field; its own L3 work, tested alone afterwards, passes 3 of 4 goals (next from line 5 lands on 9, not 6: the seen lines collected in issue order, unsorted)**

**Method.** As run 3 after the FEED-1-latest fix (the latest step's answer never collapsed); the copy at `a81f982` with the goals files of L3, L4 and L5 in `tests/`; 16:59:07–17:00:52, 20 steps (the budget), 89 s of model time; no restart on the product path. Read from the store (every step, the prompts of steps 1 and 5); the model's branch checked out file by file and run against `goals_L3` without L5's file and without its stray edits.

| steps | what | what the record says |
|---|---|---|
| 1–2 | `read_part viewer_state.rs 1-60`, `60-120` | the file is above the cap (listed by size); the model reads it in parts |
| 3–4 | `read_part issue/mod.rs 1-80` refused ("has 66 lines; 1-80 is not a range inside it"), then `read_file` of it | a refusal for a range past the end; the model recovered with a whole read |
| 5–6 | `read_part 1-60`, `60-120` again | in step 5's prompt the answers of steps 1 and 2 are one-liners ("· ids: ropey::Rope, …"): the fallback collapses every step but the latest, so the model re-read what it had read three steps before |
| 7–10 | `read_part 120-180 … 310-380` | the rest of the file, 60–70 lines a step |
| 11–13 | the import of `IssueTable`, a read of `navigation.rs` (whole in view), `append_file` 53 lines | the two functions, both with wrap-around and `visible_issues()` |
| 14 | `run_tests` | `exit 101 · the build failed, no test ran; 1 file(s) did not compile: tests/goals_L5.rs: no field skipped_bytes on LogFileMeta` |
| 15–19 | reads `log/mod.rs`, adds `skipped_bytes` to `LogFileMeta`, the initializer in `viewer_state.rs` | "unrelated to my changes but blocks compilation of all tests": L5's item, half-done |
| 20 | `run_tests` | still a missing field in another initializer; the budget ends the run |

**The model's L3 work alone** (its `navigation.rs` on the copy's master, L4's and L5's goals files removed): `g2`, `g3`, `g4` pass; `g1` fails at `goals_L3.rs:25` with `left: Some(9), right: Some(6)`: `next_issue_line` collects the visible issues' `seen_lines` in issue order (`[4, 9, 6]`) and takes the first above the cursor instead of the smallest; `prev_issue_line` has the mirror flaw hidden by the goal's data. One `sort` away; the digest would have said exactly this had the build not been broken.

**Read.** Three causes, none the model's decision: (1) **my setup:** a goals file of a later item in `tests/` makes `cargo test` build nothing (RUST_PROJECT_ITEMS.md now says one goals file at a time, the bench's `install` rule); L4's and L5's files are out of the copy until their items run. (2) **the fallback's history:** older `read_part` answers still collapse under the fallback (only the latest was spared after run 3), and on a real Rust project every prompt is a fallback, so a file read in six parts costs re-reads; the class fix is the attempts' order: cut the files to the eight ranked ones before collapsing any step (D-116 amended, break check FEED-1-files-first). (3) **a refusal for a range past the end** cost a step (steps 3–4); the view now answers the lines that exist and says how many there are. The two-file class itself (PLAN-8) is reached and not lost: the functions are in the right file, beside the old ones, with the right shape, and one missing sort. **What it does NOT say:** whether the arm takes L3 on the next run (a third run after the fixes, the owner's go); a rate.

## L3 on the a real Rust project copy, blocked after five reads (`lc run P-003`, run 3, R-347) — 2026-10-12 · **the harness, not the model: every a real Rust project prompt is the prompt builder's fourth fallback attempt (showing every file under `app/` never fits), and that attempt collapses the whole step history to one-liners, the latest step included, so a `read_part` answer never reached the model as content; it asked for the same 80 lines four times and LOOP-5 ended the run; L1 and L2 survived because `read_file` pins a small file whole under "Current files"**

**Method.** As L2 with D-116's ranking on (the copy at `1dd17d4` plus the goals files of L3–L5); the item P-003 (the two-file item: `next_issue_line` and `prev_issue_line` in `navigation.rs` over the table's visible issues); 16:26:47–16:27:07, 5 steps, blocked (LOOP-5: steps 2–5 identical); no restart on the product path (D-105's restart is the bench's). Read from the store: every step's output and result and the prompts of steps 1 and 3 (D-083).

| step | action | tokens | the model's note | the answer |
|---|---|---|---|---|
| 1 | `read_part viewer_state.rs 1-60` | 8,568 / 83 | "check the ViewerState struct for current_line, jump_to_line" | 1,694 chars, the lines |
| 2 | `read_part viewer_state.rs 1-80` | 8,004 / 68 | "understand ViewerState and its methods before implementing" | 2,254 chars |
| 3, 4, 5 | the same `read_part 1-80` | 8,093–8,271 / 68–74 | the same sentence three times | the same lines |

**What the model saw.** Step 1's view, ranked (D-116): `issue_table.rs`, `navigation.rs` and the five goals files whole, 17 files by size, `viewer_state.rs` among the too-big ones (hence `read_part`). Step 3's prompt, "Steps so far": `[2] read_part {… "1-80"} -> lines 1-80 of app/src/features/viewer/viewer_state.rs: · ids: ropey::Rope, Vec<String>, PathBuf, …` — the one-liner (FEED-7's shape: the first sentence plus the identifiers), 672 characters for two steps, no content. `run_prompt.build` tries five shapes and takes the first under the budget; on a real Rust project the first three never fit (every file whole), so the fourth applies, and its history setting is `collapse=len(steps)`: every step a one-liner, the latest too. `WholeView.keep` keeps a read answer whole and `collapse` spares the latest step, but the builder's count overrides both. On the bench attempt one always fits, so the fallback's collapse was never exercised; READ-2 (D-056) named this exact effect in 2026-10-05's words: "a pointer instead of content makes the model ask again".

**Read.** Not a model finding: the model asked for the right thing, was answered, and never shown the answer. The class: the budget fallback must never take the latest step's answer away (the view already says so for its own collapse); the fix is in the builder's attempts (D-116 amended: FEED-1's cut order says what is cut first, and the latest answer is never it). L1 and L2 did not hit it because their reads were whole files, pinned into "Current files". What it does NOT say: whether the arm takes L3 once it sees its reads (the rerun after the fix); anything about the two-file class itself (PLAN-8), unreached here.

## D-116's criterion (1): L1's step-1 view replayed on the copy's start state, path order against the ranking — 2026-10-12 · **the same cut (eight files) shows the grouping module, the goals file and the issues folder whole instead of three sample logs and a small core file; 26,698 characters (about 6,700 tokens) against 8,698; no asset whole; the bench's no-hook prompt byte-identical (the snapshot test)**

**Method.** The copy at `66d15ee` (L1's start state), `WholeView` with the run's roots (`app`, `tests/goals_L1.rs`) and the project config, `shown(file_clip // 3, 8)` (the prompt builder's fourth attempt, the one L1's step 1 took), once without a ranking and once with `make_ranking` on L1's request (the named files by path tail: `issue_grouping.rs`; `group` declared there too), the goals file, Rust's suffixes, no contract reader.

| view | whole | by size | named only | size |
|---|---|---|---|---|
| today (path order) | 4: `assets/README.md`, `sample-app.log`, `sample-ndjson.log`, `core/events.rs` | 17 | 62 | 8,698 chars |
| D-116 (ranked) | 8: `issues/issue_grouping.rs`, `tests/goals_L1.rs`, `issues/mod.rs`, `issues/extractor.rs`, `issues/async_extract.rs`, `issues/export.rs`, `issues/issue_table.rs`, `core/mod.rs` | 17 | 58 | 26,698 chars |

**Read.** The criterion's first half holds: the file the request names and the goals file are whole under the same cut, the folder around them follows, and no asset is whole. The second half holds by construction and by test: the ranking is applied only when the view must cut, and the bench's prompts never do (`test_prompt_snapshot` unchanged, 318 tests green). The cost is the prompt's size under the cut, 6,700 tokens against 2,200, which the 32k window holds with room (the whole first prompt of L1 was 3,926 tokens). What this does not say: whether the model reads less with it (L1 read its named file although the view named it; criterion 2 on L3–L5), or what happens when the request names nothing (R-212: a later form).

## L2 on the a real Rust project copy, the "before FEED-1" baseline (`lc run P-002`, run 2, R-346) — 2026-10-12 · **accepted in 5 steps and 48 s (21 s of model time) on the arm: two reads (the table module, the issue type), one `replace` adding `facet_counts` beside `facet_values` (24 lines, a BTreeMap of sums, count descending then value ascending), `run_tests` green (116 tests, the 6 goals of L1 and L2), `done`; the harness committed the result itself (`1dd17d4` on the copy, the GIT-internal fix under a real run); the step-1 view: 4 files whole, 17 by size, 63 named, the table module among the named**

**Method.** As L1 (the copy at `b5c98ac` plus L2's goals file, red by three compile errors on the start state; the item P-002 from RUST_PROJECT_ITEMS.md's L2 request, `--hooks prove,minimap`, the acceptance `cargo test --offline --no-fail-fast`; the owner's Q2 32k load, thinking off); 16:12:00–16:12:48; read from the store.

| step | action | tokens | s | what |
|---|---|---|---|---|
| 1 | `read_file app/src/features/issues/issue_table.rs` | 4,032 / 52 | 2.9 | "see IssueTable and its facet_values before adding facet_counts" |
| 2 | `read_file app/src/domain/issue/mod.rs` | 5,583 / 88 | 4.0 | the Issue struct |
| 3 | `replace` in `issue_table.rs` | 6,131 / 549 | 8.9 | `facet_counts` after `facet_values`: the sums over all issues, `sort_by` count descending then value |
| 4 | `run_tests` | 6,401 / 42 | 4.0 | `exit 0 · 116 tests ran, all passed · proofs cargo test --offline --test goals_L1 --test goals_L2: exit 0 · 6 tests ran, all passed` |
| 5 | `done` | 6,437 / 93 | 1.6 | acceptance tests pass |

**Read.** Right on the first run again, the addition beside the old function as the spec's rule asks, nothing else in the diff. The prove hook's command named both goals files (L1's goals now regression proofs in effect), the two-file read pattern is L1's (the request names its file; the view's fallback named it but did not show it), and the arm needed 5 of 26 steps. This run is D-116's "before" reading: step 1 shows the named file whole only after the model reads it.

**What it does NOT say.** A rate; the records' value (R-317); the time as a bar; what the model does when the request names no file (none of L1–L5 is that case).

## L1 on the a real Rust project copy, the first run on a real project (`lc run P-001`, run 1, R-340) — 2026-10-12 · **accepted in 7 steps and 38 s (20 s of model time) on the arm (Q2_K_XL at 32k, thinking off): two reads, one `replace` of the merge branch in `issue_grouping.rs`, two re-reads of the file just edited, `run_tests` green (113 tests, the 3 goals), `done`; the harness then crashed at the run's commit because the copy ignores `.locarness/` (fixed, GIT-internal), and the run was finished by code**

**Method.** The copy prepared under D-108 (the Rust sandbox 6 GB / 4 CPUs / 600 s, the crates vendored, the build warm, the copy's tree clean at `66d15ee`); the item P-001 from RUST_PROJECT_ITEMS.md's L1 request (`lc item add … --hooks prove,minimap --accept "cargo test --offline --no-fail-fast"`, approved); the model `qwen3.8-27b@q2_k_xl` as the owner loaded it (32,756, parallel 1, f16, MTP on), the project config's `wide-32k` profile, thinking off (`Config.model()` has no thinking key; the arm is the rule for an unknown task, R-332); `lc run P-001` detached with its log (`runs/logs/rust_project-l1-r1.log`), 16:00:17–16:00:55. Read from the store (every step's output, result and the step-1 prompt).

| step | action | tokens (prompt / completion) | s | what |
|---|---|---|---|---|
| 1 | `read_file app/src/features/issues/issue_grouping.rs` | 3,926 / 56 | 3.3 | "see the current implementation of group and the Issue type before making changes" |
| 2 | `read_file app/src/domain/issue/mod.rs` | 4,425 / 77 | 3.3 | the Issue struct |
| 3 | `replace` in `issue_grouping.rs` | 4,974 / 347 | 6.1 | the merge branch: `occurrence_count += issue.occurrence_count`; `seen_lines` merged, sorted, deduplicated; first and last from it |
| 4, 5 | `read_file issue_grouping.rs` twice | 5,061 / 64 · 5,126 / 75 | 3.5 · 1.3 | "verify the current state of the file" (the file is whole in the prompt: the known re-read class) |
| 6 | `run_tests` | 5,147 / 52 | 1.0 | `exit 0 · 113 tests ran, all passed · proofs cargo test --offline --test goals_L1: exit 0 · 3 tests ran, all passed` |
| 7 | `done` | 5,134 / 71 | 1.3 | acceptance tests pass |

What the model saw at step 1 (from the stored prompt, 10,709 characters of user message, 3,926 tokens): the project conventions with the beside-never-through rule and D-108's limits line ("the harness's edit checks and its reader of signatures and callers are silent … the compiler is the check"); the goals heading naming `tests/goals_*.rs` with the three sentences; **under "Current files" four files whole (`app/src/assets/README.md`, two sample logs, `core/events.rs`), 37 files listed by size as too big, 42 named only under "Not shown (use read_file)", the grouping module and the goals file among the named**; no mini-map lines (inert on Rust by design). Reproduced on the start state: the view's first attempt (every file under `app/` whole up to 12,000 characters) is 221,076 characters, far over the 32k window, so the prompt builder fell to its last attempt (a 4,000-character cap, the first eight files in sorted order whole, the rest named), and sorted order puts `app/src/assets/` first. The bench's `sheet/` (ten files) never reached that budget; that real Rust project's 87 files do on every step. That is FEED-1's territory (the cut order, planned; D-096 is its neighbour): what a real project's view shows first when it cannot show everything. The model coped by reading the two files it needed, at a step each.

**Read.** The first real-project item is right on the first run, with the edit the item asked for and nothing else (the diff is the merge branch alone; the project's 110 tests and the 3 goals green, `cargo test --no-fail-fast` ran all 12 targets). The Rust path of the loop worked end to end: ACCEPT-0 red on the start state (the goals), the sandbox under the project's caps, the cargo digest's two lines at step 6, the prove hook's command on the goals file, the limits line in the conventions. The model's two re-reads of its own edit are the arm's known class (20 of 26 reads on the thinking set, R-302's entry), here 4.8 s of 38. **The crash:** at `done` the harness commits the accepted state; `gitops._add_all` named `.locarness` in an exclude pathspec, and git refuses a pathspec that names an ignored path, so a project that ignores the harness's directory (as this copy does, and as any user project should) could not finish a run; fixed as stage-all-then-reset (break checks GIT-internal, GIT-internal-ignored), and run 1 finished by code (`finish_l1.py`, scratchpad, throwaway: the same `finish_run` the `done` step calls, no model call): `accepted`, commit `b5c98ac` on the copy with the `Locarness-Run: 1` trailer.

**What it does NOT say.** A rate (one run); anything about the records' value (the with-and-without measure, R-317, needs its "without" arm defined); the time as a bar; whether thinking would have done it in fewer steps (the arm needed none of its budget's room: 7 of 26 steps); what the view's fallback costs on an item whose files the model does not know to read (L1's request named the file).

## D-108's criteria (1) and (2): the cargo digest on recorded outputs, and the a real Rust project copy built, tested and goal-checked offline in the Rust sandbox (`rust_project_smoke.sh`) — 2026-10-12 · **a real Rust project builds and tests on Linux with no network (110 tests green: 70 unit, 40 integration), so the Linux port is no item (L6 struck); the first build 96 s under 6 GB and 4 CPUs, later `cargo test` runs 0–9 s; L1's three goals red on the start state with their places; a goals file naming a missing method stops the build before any test runs, and the digest says so in one line; two findings: rootless docker's `--user` and a goal that held on the start state**

**Method.** `Locarness/sandbox-rust:1` built from `sandbox/Dockerfile.rust` (the base `locarness/sandbox:1` plus rustup stable; 50 s). A copy of that real Rust project's tracked files at `4dd5a02` under `runs/rust_project-copy/` (git-ignored; the owner's checkout untouched, R-318). `cargo vendor` once with network on (734 MB under `vendor/`, `.cargo/config.toml` from its output); then every command with `--network none --memory 6g --cpus 4` and the container's root (see the finding): `cargo build --tests --offline` (the warm-up), `cargo test --offline` (green), `tests/goals_L1.rs` from RUST_PROJECT_ITEMS.md then `cargo test --offline --test goals_L1`, `tests/goals_L2.rs` naming `facet_counts` (not yet written) then `--test goals_L2` and the whole `cargo test`. The outputs recorded (`tests/fixtures/cargo_goals_red.txt`, `cargo_compile_error.txt`) and read by `testreport_cargo.digest`; the digest's tests replay them (criterion 1).

| step | result |
|---|---|
| vendor (network on, once) | exit 0, 734 MB |
| warm-up build, 6g / 4 cpus, offline | exit 0 in 96 s (the first run; 1 s when warm); `target/` 6.5 GB |
| `cargo test`, green | exit 0, 110 tests ran, all passed (lib 70, 8 integration files 40), 0 s warm |
| `--test goals_L1` on the start state | exit 101, 3 tests ran, 3 failed: g1 left 4 right 5 at `tests/goals_L1.rs:15`; g2 `[7, 3, 3, 9]` against `[3, 7, 9]` at :22; g3 left 3 right 5 at :33 |
| `--test goals_L2` (a method that does not exist yet) | exit 101: `error[E0599]: no method named facet_counts … at tests/goals_L2.rs:7`; no test ran |
| the whole `cargo test` with both goals files | exit 101, the same compile error: cargo stops before any binary runs |

**Read.** Criterion (2) holds: the image builds, the copy builds offline, the warm-up's seconds are recorded, `cargo test` runs under any timeout once warm, L1's goals are red on the start state, the project's tests are green. The memory question (R-339) is answered for a real Rust project: 6 GB held the first build; whether 2 GB would is not measured (the caps are the project's config, the defaults stay). Criterion (1) holds on the recordings: counts summed over eleven test binaries, each failing test with its assertion and place, the 24 compiler warnings never in the digest. **The shape of a Rust run the loop must live with:** while any goals file names a symbol the model has not written yet, `cargo test` builds nothing and runs nothing, so the digest's one line (the compiler's error and its place) is the whole signal and the project's own tests are invisible until the build passes; that is the compiler as the check (D-108 unit 5), not a defect.

**Found.** (1) **Rootless docker:** this machine's docker is rootless (`name=rootless` in its security options); inside the container the host user is root, and `--user uid:gid` maps to a subordinate uid that cannot write the mount. The bench never noticed because its containers only read the workspace (the model's edits are written on the host); cargo must write `target/`, so `sandbox.user_args()` now omits `--user` under rootless docker and keeps it under rootful (break check SANDBOX-user). (2) **A goal that held on the start state:** L1's third goal as first drafted (`group(group(v)) == group(v)`) passed before any change, because a grouped list has nothing left to merge; rewritten as additivity over a grouped list, red on the start state (left 3, right 5). A goal file written without a compiler is checked by the smoke before it counts (RUST_PROJECT_ITEMS.md's open point, now a rule of the smoke). (3) **libtest's panic line carries a thread id** (`thread 'name' (51) panicked at`), which the first pattern did not expect. (4) **The vendored crates are not the project:** `lc start --initial` on the copy ran past five minutes because graphify crawled the 734 MB under `vendor/`; with `vendor/` in the copy's `.gitignore` the graph builds in 0.7 s. The loop never shows `vendor/` (write roots `app`, list roots `tests`), so the copy's ignore line is the whole fix; a vendored project's onboarding needs the same line (R-269's exclude list is the mechanism, held). (5) **`cargo test` stops at the first failing test target:** with L1's goals red, only 3 of 12 targets ran (the lib, the binary, the goals file) and the project's 40 integration tests never did; `--no-fail-fast` runs all 12 (measured on the copy), so that real Rust project's acceptance command is `cargo test --offline --no-fail-fast`. (6) **A file copy is not a checkout:** `cp` of the tracked files gave a tree git reported as 139 files changed (line endings), which D-035 would refuse; the copy is restored with `git checkout -- .` and its setup committed on the copy.

**What it does NOT say.** Whether the model works with any of it (L1's run, the owner's go, within the hour); the caps a smaller build needs; the time of a first build inside the loop (ACCEPT-0 runs the acceptance before step 1: on a warm copy seconds, on a cold one the 96 s, so a copy is warmed before a run).

## D-112's criterion (2): the mixed probe set once with a profile per item on one load (`pl-profiles-r1`, R-329, R-333) — 2026-10-11 · **8 of 8 fully right, 0 cutoffs; the four arm items at the arm's speed (40–95 s, 1 to 1.4× the arm's record) with thinking off, the four table items with thinking under the 8,192 budget (243–1,049 s); median 168.9 s per item on one Q2 32k load, no reload; the rule's verdict recorded beside each arm item, acting nowhere**

**Method.** The owner's load: Q2_K_XL at 32,756, f16 cache, parallel 1, MTP on, the app's Reasoning Budget at 8,192 (the flags read by the script before the run); `bench.run --set probe --hooks prove,minimap --profiles --context 32000 --max-output 16384` (`profiles_screen2.sh`, scratchpad, throwaway), 21:36–22:26, the local card alone (the rented set had ended at 21:26). The profile per item from D-112's table (E08, E13, E15, E16 `think`), every other item the arm with the rule's verdict recorded (`profile` in the summary entry: `source` default, `why` carries the rule's would-be verdict). The references: the arm's median seconds per item on `pl-restart2` and the rented Q3 thinking cell (R-293's entry).

| item | profile | steps | hidden | s | the arm's s | the rented Q3 think s | longest step's completion tokens |
|---|---|---|---|---|---|---|---|
| E06 | arm (the rule would say think) | 13 | 9/9 | 60 | 64 | 179 | 568 |
| E08 | think | 4 | 6/6 | 243 | 24 | 75 | 9,796 |
| E09 | arm | 11 | 11/11 | 68 | 74 | 266 | 1,290 |
| E11 | arm | 8 | 8/8 | 40 | 53 | 182 | 350 |
| E13 | think | 18 | 10/10 | 850 | 128 | 399 | 8,311 |
| E15 | think | 9 | 10/10 | 563 | 108 | 716 | 8,348 |
| E16 | think | 14 | 9/9 | 1,049 | 110 | 590 | 10,046 |
| E19 | arm | 12 | 10/10 | 95 | 66 | 121 | 3,659 |

**Read.** One load, two modes, no reload: the arm's items ran thinking off on Q2 at the arm's speed and were right (the square's finding again: Q2 without thinking is the arm's equal on these), and the four items the arm loses ran with thinking under the budget and were right, E13 and E16 for the first time on the local card under thinking (E13 18 steps, E16 14; their thoughts at the budget, the completion counts above include the action's text). The price is paid only where the record says the arm loses: 2,705 s on the four thinking items against 263 s on the four arm items; the median 168.9 s per item sits between the arm's 69.8 and the rented thinking set's 204–224, with the thinking items slower here than on the rented Q3 (E13 850 against 399, E16 1,049 against 590: Q2's thoughts fill the budget on every edit step, 74 tokens per second). The rule's verdicts rode along as records: E06 "would say think" (its false alarm, not acted on), E09, E11, E19 "arm".

**What it does NOT say.** A rate (one run per item); the time as a bar (D-113's bar comes from the local probe set under the thinking profile, R-334); whether the four thinking items would be right on the arm this time (the arm's record says 9–11 of 15 on E08 and E15); the cost of the rule's false alarm (not acted on).

## The second probe set with Q3_K_XL and thinking at medium on the rented RTX 5080 (`pl-q3think2-r1..r3`, `pl-q3think2-reg-r1`, R-302) — 2026-10-11 · **24 of 24 fully right, 0 accepted with a regression, regression set 12 of 12, 0 cutoffs and 0 invalid steps in 249 steps, no restart, median 204.0 s per item (the first set 223.8; pooled 213.7): the second set in a row with every probe item ✓✓✓ in both, D-102's shape on the thinking arm; bar 4 (time ≤ 82) missed by 2.6× as before**

**Method.** The first set's flags on the same rented server (llama.cpp, Q3_K_XL at 32,768, Q8 cache, no MTP, `--hooks prove,minimap --thinking --effort medium --context 32000 --max-output 16384`, restarts 1, files first), `--set probe` × 3 and `--set regression` through the tunnel (`q3think2_set.sh`, scratchpad, throwaway), 18:44–21:26, while the local card ran the budget checks (the CPU shared, HANDOVER §5: the seconds are not a bar). Read with `spikes/bars_report.py pl-q3think pl-q3think2` and the compact per-step pass of the first set's reading (`read_set.py`) over the 36 stores.

| bar | `pl-q3think` | `pl-q3think2` |
|---|---|---|
| fully right (≥ 17/24) | 24/24 | **24/24** |
| accepted with a regression (0) | 0 | 0 |
| regression set (12/12) | 12/12 | **12/12** |
| median s per item (≤ 82) | 223.8 | 204.0 (pooled 213.7) |

Per item, steps r1, r2, r3 and the median seconds, set 1 → set 2: E06 10, 9, 7; 179 → 11, 9, 9; 151 · E08 3, 3, 3; 75 → 3, 3, 3; 55 · E09 6, 6, 6; 266 → 6, 6, 9; 257 · E11 9, 13, 12; 182 → 7, 7, 9; 137 · E13 14, 12, 14; 399 → 15, 16, 13; 392 · E15 12, 10, 7; 716 → 8, 8, 8; 751 · E16 9, 12, 9; 590 → 13, 11, 12; 806 · E19 3, 6, 4; 121 → 5, 4, 3; 137. The regression set 12 of 12 at a median 108.6 s.

**The room (the owner's question, R-301, answered twice now).** Thoughts: median 598 tokens, p90 5,805, max 11,538 (the first set 608, 4,644, 12,652); first thoughts median 3,742; prompts max 13,047 (12,705); the largest step 20,293 of 32,000 (20,286). 9 steps would not fit 16k (9 in the first set). In 500 thinking steps on Q3 no thought reached the 16,384 cap and the margin to it stayed above 3,700 tokens: at 32k the cap binds before the window, and the cap was never reached.

**Read.** D-102's condition (two consecutive sets with bars 1–3 met and every probe item 3/3 in both) holds on the thinking arm for the first time on any arm; the time bar is missed 2.6-fold, which is the price the owner's leaning accepted (R-286, now with two sets behind it). The steps per item are the first set's within one or two; E15 settled at 8, 8, 8. The owner rules the measurement profile (R-286); locally the thinking profile is Q2 at 32k with the budget (R-311, R-316), not this Q3 cell, so a local adoption needs its own set or the rented card.

**What it does NOT say.** The local card's behaviour (Q8 cache, llama.cpp head, MTP off differ); the step-by-step reading of these 72 runs (the first set's was read; this one by the compact pass and the counts only); the time as a bar (shared CPU).

## D-112's offline criterion: the profiler's rule against the record's table on the 20 bench items (`bench.profile_report`) — 2026-10-11 · **16 of 20 agree; the rule marks E15 and E16 (a contract under callers) as the table does, misses E08 and E13, over-marks E06 and E20; the rule stays a hypothesis, the table decides the bench's items**

**Method.** The rule stated before computing (D-112: R1 an existing public symbol named with a contract word or a signature and called from another source module, test files excluded → think; R2 an existing symbol in the largest source module → think; else the arm), computed once by `uv run python -m bench.profile_report` on each item's start state (a throwaway copy), against the table (E08, E13, E15, E16 `think` by the record, R-256, R-257, D-109, R-316; every other item the arm). No GPU, no model; 2 s.

| item | table | rule | why |
|---|---|---|---|
| E06 | arm | think | R1: `evaluate` gains an optional `resolve`, called from `calc.py` |
| E08 | think | arm | `Sheet`, `precedents`: no contract word, `sheet.py` not the largest module at E08 |
| E13 | think | arm | `tokenize`, `Str`: additive by the shape |
| E15 | think | think | R1: `Ref` gains fields under callers |
| E16 | think | think | R1: `ErrorValue` under callers |
| E20 | arm | think | R2: `to_csv`, `from_csv` in `sheet.py`, the largest module by E20 |
| the other 14 | arm | arm | additive or local |

**Read.** The shape the rule reads (names, callers, the largest module) catches the contract class (E15, E16) and nothing else: E08's class is a whole-file rewrite of a small module and E13's a branch order inside the tokenizer, neither visible in names and callers; E06 and E20 show that "a contract word under callers" and "the largest module" also fire on items the arm wins. By D-112's criterion the rule is not adopted for the bench: the table decides there, and the rule rides along on a new project's items with its verdict recorded, to be judged on that real Rust project's record (R-317). The rule was not tuned after the result (R-012: one computation, reported as it came).

**What it does NOT say.** Anything about the rule on a Rust project (the shape reads Python only, R-212); whether a richer shape (the request's verbs, the module's size relative to the change, the item's test count) would do better: a later form, measured the same way.

**The verdicts audited (the owner's question, R-332: how many of the 16 are defaults, and which hits were right for the right reason).** The rule fired on 4 items and defaulted to the arm on 16. The 16 defaults are right 14 times by the base rate alone ("always arm" scores the same 16 of 20) and wrong on E08 and E13. Of the 4 firings: E15 right for the item's class (R1 on `Ref`, whose fields change under the parser's and the sheet's calls; the probe names the contract class); E16 right by accident (R1 fired on `ErrorValue(code)`, a signature span with callers, while E16's probe is a read loop in a long multi-file change); E06 wrong (R1 on `evaluate(node, resolve=None)`, an optional parameter the arm handles); E20 wrong (R2 on `Sheet`'s CSV methods in the largest module). So the rule's own information is one item of twenty, at two false alarms each costing a thinking run (three times the arm's time): no chooser. By R-332 the table is the only chooser on the bench, an unknown task runs on the arm, and the rule's verdict is recorded beside a run for a later judgement on a real project's record.

## R-316: E15 × 3 under LM Studio's Reasoning Budget (8,192), the arm's full step budget (`pl-q2budget-e15-r1..r3`) — 2026-10-11 · **3 of 3 accepted, hidden 10 of 10 each, 8, 11, 11 steps, 486, 694, 746 s; 0 cutoffs in 30 steps; the compatible contract chosen in the open in all three (`parse_ref` keeps its two-tuple, a full parser beside it) after a read of the E06 tests at step 1 in every run; 12 of 30 thoughts at the budget; about 110 s per edit step**

**Method.** The 32k Q2_K_XL load of R-303 (f16 cache, MTP on, parallel 1, the app's Reasoning Budget at 8,192, applied); `bench.run --items E15 --hooks prove,minimap --thinking --effort medium --context 32000 --max-output 16384` three times with the arm's other defaults (budget 20 + 2 per goal, restarts 1; `q2budget_e15.sh`, scratchpad, throwaway), 19:47–20:20, while the rented card ran the second Q3 set (the CPU shared: the seconds are not a bar). Read from the stores step by step (action, note, result, completion tokens per step) and the written `refs.py`'s `def` lines; the references: the Q2 32k cell without the budget (E15 ✓✓✓ in 11–13 steps, 12–21 min per run, 2 cutoffs in 36 steps, D-109), the rented Q3 cell (E15 8, 8, 10 steps, 9–12 min).

| run | steps | s | route | completion tokens per step |
|---|---|---|---|---|
| r1 | 8 | 486 | read E06 tests → `refs.py` (`parse_ref_full` beside `parse_ref`) → `ast.py` → `tokens.py` whole → parser import, parser case → tests green → done | 2,850 · 8,758 · 8,221 · 8,298 · 4,758 · 626 · 611 · 635 |
| r2 | 11 | 694 | read E06 tests → read `refs.py` → `ast.py` → `refs.py` (`parse_ref_abs`) → parser case → LOOP-2: 15 red (the import) → import → tests: 4 red (the tokenizer) → `tokens.py` whole → read it back → green → done | 4,868 · 8,236 · 7,139 · 8,665 · 8,365 · 213 · 60 · 8,914 · 249 · 3,870 · 337 |
| r3 | 11 | 746 | read E06 tests → `ast.py` → read E01 tests → `tokens.py` regex → read `tokens.py` → `refs.py` (`parse_ref_full`) → LOOP-2 red → read `tokens.py` → `tokens.py` whole → `parser.py` whole → green → done | 2,091 · 8,152 · 8,066 · 8,447 · 617 · 8,604 · 182 · 9,398 · 6,125 · 400 · 2,290 |

**Read.** The budget holds E15 on Q2: no thought reached the 16,384 cap (the budget stops it at about 8,200 reasoning tokens; the completion counts above include the action's JSON), where the unbudgeted 32k cell lost two steps to cutoffs and the 64k cell spent 10,000–16,600 tokens per edit step. The decision is the same as in every thinking run on record (the compatible contract), and here it is made before the first edit in 3 of 3, with a read of the E06 reference tests as the opening step in every run, as on E08 under the budget (R-313): the budget makes the model look before it writes. The cost: the edit steps use the whole budget (12 of 30 steps at or above 8,000 completion tokens, median 4,813), about 110 s each; r1's 8 minutes beat the unbudgeted cell's 12–21 and sit between the rented Q3's 9–12. Reads of a file just written (r2 step 8, r3 steps 4 and 6) remain, 1–2 per run, the known class.

**What it does NOT say.** A rate (three runs); the budget against the arm on the whole set (R-304's hours); whether 8,192 is the right number (one value); the seconds as a bar (the CPU was shared); how Q3 behaves under a budget (its thoughts fit without one).

## R-313: E08 × 3 under LM Studio's Reasoning Budget (8,192) in the loop, two steps per run (`pl-q2budget-e08-r1..r3`) — 2026-10-11 · **6 of 6 steps a valid action (the check's prose answer was one sample); every run reads the E07 tests at step 1, which no unbudgeted E08 run did, then writes `sheet.py` at step 2 (r1, r2: hidden 6 of 6 right after the write; r3 an import edit first, cut by the two-step cap at hidden 2 of 6); the thought uses the whole budget in 4 of 6 steps (8,181–8,188 tokens), ends on its own in 2 (7,356; 6,997); 89–123 s per step**

**Method.** The 32k Q2_K_XL load of R-303's check (f16 cache, MTP on, parallel 1; the app's Reasoning Budget at 8,192, applied); `bench.run --items E08 --hooks prove,minimap --budget 2 --budget-per-goal 0 --restarts 0 --thinking --effort medium --context 32000 --max-output 16384` three times (`q2budget_2step.sh`, scratchpad, throwaway), 19:30–19:42: the loop's own prompts, so step 2 is whatever the loop shows after step 1 (here a valid read, so the file's text; the invalid-step path, `invalid action: …` in the history, was never taken). Read from the stores (output, reasoning, result per step) and the server log's `reasoning_tokens`; the written files' `def` lines compared with the record.

| run | step 1 | reasoning tokens | step 2 | reasoning tokens | hidden after 2 steps |
|---|---|---|---|---|---|
| r1 | `read_file tests/test_e07_sheet.py` | 8,188 | `write_file sheet/sheet.py` (119 lines) | 8,181 | 6/6 |
| r2 | the same read | 7,356 | `write_file sheet/sheet.py` (83 lines) | 8,188 | 6/6 |
| r3 | the same read | 8,083 | `replace` the imports of `sheet.py` (5 lines) | 6,997 | 2/6 (the cap; the write was next, its JSON composed in the thought) |

**Read.** Under the limit the model outputs: the action is valid in every step, in the schema, with a note; the thought is cut mid-sentence in four steps ("Which approach better? Graph-based") and the action still lands. What it outputs: first a read of the neighbouring tests ("so I don't break prior behavior"), a step the twelve unbudgeted E08 runs on record never took (they wrote `sheet.py` at step 1 after a 2,400–28,000-token thought), then the same design family as every E08 run: r2 a `visiting` set passed down `_value`, r1 a reachability check (`_is_cyclic` over a stack of direct refs) beside the evaluation, as `pl-q2-64k-e08-r2` had. So the budget changes the shape of the run (one more step, the plan split across steps) and not the decision; 8,192 is below what Q2 would think on this item (16,000–28,000 unbudgeted) and above Q3's 2,400–4,300, and the runs land anyway. The cost: 89–123 s per step at 74 tokens per second, against 56–84 s per E08 run on the rented Q3 cell.

**What it does NOT say.** A rate (three runs, two steps each; the hidden 6/6 is the bench's score on the state, not an accepted run); what the loop does after a prose answer (the invalid-step path was not reached); E15 under the budget (its thoughts on Q2 ran 10,000–16,600 tokens at 64k, so the budget would cut every edit step there); the budget's effect on a full set (R-304).

## R-303: does LM Studio's per-model Reasoning Budget govern the server's calls? Q2_K_XL at 32k, three recorded E08 step-1 prompts (`budget_check.py`, R-303…R-311) — 2026-10-11 · **yes, as a hard stop: with the budget at 8,192 the thought ended at 8,183 reasoning tokens and the call finished by `stop` (the two calls before it, without the budget, ran to the 16,384 cap as yesterday); but the answer after the forced end was a prose sentence, not the action JSON: 0 of 3 actions; one sample under the budget**

**Method.** The owner loaded `Qwen3.8-27B-UD-Q2_K_XL.gguf` in the app (R-306…R-311): 32,768 context, f16 cache (R-311: no Q8 cache locally), flash attention, parallel 1, MTP on (against the proposal; speed only), 14.2 GB; the flags read from the server process before the first call (`--ctx-size 32756 --parallel 1 --cache-type-k f16 --spec-type draft-mtp`, no reasoning flag: the budget lives in the request layer, not on the command line). Three recorded E08 step-1 prompts (`pl-q2-64k-e08-r1..r3`, byte-identical, R-217; 5,013 tokens) sent with `enable_thinking` and `reasoning_effort: medium`, `max_tokens` 16,384, temperature 0.3, through the OpenAI-compatible endpoint; 19:15:52–19:24:45. The Reasoning Budget box was unchecked at the first call; the owner ticked it at 8,192 during the first call (19:17), and the app applied it between the second and the third request (the blue dot: a pending change). The responses are in LM Studio's server log (`Generated prediction`); the script's later form saves them (`budget_<tag>_<label>.json`). **Before this: the first attempt on a load at 55,296 with f16 and MTP on (15.7 of 16.3 GB) crashed the engine at prompt processing (`CUDA error: out of memory` in `ggml_cuda_pool_vmm::alloc`, R-308): a load that fills the card leaves no room for the prompt's compute buffers.**

| call | budget | finish | completion tokens | reasoning tokens | action | s |
|---|---|---|---|---|---|---|
| 1 (r1's prompt) | off | length | 16,384 | 16,384 | none (cut off) | 214.5 |
| 2 (r2's prompt) | ticked, not yet applied | length | 16,384 | 16,384 | none (cut off) | 210.3 |
| 3 (r3's prompt) | 8,192 applied | **stop** | 8,248 | **8,183** | **none: prose** | 108.3 |

Call 3's content, whole: "I'll implement the item in `sheet/sheet.py`: add a shared per-evaluation visiting/memo state so back-edges become `#CYCLE!`, and add `precedents` by collecting direct `Ref` nodes from a cell's stored formula AST." Its reasoning tail is mid-deliberation ("Hidden tests won't do that. Public API only get"): the budget cut the plan, and the answer that followed summarised the plan in a sentence instead of giving the one action the prompt asks for (the loop would count it an invalid step and show the notice; a run was not made).

**Read.** The setting governs the OpenAI-compatible server's calls (one sample, a hard stop at the budget, 74 tokens per second with MTP on). What it does not do by itself is land the action: the model answers a cut thought with prose. The same design was reached (the visiting set and `precedents` from the AST, the design of every E08 run on record), so the budget cost the format of the answer, not the decision, in this one call. The harness's existing answer to a step without an action is STEP-1's notice ("keep the next answer short") on the next step; whether the model then acts under the budget is the run's question, not this check's.

**What it does NOT say.** A rate (one call under the budget); whether a second step after the prose lands the action; what the loop does over a run with the budget (R-304's set would); whether `low` effort does the same; the call-2 result is not a budget result (the setting was pending).

## The probe set with Q3_K_XL and thinking at medium on the rented RTX 5080 (`pl-q3think-r1..r3`, `pl-q3think-reg-r1`, R-293) — 2026-10-11 · **24 of 24 fully right, 0 accepted with a regression, regression set 12 of 12, 0 cutoffs in 199 probe steps: the first set on record without a miss (the arm's best: 22 of 24); median 223.8 s per item against the arm's 69.8, three times the time; every item ✓✓✓ including E15 (12, 10, 7 steps). Read from the summaries and the bars report; the per-run reading with the reasoning is the next session's first task (R-295)**

**Method.** The rented card (R-290; `runs/remote/vast.env`): llama.cpp's server with the official Q3_K_XL at 32,768 context, one slot, flash attention, K and V cache `q8_0`, no speculative decoding (13,522 MiB); the harness, sandbox and store local, the model calls through an SSH tunnel; `bench.run --set probe` × 3 and `--set regression`, `--hooks prove,minimap --thinking --effort medium --context 32000 --max-output 16384`, the arm's other defaults (restarts 1, files first, D-101), 15:03–17:46, while the local card ran the 9B set and then the Q2 64k set (the sandbox containers are named by a random id; the CPU was shared, so the seconds carry that). Bars with `spikes/bars_report.py pl-restart2 pl-q3think` (two arms: the pooled time is not a D-102 number here).

| bar | `pl-restart2` (the arm: Q3, 16k, no thinking) | `pl-q3think` (Q3, 32k Q8, thinking medium) |
|---|---|---|
| fully right (≥ 17/24) | 22/24 | **24/24** |
| accepted with a regression (0) | 0 | 0 |
| regression set (12/12) | 12/12 | **12/12** |
| median s per item (≤ 82) | 69.8 | 223.8 |

Per item (steps r1, r2, r3; median s; the arm's median s): E06 10, 9, 7; 179 (64) · E08 3, 3, 3; 75 (24) · E09 6, 6, 6; 266 (74) · E11 9, 13, 12; 182 (53) · E13 14, 12, 14; 399 (128) · **E15 12, 10, 7; 716 (108)** · E16 9, 12, 9; 590 (110) · E19 3, 6, 4; 121 (66). Cutoffs: 0 of 199 steps. The regression set: 36–260 s per item, all right.

**Read.** D-080's bars 1–3 met with nothing to spare on bar 1 for the first time; bar 4 (time) missed by a factor of three, which is thinking's price at this quant (the 32k Q2 cell paid six to thirty times). The owner's leaning (R-286: a thinking profile if its quality is on par, the time accepted) now has one set behind it: better than on par on every item, three times the time. What it is not yet: a second set in a row on the same arm (D-102's shape), the arm's own bars with the time pooled, or a reading of the 72 runs step by step with their reasoning (the next session's, R-295). The rented card differs from the local one in the server (llama.cpp head against LM Studio's build), the cache (Q8 against f16) and MTP (off against on), each a known difference, none measured alone.

**What it does NOT say.** A rate from one set; that the local card would give the same (its Q3 at 32k needs the Q8 cache loaded in the app, R-282); the step-by-step shape of the 72 runs.

**The 72 runs read step by step (R-295, R-302; read 2026-10-11 by the next session).** Method: per step the action and its arguments, `prompt_tokens`, `completion_tokens`, the `reasoning` column's length, the result clip (`read_set.py`, scratchpad, throwaway, over the 36 stores); the decisive E15 thoughts read in full; the counts below by the same script; the designs compared against the Q2 runs in the square's entry (the same cycle mechanism on E08, the same compatible `parse_ref` on E15).

*Shape.* 36 item runs, 251 steps, one attempt each (no restart), 0 cutoffs, 0 invalid steps, 2 failed actions (a `replace` whose `old` was already gone: E13 r1 step 9 repeated step 8's import edit, E11 r2 step 7; each recovered with one read), 0 reads of a missing file. Every probe run ends `done` after a green `run_tests`; the regression set's 12 runs take 3–6 steps each.

*The room (the owner's question, R-301: does Q3 at 32k run out of context?).* Prompts: median 7,560 tokens, max 12,705 (E20 of the regression set). Thoughts: median 608, p90 4,644, max 12,652 (E15 r3's tokenizer write, 36,500 characters, 46 re-deliberation markers); first thoughts median 3,601, max 8,972 (E16 r3). The largest step, prompt plus thought, 20,286 of 32,000. **At 32k the window cannot run out on this bench: the per-step cap (16,384) ends a thought before the window fills as long as the prompt stays under 15,616 tokens, and the largest prompt was 12,705; no thought reached the cap (the longest 77 % of it).** At 16k the same runs would not fit: 9 steps in 5 runs (E15 r1 and r3, E16 r1, r2 and r3) exceed 16,384 with prompt and thought together, so a thinking profile needs 32k, and locally the Q8 cache (R-282). Whether a thought can exceed the cap is the second set's question (`pl-q3think2-*`); in this set the margin was 3,700 tokens.

*The route per item.* E08: one `write_file` of `sheet.py`, tests, `done`, 3 steps in all three runs. E09: four whole-file writes (tokens, ast, parser, evaluate) in the same order in all three, the LOOP-2 digest after the third, the evaluator's write fixes it, 6 steps each. E16: the same seven-edit sequence in all three (ErrorLit, the tokenizer, the parser's import then its case, the evaluator's import then its case, `sheet.py` whole for `copy`), 9–12 steps. E19: two edits, tests, done. E13 and E11: the long ones (12–14 and 9–13 steps), paid in reads and two-step edits (below). **E15:** 1 of 3 chose the compatible contract in the open (r2: `parse_ref_full` beside `parse_ref` at step 1, its 25,600-character thought weighing `sheet.py`'s callers before writing); 2 of 3 (r1, r3) first rewrote `parse_ref` as a four-tuple, met the digest's 10 failures at the LOOP-2 run, and restored the two-tuple beside a full parser at step 7 (r1, after reading the E06 test) and step 3 (r3). The cell's reading ("chosen in the open every time") holds for the cell's three runs, not for the set: here it was once in the open, twice after the digest, and the digest was enough both times.

*The harness in these runs.* LOOP-2 fired 35 times in 36 runs and was the model's first test signal in every probe run (the model called `run_tests` 35 times, nearly always once, right before `done`). 26 reads, 20 of them of the file the model had itself just edited ("let me check the state after step N"; E11 r1 and r3, E13 r1 and r3 twice each): with D-106 that file is already whole in the prompt, so these 20 steps re-read what was shown, the known class of the arm, one or two steps per run, never a loop. 19 times the model split an import line and the code using it into two consecutive `replace` steps of one file (E13, E16 four pairs per run): a step cost of the one-action step, not a loss. Proof failures on green visible tests: 2 (E19 r2's self-reference excluded from the dependency set, E14's `ROUND(1234, -2)`), each fixed in one or two steps after the digest named the test line (D-094).

*Time.* Step seconds are model time (the call). E15 r2's 1,588 s hold a 973 s gap before its first call, inside `run_item` (the sandbox start and ACCEPT-0's acceptance run), beginning 15:59:01 local, the second the local card began loading Q2 at 64k (the load with MTP failed at 15:59:16, the reload at 15:59:23, 15,244 MiB): cause probable, not measured; every other item's gap is 1–4 s. The set's 223.8 s median carries it (the entry above says the CPU was shared).

**What it does NOT say.** That a Q3 thought cannot exceed 16,384 tokens (one set, margin 3,700); why E15 r2 chose the contract in the open and r1, r3 did not (byte-identical step-1 prompts, R-217: the sampled thought); anything about the own-file re-reads beyond their count (no mechanism follows from a reading, R-240, D-087).

## The 9B probe: the official `qwen3.5-9b` (Q8_0) on the measurement arm, the probe set × 3 and the regression set (`pl-9b-*`, R-275, R-280, R-291, R-292) — 2026-10-11 · **3 of 24 fully right (E08 ✓✗✓, E19 ✗✗✓; the arm's 27B: 20 and 22 of 24), regression set 7 of 12 (the 27B: 12 of 12), 92.2 s per item; 17 of the 21 misses the budget with the visible tests still red, 4 blocked; regressions of 17–42 tests on E09, E11, E13, E15: the 9B breaks what exists while adding; the restart changed no ending (both attempts the same class); D-030's closed track stays closed**

**Method.** The local card: `p9` loaded from the CLI at the R-052 profile (16k, f16 cache, flash attention, parallel 1; verified on the server process), the 9B's own cache small (32 layers, 4 KV heads). Feasibility (R-236): E08 × 3 (`pl-9b-feas-e08-r1..3`: actions every step at 1–18 s; ✓ after a restart, blocked, blocked with 2 regressions). Then `bench.run --set probe` × 3 and `--set regression`, `--hooks prove,minimap`, the arm's defaults (restarts 1, files first, D-101), 14:07–15:58, while the rented card ran D-109's cell (the sandbox containers are named by a random id; the two sets shared the CPU, so the 9B's seconds are not a bar). Every run read: its end, its notes, its last digest, hidden and regression counts (`bars_report.py pl-9b`; an inline reader).

| | 9B | the arm's 27B (`pl-restart2`) |
|---|---|---|
| fully right of 24 | **3** | 22 |
| regression set | 7 of 12 | 12 of 12 |
| ends: accepted / budget / blocked | 4 / 17 / 15 (36 runs) | 24 / 0 / 2 |
| median s per item | 92.2 | 69.8 |

**Every run, read.** **Right (3):** E08 r1 in 24 steps (a missing import found by the digest at the end), E08 r3 in 17, E19 r3 in 11; E19 r2 accepted with hidden 9/10. **The budget (17):** the 9B edits on with the visible tests red: E06 loops on its own tokenizer logic (r1: "it raises an error when letters are followed by nothing", four no-op re-sends; r3 blocked on the same), E09 rewrites the parser and breaks it (10–11 failed at the end, 17–21 regressions), E11 breaks precedence then the parser itself (r3: 25 failed, 42 regressions), E13 passes all 10 hidden tests twice and never the visible ones (5 and 10 regressions: unary minus on text, COUNT over ranges), E15 meets the 27B's classes and solves neither (the `$` tokenizer, `parse_ref`'s callers: 34 regressions twice), E19 r1 loses `refs_in` from its own file. **Blocked (4 + the regression set's 5):** E16 three times early (a read loop on the parser's ERROR handling, LOOP-5; "let me first check" three times running), E09 r1 LOOP-5; in the regression set E07 (a method it had removed, then syntax errors), E14 (ROUND with a negative n), E17 (CONCAT's text arguments), E18 (LOOP-1's revert), E20 (a `replace` that wrote JSON-like text into `sheet.py`). **The restart (D-105)** fired on 15 runs and changed no ending: the second attempt lost to the first attempt's class each time.

**Read.** Not near the arm on any bar (D-062's addendum on 2026-10-06 said the same of E01 and E06). The 9B's own classes are below the 27B's: it breaks existing behaviour while adding (regressions in 11 of 36 runs; the 27B: 0 of 36 in `pl-restart2`), corrupts a file with a malformed edit (E20), and re-sends no-ops against red tests; the harness's guards end 15 runs, the budget 17. R-291's condition (budget trouble) is met: a second 9B probe with a wide window and thinking at xhigh is ruled; the prior (D-062: thinking on the 9B was cheap and checked nothing) says what to expect. D-030's "no small models" stands on this.

**What it does NOT say.** The 9B's seconds (the CPU was shared); anything about a 9B with thinking (not run yet); anything about a distilled 9B (none official).

## D-109's smoke and second stage: Qwen3.8-27B Q2_K_XL at 32k with thinking at medium, E06, E08 × 3, E15 × 3 (`pl-q2-smoke-*`, `pl-q2-*`, R-279, R-283, R-285) — 2026-10-11 · **E06 right (9 steps, 272 s); E08 ✓✗✓, the loss two cutoffs in a row; E15 ✓✓✓ after the smoke's loss (three cutoffs); per step 68–208 s against the arm's 6.7; the per-step output cap of 16,384 is the constraint, not the 32k window (prompts ≤ 10,249 tokens); 9 cutoffs in 63 steps, 6 of them on E08's 11; a smoke, not a rate**

**Method.** The owner loaded `Qwen3.8-27B-UD-Q2_K_XL.gguf` in LM Studio (R-282, R-283: a CLI load cannot set the cache type, D-078, R-052): context 32,000, f16 cache, flash attention on, parallel 1, MTP on, identifier `qwen3.8-27b@q2_k_xl`, 13.6 of 16.3 GB. Step 1 (R-236): four recorded prompts (`pl-restart2-r1` E06 steps 1, 5; E15 steps 1, 9) with `enable_thinking` and `reasoning_effort: medium`, `max_tokens` 16,384: 4 of 4 actions, 13–53 s per call, 2,600–14,200 reasoning characters (`effort_feasibility.py`, scratchpad, throwaway). Step 2: `bench.run --items E06` and `E15` once, then `--items E08` × 3 and `E15` × 3 (R-285, the owner's two hours), all `--hooks prove,minimap --thinking --effort medium --context 32000 --max-output 16384`, the arm's other defaults (restarts 1, files first, D-101), 11:52–13:24. Every run read step by step with the reasoning the step record keeps (`read_reasoning.py`, scratchpad, throwaway). The arm's reference: `pl-restart2` (Q3_K_XL, 16k, no thinking): E08 ✓✓✓, E15 ✓✗✗, 6.7 s per step; on record E08 9 of 15, E15 11 of 15.

| run | end | steps | cutoffs | s per step | reasoning chars | right |
|---|---|---|---|---|---|---|
| smoke E06 | accepted | 9 | 0 | 30 | 65,691 | ✓ |
| smoke E15 | error (two cutoffs in a row, STEP-1) | 7 | 3 | 153 | 311,410 | ✗ |
| E08 r1 | accepted | 4 | 1 | 89 | 120,016 | ✓ |
| E15 r1 | accepted | 13 | 1 | 97 | 350,228 | ✓ |
| E08 r2 | error (two cutoffs in a row) | 2 | 2 | 208 | 131,566 | ✗ |
| E15 r2 | accepted | 12 | 0 | 79 | 273,818 | ✓ |
| E08 r3 | accepted | 5 | 1 | 93 | 149,533 | ✓ |
| E15 r3 | accepted | 11 | 1 | 68 | 217,226 | ✓ |

**Every run, read.** **E06:** planned the whole item in a 24,000-character first thought, one `write_file`, then edits and tests; no read loop. **E15 smoke:** three test reads, one edit, three cutoffs; the reasoning restates the same plan each step (the compatible `parse_ref`, the E06 test's two-tuple), weighs `1A`, `A0`, `AAAA1` again, and three times never reaches the action in 16,384 tokens. **E15 r1–r3, all right:** the same opening (test reads, one cutoff in r1 and r3), then one action at a time: the `Ref` fields, `parse_ref_full` **beside** the old `parse_ref` (r1, r2) or a widened `parse_ref` that keeps its two-tuple (r3), the tokenizer, the parser's switch to the full parser, green, done; r1's `write_file` of `refs.py` once wrote zero lines, accepted silently, noticed and rewritten the next step. **E08 r1 and r3, right:** a cutoff on the first step (the whole design in 66,000 characters: a depth-first evaluation with an active set, the diamond case, `None` for empty), then the one `write_file` of `sheet.py` or an import edit plus the write, tests green, done; never a read. **E08 r2, lost:** two first-step cutoffs in a row, the second still composing the file's text inside the thinking when the cap cut it; STEP-1 ends the run. The restart (D-105) never applied: it follows `blocked`, these ended `error`.

**Read.** The window is not the limit (prompts 5,013–10,249 of 32,000; 22,000 free); the per-step cap is: 9 cutoffs in 63 steps, every one a thought that planned or drafted the whole change before acting. E15 under thinking loses its arm classes (the `parse_ref` shape is chosen compatible in the open, `A$1` is reasoned through) and gains cutoffs instead; E08 loses only to cutoffs. The cost: 68–208 s per step, 6–11 minutes per E08 run and 12–21 per E15 run against 25–60 s and 60–145 s on the arm. The owner's leaning (R-286) rests on these eight runs and nothing more; a rate needs the probe set (R-285: four to six hours, declined today). On the quant: P0 measured Q3_K_XL 63 of 70 and a Q2 build 67 of 70 hidden tests, within noise (D-021); the missing bits bought speed, not measured quality, on this bench.

**Found, not fixed.** A `write_file` with empty content over a module still imported passes D-098's checks (an empty file parses); E15 r1 wrote `refs.py` with zero lines and recovered a step later.

**The E08 follow-up at a 23,000 cap (`pl-q2cap-e08-r1..3`, R-287, 13:26–13:44).** E08 × 3, the same load and effort, `--max-output 23000`: ✗✓✓. r1 lost to two first-step cutoffs again, each thought running 300 s to the new cap (23,000 tokens, 94,000 characters: the whole design, then the memory cost of a reach-set per cell); r2 one cutoff, then the `write_file` in 94 s, green, done; r3 no cutoff at all: a 9,977-token thought, the write, tests, done in 129 s, the fastest right run of the day. Cutoffs: 3 in 9 steps against 3 in 11 at 16,384. **Read:** the cap is not the lever; the thinking grows to whatever cap it gets and lands or not by the sampled length of the first thought (the three first thoughts: 23,000, 23,000, 9,977 tokens on byte-identical prompts). STEP-1's notice after a cutoff changed nothing in the next thought's length (r1 both times). What would act: the effort level (`low`), a hard reasoning budget (LM Studio's budget message, llama.cpp's `--reasoning-budget`; a profile change, unmeasured), or a harness rule that lowers the effort after a cutoff (a mechanism to design and rule, D-087, not patched).

**The square's cell "Q2 without thinking" (`pl-q2nt-e08/e15-r1..3`, R-288, R-289; 13:46–13:55).** The same load, thinking off (the arm's call), E08 × 3 and E15 × 3: **E08 ✓✓✓** (6, 7, 4 steps; 38, 28, 21 s), **E15 ✓✓✗** (27 and 26 steps right at 147 and 163 s; r3 the budget at 28 steps with hidden 10/10 and the acceptance not reached), 4.1–6.3 s per step, the arm's speed. Read step by step (no reasoning is stored with thinking off): every E15 run took the arm's route and met the arm's classes: `parse_ref` widened to a four-tuple, the 13 or 10 failures of the callers, the `[:2]` slices in `sheet.py`, then E06's two-tuple test; r1 recovered by `parse_ref_full` beside the old function (step 22 of 27), r2 by moving the flags into the parser (step 12 of 26), r3 chose the conditional two-or-four return at step 26 and ran out of budget reading its own file back. The Q3-with-thinking cell was dropped by the owner on speed (R-289: Q3 at 32k needs the Q8 cache; 64k does not fit), the vast.ai 5080 offered for it is open (R-290 when ruled).

| cell (E08 × 3, E15 × 3 unless noted) | E08 | E15 | s per step |
|---|---|---|---|
| Q3_K_XL, 16k, no thinking (the arm; `pl-restart2`, and 15 runs on record) | ✓✓✓ (9 of 15) | ✓✗✗ (11 of 15) | 6.7 |
| Q2_K_XL, 32k, no thinking | ✓✓✓ | ✓✓✗ | 4.1–6.3 |
| Q2_K_XL, 32k, thinking medium, cap 16,384 | ✓✗✓ | ✓✓✓ | 68–208 |
| Q2_K_XL, 32k, thinking medium, cap 23,000 (E08 only) | ✗✓✓ | – | 43–298 |

**The square's missing cell on a rented RTX 5080 (`pl-q3think-e08/e15-r1..3`, R-290, R-292; vast.ai, 14:22–14:57).** llama.cpp (CUDA build, 2026-10-11 head) serving the official Q3_K_XL at 32,768 context, one slot, flash attention, K and V cache `q8_0`, no speculative decoding, 13,486 MiB in use; the harness, sandbox and store local, the model calls through an SSH tunnel; feasibility 3 of 4 (E15's step-1 prompt stopped after 10,509 tokens without a valid action); then E08 × 3 and E15 × 3 with thinking at medium and the 16,384 cap. **All six right, no cutoff:** E08 in 3 steps each (one `write_file`, tests, done; 56, 70, 84 s; first thoughts 2,377–3,859 tokens), E15 in 8, 8, 10 steps (543–697 s; thoughts per step up to 13,063 tokens, 77,000–99,000 characters per run). Read: E15's runs edit at step 0 (the `Ref` fields), read one test file at most, write the tokenizer whole, add `parse_ref_full` beside `parse_ref` (r3 widened `parse_ref` first, met the E06 test, reverted to the two-tuple and added the full parser), switch the parser, green, done: the compatible contract chosen in the open every time, as on Q2; E08's first thought is a fifth of Q2's and lands the whole file.

| cell (E08 × 3, E15 × 3) | E08 | E15 | cutoffs | s per step |
|---|---|---|---|---|
| Q3_K_XL, 16k, no thinking (the arm's record) | ✓✓✓ (9 of 15) | ✓✗✗ (11 of 15) | – | 6.7 |
| Q2_K_XL, 32k, no thinking | ✓✓✓ | ✓✓✗ | 0 | 4.1–6.3 |
| Q2_K_XL, 32k, thinking medium | ✓✗✓ | ✓✓✓ | 6 of 11 (E08), 2 of 36 (E15) | 68–208 |
| **Q3_K_XL, 32k Q8 cache, thinking medium (rented card)** | **✓✓✓** | **✓✓✓** | **0 of 35** | 18–81 |

**Found on the way.** The Q8 cache at 32k plus buffers took under a gigabyte above the 12.5 GiB model on the rented card, far less than the 2.5 GiB estimated from the local 16k footprint, which carries the MTP draft model: 64k with a Q8 cache fits a 16 GB card for the Q3 as for the Q2. Port 8080 on the instance is Jupyter's; a `pkill -f` whose pattern matched the issuing shell killed it twice (the checks go by the listening port now).

**Q2_K_XL at 64k with thinking at medium on the local card (`pl-q2-64k-e08/e15-r1..3`, R-294, R-287; 15:59–17:47).** Loaded from the CLI at 65,536 with the f16 cache; the load with MTP failed to allocate its compute buffers, the load with MTP off took 15,244 MiB; the cap 48,000 (the prompt's room measured at ≤ 10,249). Feasibility 3 of 4 (E15's step-9 prompt stopped without an action at 6,648 tokens). **All six right, no cutoff:** E08 in 3, 3, 4 steps (459, 573, 914 s), E15 in 12, 15, 12 steps (1,329, 1,614, 1,385 s). Read with the reasoning: E08's first thoughts ran 24,451 and 28,132 tokens in r1 and r2 (the whole design and the file's text inside the thinking, then the write), 1,237 in r3 followed by a 45,110-token thought on the second step; E15's thoughts ran 10,000–16,600 tokens on its edit steps and the runs took the route of the 32k cell (the compatible contract, `parse_ref_full` or a widened `parse_ref` that keeps its two-tuple). The set's generation rate with MTP off: 57 tokens per second over 357,740 completion tokens, against about 100 with MTP on at 16k (D-034).

| cell (E08 × 3, E15 × 3) | E08 | E15 | cutoffs | s per step | first thoughts on E08 |
|---|---|---|---|---|---|
| Q2, 32k, thinking medium, cap 16,384, MTP on | ✓✗✓ | ✓✓✓ | 8 of 47 | 68–208 | 16,384 (cap) twice, 16,384, 9,977 |
| Q2, 32k, cap 23,000 (E08 only) | ✗✓✓ | – | 3 of 9 | 43–298 | 23,000, 23,000, 9,977 |
| Q2, 64k, thinking medium, cap 48,000, MTP off | ✓✓✓ | ✓✓✓ | 0 of 52 | 107–228 | 24,451, 28,132, 1,237 |
| Q3, 32k Q8, thinking medium, cap 16,384 (rented) | ✓✓✓ | ✓✓✓ | 0 of 35 | 18–81 | 2,377–3,859 |

**Read.** The 48,000 cap holds every thought the 32k runs lost (24,000–28,000 tokens on E08, 10,000–16,600 on E15), so the window and the cap bought the two E08 runs the 32k cell lost; the cost is 2–3 times the 32k cell's seconds per run (E08 7–15 min, E15 22–27 min) with MTP off and thoughts that grow into the room they get. The Q3 cell on the rented card reaches the same 6 of 6 with thoughts a tenth as long at 18–81 s per step. On this bench the quant decides the thought length, the cap decides whether a long thought survives, and the two quants with thinking are both 6 of 6 on the two items the arm loses.

**Read, the square, complete.** Without thinking, Q2 behaves like Q3 on these two items (P0's finding again, D-021: within noise) and at the same speed. With thinking, both quants take E15 3 of 3 by choosing the compatible contract in the open. The quant's part shows only under thinking, and it is the cutoffs: Q2's first thoughts on E08 ran to the cap in 6 of 11 steps and cost a run twice; Q3's never did, in 35 steps, and E08 took 3 steps each. So the missing bits do not change what the model decides; they make it think longer to decide it, which is what the video's "lower quants need more tokens and turns" says. On two items × 3 runs; a rate needs the probe set (`pl-q3think-*` on the rented card, R-293, read by the next session).

**What it does NOT say.** A rate for either item under thinking (three runs); parity with the arm across the set; whether Q3 with thinking would do what Q2 with thinking did (that cell is not run); what `low` effort or a hard reasoning budget does (not run).

**The designs compared (read 2026-10-11 by the next session, R-301; the workspaces `runs/p0/<label>/E08-work/ws/sheet/sheet.py` and `E15-work/ws/sheet/refs.py`, their `def` lines and cycle words, against each other).** **E08:** every run on record for the square, Q3 with thinking (3), Q2 with thinking at 32k (2 accepted) and 64k (3), Q2 without thinking (3) and the arm (`pl-restart2-r1`), builds the same mechanism: a recursive evaluation that keeps the cells under evaluation in a set or stack and returns `CYCLE` when one is met again; the variants are where the set lives (an instance field `_visiting`, a local `active`/`computing` set with a nested `dfs`/`visit`, a `stack` list passed down) and its name. No run built a graph first or a topological order. **E15:** all nine thinking runs (Q3 ×3, Q2 32k ×3, Q2 64k ×3) keep `parse_ref -> tuple[int, int]` and add a four-tuple parser beside it (`parse_ref_full` in eight, `_parse_full`/`parse_ref_token` in one); the no-thinking runs widened `parse_ref` itself and met the callers (the arm's class). So the quant does not change the design on either item; thinking changes it on E15 only. **The miss `pl-q2-e08-r2`, from its store:** two steps, `prompt_tokens` 5,013 and 4,746 of the 32,000 window, `completion_tokens` 16,384 each (the per-step cap), no action: the output cap, not the context window.

## ONBOARD-1 built and run on three projects (D-107, R-264…R-268) — 2026-10-11 · **a clone of this repository: 107 decisions, 821 candidates, nothing outside its own folders changed, 3.1 s; a real Rust project (Rust): 14 domains over 87 files, 110 test candidates = 110 `#[test]`, the four limits, 0.9 s; the a large game codebase clone: 867 decisions parsed with its head pattern in config (4 unread; its header claims 774 live), a 40,385-node graph built in the run, 9,912 candidates, 76 s; three findings for the owner: generated code in the domain scope, the candidate volume at scale, the proposal's count at scale**

**Method.** No GPU, no model call. `lc start --initial` from this checkout at `317bfb9` (`LOCARNESS_WORKSPACE=<copy>`) on (1) a fresh
`git clone` of this repository, (2) an `rsync` copy of `~/AI/RustProject` without `target/` and `dist/`, (3) a fresh `git clone` of
`~/AI/GameCodebase` (tracked files only, R-088) with `[decisions] file = "docs/DECISION_LOG.md"` and its head pattern in
`.locarness/config.toml`; the originals never written. Read: the printed report, `.locarness/onboard.json`, the store's records
and links by SQL, `git status` in the copy (that real Rust project's original carries 140 CRLF-modified files, so the run's own guard is the
read-only check there), wall time by `date`. Criteria as fixed in D-107. The copies were deleted after reading (10 GB).

| | this repository (clone) | a real Rust project | a large game codebase (clone) |
|---|---|---|---|
| files tracked; main language | 406; python 364 | 148; rust 87 | 3,550; python 2,093 |
| decisions from the user's file (unread lines) | **107** (0) | 0, no file | **867** (4; header: 774 live) |
| candidates: tests / git / comments | 552 / 9 of 9 / 260 of 260 | **110** / 1 of 1 / 45 of 45 | 7,412 / 500 of 1,260 / 2,000 of 4,917 |
| proposed domains (uncovered files) | 11 (0) | **14** (0) | 112 (1) |
| public symbols | 3,226 | 1,144 | 34,283 |
| limits recorded | pytest digest | Python-only, `cargo test` digest, no cargo in the sandbox | none beyond MAP-9's |
| changed outside `.locarness/`, `graphify-out/` | **0** | **0** | **0** |
| wall | 3.1 s | **0.9 s** | 76 s (graph 26 s) |

**What was fixed on the way (each with a test).** Rust keeps unit tests inside the source files: the first a real Rust project run found 40 of
110, so the test source now reads every `.rs` file carrying `#[test]`. The domain scope used its own idea of a test file while
the test source had another; one rule now (`src_tests.test_files`). A first graph build on a large game codebase takes 26 s and the hook's
timeout is 25: the initial run passes its own (600 s). Foreign files' bad escapes raised SyntaxWarnings through `ast.parse`;
silenced in the two parsers. My own slip: the head pattern I first wrote into the clone's config was double-escaped (0 parsed,
871 unread); the pattern as the walkthrough shows it parses 867.

**Read.** Criterion (1) holds except its domain clause: the proposal cannot equal this repository's hand-made one while the
generic scope includes the 108 generated shims under `_decision_graph/` (five of eleven groups) and the bench's reference
material; this repository's `domainmap.SCOPE` excludes them by hand. Criterion (2) holds in full. Criterion (3) holds on the
decision count, the time and the guard; the proposal has 112 groups because merging stops where nothing connects, and the
candidate list (9,912) is not a list anyone reviews: one `D` record per test function is the right unit for a small project
and the wrong presentation at that large game codebase's size. These are the owner's calls (D-107 "Open for the owner").

**What it does NOT say.** Whether the model works better with the findings (no run used them); how many candidates are real
decisions (none confirmed yet); anything about a second initial run on a project with a store.

## D-106 re-screened: E15 × 10 with files before history (`pl-files2-e15-*`, R-252) — 2026-10-11 · **6/10 fully right (with the first screening 7/15, 47 %, at E15's 58 % base: P(≤ 7 of 15) ≈ 0.29, no harm shown and no gain); median 127.9 s over the 6 accepted runs against the ≤ 115.4 bar: missed, by step count (median 20.5 steps in the accepted runs), while the step itself is faster (5.44 s per step, 5.04 yesterday, 6.74 on the plain order in `pl-restart2`); the four losses the known E15 classes; stays dark until ruled**

**Method.** `bench.run --items E15 --hooks prove,minimap --cfg files_first=true` × 10 (`pl-files2-e15-r1..r10`), no restarts (the first
screening's arm, `pl-files-e15-r1..r5`), detached one after another, 09:44–10:04, from the main checkout with the code at `be10f76`
(unchanged since the first screening). Bars: D-106's as fixed for × 5 (fully right ≥ 3 of 5, median s per accepted run ≤ 115.4); for
× 10 the same ratio, ≥ 6 of 10, applied here and not fixed before the run (R-252 asked for the run to tell the order's part from
chance; the rate bar is the ratio of the ruled one). Every loss read in the store. **One contamination:** the full test suite (38 s,
Docker) ran during r1's last 38 s (09:46:10–09:46:48; r1 ended 09:46:49): r1 lost on the budget, so its seconds are in no bar.

| run | end | steps | s | hidden |
|---|---|---|---|---|
| r1 | budget | 28 | 152.1 | 5/10, 29 regressions |
| r2 | budget | 28 | 151.3 | 10/10 (acceptance red: E06's `parse_ref` test) |
| r3 | **accepted** | 11 | 67.9 | 10/10 |
| r4 | **accepted** | 22 | 137.6 | 10/10 |
| r5 | **accepted** | 25 | 155.9 | 10/10 |
| r6 | **accepted** | 18 | 106.0 | 10/10 |
| r7 | blocked | 25 | 124.2 | 10/10, 1 regression |
| r8 | **accepted** | 19 | 118.2 | 10/10 |
| r9 | blocked | 14 | 61.4 | 3/10, 33 regressions |
| r10 | **accepted** | 28 | 154.5 | 10/10 |

**Every loss, read.** All four made `parse_ref` return a four-tuple always at their first `refs.py` edit. **r1:** the `A$1` shape
(3 failed at step 15, `unknown name 'A'`), then E06's two-tuple test at step 18, a revert to two values plus `parse_ref_full` (steps
20–21: 16 failed, 14 newly red, the word branch now `fullmatch` on the rest of the source), then four `replace` calls whose `old` was
gone (`occurs 0 times`) with reads between; the budget. **r2:** a tokenizer `$` loop (steps 6–12: a no-op, a LOOP-1 revert notice, the
same edit again), a whole-file rewrite at 19, then E06's test at 20; reads of `refs.py` (twice identical) and `parser.py`; step 25
chose the wrong way ("make parse_ref always return a 4-tuple, fix the callers"); the budget with hidden 10/10 and the acceptance red.
**r7:** the `A$1` shape fixed by step 9; at the one-failed digest (E06's test) three edits to `sheet.py` (the wrong file; one a no-op),
then reads: the E06 test twice, `refs.py`, `sheet.py` four times, LOOP-5 (kind E, R-191: the same loop as `pl-restart2-r3`'s second
attempt). **r9:** the tokenizer `$` and `A$1` shapes, a stale `old` re-sent four times (`occurs 0 times`) around a LOOP-1 revert notice,
LOOP-5 at step 14.

**The passing runs' shape.** r3 (11 steps) wrote `parse_ref` as a two-tuple for plain references and a four-tuple with `$` at step 1,
so no caller broke and the first digest was E15's own 4 tests; r4 took the four-tuple and spent steps 10–19 repairing it (R-262's
question came from this pair). Over every E15 final attempt on record (152), the first `parse_ref` shape does not decide the run:
two-or-four 57 of 110 (52 %), always-four 17 of 33 (52 %); it saves about three steps (median 17 against 20).

**Read.** The rate holds (7 of 15 is within chance of the 58 % base, P ≈ 0.29); the order neither harms nor helps E15 on 15 runs. The
time bar as fixed is missed, but the gain the order was built for is there: 5.44 s per step against 6.74 on the plain order in the
same hours (19 % less); the run's seconds are step count times that, and the step count is E15's classes, not the order. The arm has
not had `files_first` on a probe set; adding it restarts no count now (D-102 passed by ruling, R-259), so the question is what the
measurement arm carries into ONBOARD-1.

**What it does NOT say.** That the order changes E15's rate in either direction (15 runs); the whole-set time gain (not run on a probe
set); anything about E13 beyond the first screening's 5/5.

## The second probe set on the restart arm, D-102's second count (`pl-restart2`, R-251, R-257) — 2026-10-11 · **22/24, 0 accepted with a regression, regression set 12/12, 69.8 s alone, 79.1 s pooled with `pl-restart` (R-227): bars 1–3 met in both sets and the pooled time ≤ 82, but E15 ✓✗✗ here after ✗✓✓ before, so D-102's ✓✓✓ condition fails on E15 alone (E08, E13, E16 cleared it here); 4 restarts in 36 item runs, 2 won; R-240 (a) is the ruled path**

**Method.** `bench.run --set probe` × 3 and `--set regression` × 1, `--hooks prove,minimap --restarts 1` (D-105), `files_first` off: the
arm of `pl-restart`, unchanged (`locarness/` and `bench/` untouched between the sets; the commits in between were docs). In three parts
(R-257, R-258): r1 2026-10-10 22:57–23:08; after a PC restart r2, r3 and reg-r1 2026-10-11 09:09–09:40, the server and `p0` reloaded
with the R-052 profile (checked on the process: 16384, parallel 1, f16 K/V, flash attention on; the server's MTP speculative decoding
shows in both days' server logs). Detached, a log each, from the main checkout. Bars and the pooled time with `spikes/bars_report.py
pl-restart pl-restart2`; every miss and every restart read in the store (both attempts).

| bar | `pl-restart` | `pl-restart2` |
|---|---|---|
| fully right (≥ 17/24) | 20/24 | **22/24** |
| accepted with a regression (0) | 0 | 0 |
| regression set (12/12) | 12/12 | **12/12** |
| median s per item alone | 83.0 | 69.8 |
| pooled (R-227, ≤ 82) | | **79.1** |

Per item: E06 ✓✓✓ → ✓✓✓, E08 ✗✓✓ → ✓✓✓, E09 ✓✓✓ → ✓✓✓, E11 ✓✓✓ → ✓✓✓, E13 ✗✓✓ → ✓✓✓, **E15 ✗✓✓ → ✓✗✗**, E16 ✗✓✓ → ✓✓✓,
E19 ✓✓✓ → ✓✓✓. Restarted (first attempt `blocked`): r2 E15 (lost again), r3 E15 (lost again), r3 E16 (won), reg-r1 E17 (won).

**Every miss and every restart, read.**
- **r2 E15, attempt 1:** three edits (Ref fields, `parse_ref` with `$`, a second `parse_ref` edit), LOOP-2b's digest 13 failed with
  `too many values to unpack (expected 2) at sheet/sheet.py:60`; the note named the tokenizer's `$` handling instead, step 3 and 4 edited
  `tokens.py`, then steps 5, 7, 8, 9 re-sent step 4's `replace` whose `old` was gone (`occurs 0 times`), a `read_file` of `tokens.py` at
  step 6 between them; LOOP-5, D-095 tried `done` first: acceptance 13 failed. **Attempt 2:** the same three edits, the same digest, then
  four identical no-op re-sends of step 2's tokenizer edit (D-099's answer each time); LOOP-5. Hidden 3/10, 23 regressions: the 4-tuple
  was never sliced in `sheet.py`. Class: the `parse_ref` shape, with the digest naming the line and the notes naming `$`.
- **r3 E15, attempt 1:** ten edits to a 2-failed state (`test_row_absolute_only`: `A$1` → `unknown name 'A'`); step 9's `_REF_DOLLAR` edit
  required a leading `$`, steps 10–13 re-sent it unchanged (no-ops); LOOP-5. Class: the `A$1` shape (row-absolute without a leading `$`).
  **Attempt 2:** nine edits to a 1-failed state (`test_parse_ref`: `(0, 0, False, False) != (0, 0)`), then reads: `tests/test_e06_refs.py`
  twice, `tests_regress/test_E06.py` four times, LOOP-5; hidden 10/10, one regression (that test). Class: the `parse_ref` two-value shape,
  a kind E read loop (R-191). **The same point passed in r1:** r1's E15 stood at the identical 1-failed digest at step 10, edited
  `parse_ref` to return the 2-tuple for plain refs (steps 10–11), ran green at 12, `done` at 13. Same information, another sampled choice
  (R-217).
- **r3 E16, attempt 1:** six edits to 4 failed (`Sheet.copy` missing), then `tests/test_e15_absolute_refs.py` read three times and
  `sheet/sheet.py` four times ("I need to implement Sheet.copy. Let me look at …"), LOOP-5. Attempt 2 accepted, 13 steps, hidden 9/9,
  199.7 s for both. All three E16 runs hidden 9/9: the `SUM(#REF!)` text gap (R-253) did not bite here.
- **reg-r1 E17, attempt 1:** `write_file sheet/functions.py` five times, three of them D-099 no-ops, each note promising the `evaluate._call`
  change that never came; LOOP-5. Attempt 2 accepted in 7 steps; 139.9 s for both.

**Read.** D-102 as ruled: bars 1–3 in both sets, pooled time 79.1 ≤ 82, but one probe item (E15) ✓✓✓ in neither; the gate is not met and
R-240 (a) applies (decide: amend D-102 or move on; no more E15 mechanisms). E15 lost to its known two classes, once each way, both times
in an identical-edit stall or a read loop a restart did not break. Restarts over both sets: 8, 4 won; E15's second attempts 1 of 4 here
(2 of 7 with the screening), E08/E13/E16/E17's 3 of 4: the second attempt loses to the same class on E15 (as the screening read), not
elsewhere. The time: 69.8 s against 83.0 s on the same arm, a 13 s move between two sets, R-227's reason again.

**What it does NOT say.** That the restart arm beats the plain arm per set (22/24 and 20/24 against 21/24 twice); a rate for E15's second
attempt (4 cases); that E08 is settled (✓✓✓ here, 9 of 15 before); why r3-a2 read instead of editing at the point r1 edited (open, R-067).

## The probe set with one restart, D-102's first set on the restart arm (`pl-restart`, R-245) — 2026-10-10 · **20/24, 0 accepted with a regression, regression set 12/12, 83.0 s per item alone (the time is judged pooled with the next set on this arm, R-227): bars 1–3 met, D-102's count 1; 4 restarts in 24 item runs, 2 of them won; E08, E13, E15 and E16 not 3/3 here (the header said E15 and E16 until R-256)**

**Method.** `bench.run --set probe` × 3 and `--set regression` × 1, `--hooks prove,minimap --restarts 1` (D-105), `files_first` off
(D-106's screening missed, R-245), detached, from the worktree on `92309d5`, 21:34–22:29; profile checked before. Records moved to
the main checkout's `runs/p0/`. Bars and times with `spikes/bars_report.py` (R-250). Every miss and every restart read in the store;
E16's hidden failure re-run in the sandbox on the scored copy.

| bar | `pl-restart` |
|---|---|
| fully right (≥ 17/24) | **20/24** |
| accepted with a regression (0) | 0 |
| regression set (12/12) | **12/12** |
| median s per item, alone (pooled with the next set on this arm, ≤ 82) | 83.0 |

Per item: E06 ✓✓✓, E08 ✗✓✓, E09 ✓✓✓, E11 ✓✓✓, E13 ✗✓✓, E15 ✗✓✓, E16 ✗✓✓, E19 ✓✓✓.

**Every restart and miss, read.** Restarted (first attempt `blocked`): r1 E08 (four reads of `tests/test_e07_sheet.py`, then four of
`tests/test_e08_cycles.py`: lost again), r1 E15 (lost again, the budget), r2 E15 (won, hidden 10/10, 345.6 s for both), r3 E13 (won,
10/10, 262.7 s). Misses without a restart: r1 E13 the budget (34 steps) on the text-comparison rules (`_compare` and mixed text and
numbers), one hidden E11 regression; r1 E16 **accepted with every proof green and hidden 8/9**: the hidden
`test_range_endpoint_out_of_bounds_whole_range_is_ref` wants `=SUM(#REF!)` and the copy wrote `=SUM ( #REF! )`, a formatting rule
no proof pins (a proof gap of R-188's kind).

**Read.** The restart turned 2 of 4 blocked first attempts into wins; the time stays near the arm's spread (83.0 s against 95.1 and
70.5 for the plain arm's two sets). D-102: bars 1–3 met, so the count on this arm is 1; the gate needs the next set on the same arm
to meet bars 1–3, the pooled time ≤ 82, and E08, E13, E15 and E16 to be 3/3 in it (corrected by R-256: this line said E15 and E16).

**What it does NOT say.** That the restart arm is better than the plain arm (20/24 against 21/24 and 21/24); the second attempts' rate
(4 cases, 2 won, with the screening 4 of 8).

## D-106 screened: files before history, E13 × 5 and E15 × 5 (`pl-files-*`, R-244) — 2026-10-10 · **E13 5/5 at 106.0 s (both bars met, the time one by 1.8 s); E15 1/5 (bar ≥ 3 missed, about a 10 % chance at its 58 % base), its four losses the known classes; seconds per step 5.0–5.4 against about 6.9; 52 of 129 calls re-read under 30 % of the prompt; stays dark**

**Method.** Step 0 first (R-244): two consecutive recorded prompts (`pl-plain2-r1` E13, steps 18 → 19, `run_tests`, no file changed)
sent prompt-only (`max_tokens` 1), today's order and files first: the second prompt re-read 10,611 of 10,987 tokens (5.6 s) against
621 (0.5 s). Then `bench.run --items E13` × 5 and `--items E15` × 5, `--hooks prove,minimap --cfg files_first=true`, detached,
21:12–21:32, from the worktree on `52d33e7`; records moved to the main checkout's `runs/p0/`. Bars fixed in D-106 before the run. The
server log since 21:12 read for the share of each prompt evaluated anew.

| item | fully right (bar) | median s per accepted run (bar) | median s per step |
|---|---|---|---|
| E13 | **5/5** (≥ 4) | **106.0** (≤ 107.8) | 5.41 |
| E15 | **1/5** (≥ 3) | 108.6 (≤ 115.4) | 5.04 |

**Every E15 loss, read.** r1: `parse_ref` widened, five no-ops re-sending its 4-tuple version, LOOP-5 (hidden 10/10, E06's
regression); r3: the budget, after reverting `parse_ref` to two values and adding `parse_ref_full` (the winners' shape) while
`sheet.py` was being updated; r4: "the old tests expect parse_ref to return a 2-tuple", a read loop on `sheet.py`, LOOP-5 (kind E);
r2: the `A$1` word-branch class, three no-ops, LOOP-5. The same classes as every E15 set on record; nothing in them points at the
section order, and nothing clears it either.

**Read.** The cache gain is real but partial: 52 of 129 calls re-read under 30 % of the prompt, the median share stays 0.95 (edit
steps change the files; a repeated `read_file` rewrites the earlier read's history entry). Seconds per step fell from about 6.9 to
5.0–5.4. E15's 1 of 5 misses its bar; whether the order harms E15 or the five runs fell low by chance is open (P ≈ 0.10).

**What it does NOT say.** That the order harms E15 (five runs, the known classes); the time gain on a whole probe set.

## R-242: how much of each step's prompt the server reads again — 2026-10-10 · **in 200 of 200 recent calls more than 90 % of the prompt was evaluated anew (median 96 %); prompt processing took a median 4.8 s per step against 2.1 s of generation; consecutive prompts share only 25 % of their text (median of 57 pairs), because "Current files", the largest part, is rebuilt after the growing step history**

**Method.** No GPU. LM Studio's server log (`~/.lmstudio/server-logs/2026-10/2026-10-10.4.log`): for the latest 200 calls (the
restart screening), each `prompt eval time = … ms / N tokens` line against the request's `prompt_tokens`, and the generation's
eval time. From the run stores (`pl-restart-scr-e15-r1`, `-r2`, `pl-plain2-r1` E13, `-r2` E09): the common prefix, in characters,
of each step's prompt with the next step's (57 pairs). Scripts inline in the session.

**Result.** Evaluated anew: median 96 % of the prompt (min 91 %); prompt evaluation median 4.8 s at about 1,900 tokens/s,
generation median 2.1 s: about 70 % of a step's time is reading the prompt again. The shared prefix of consecutive prompts:
median 25 % (12–40 %); the first difference is where the new step joins "Steps so far", and everything after it, "Current files"
included, follows it. One call read in full: 10,915 prompt tokens, 10,539 evaluated; the log shows the slot chosen "by LCP
similarity, f_sim_best = 0.346, f_keep = 0.348" and host-memory cache entries of about 1.3 GB being evicted.

**Read.** FEED-5 (PLAN: a frozen prefix, only the run tail grows) is followed in its order but not its aim: the files, about
two thirds of a prompt, sit after the history and are rebuilt every step, so they are never in the shared prefix. The server reuses
even less than the shared 25 %, a second gap not explained by the order (LM Studio's host-memory prompt cache; not separable here).

**What it does NOT say.** That reordering reaches the cache (the server's own reuse gap is open); what a reorder does to the
model's choices (section order is part of what it sees).

## D-105 screened: E08 × 10 and E15 × 10 with one restart (`pl-restart-scr-*`, R-239) — 2026-10-10 · **E08 10 of 10 (an effect by the criterion; 9 of the 10 first attempts were already right, the restart added one), E15 8 of 10 (suggestive); second attempts 2 of 4 right (E08 1 of 1, E15 1 of 3); feasibility met before (`pl-restart-e08-r1..r3`)**

**Method.** Feasibility first (R-236): `bench.run --items E08 --hooks prove,minimap --restarts 1` × 3, 20:18–20:19. Then the
screening, the same with `--items E08` × 10 and `--items E15` × 10, detached, one after another, 20:20–21:00, from the worktree on
`bd4865d`; records moved to the main checkout's `runs/p0/`. Criterion fixed in D-105 (R-238, R-239): per item ≥ 9 of 10 fully right
an effect, 8 suggestive (bases since `pl-input-r1`: E08 24 of 37, 65 %; E15 45 of 78, 58 %); the second attempts' rate against the
first attempts'; seconds per item with both attempts. Both attempts of every restarted run read in the store.

| item | fully right | restarted (first attempt blocked) | second attempt fully right | median s per item |
|---|---|---|---|---|
| E08 | **10 / 10** | 1 (r5) | 1 / 1 | 29.0 |
| E15 | **8 / 10** | 3 (r5, r7, r8) | 1 / 3 | 135.1 |

Feasibility (`pl-restart-e08-r1`): attempt 1 four identical reads of `tests/test_e07_sheet.py` (LOOP-5), attempt 2 read it twice,
wrote `sheet/sheet.py`, fixed two failing tests, accepted (57.4 s for both).

**Every restart, read.** E15 r5: attempt 1 a read loop on `refs.py`, "parse_ref returns a 4-tuple" (kind E), LOOP-5; attempt 2 the
budget (28 steps) on the E06/E09 rule clash (`tokenize('foo')` must raise, `foo` a function name), as `pl-newly-e15-r3`. E15 r7:
attempt 1 an identical-edit episode on `tokens.py` (4 no-ops), LOOP-5; attempt 2 a circle on `tokens.py` around `$`, LOOP-4 at 7
(the row-absolute class both times). E15 r8: attempt 1 a read loop on `sheet.py`, LOOP-5; attempt 2 accepted through GREEN-1. E08
r5: attempt 1 blocked, attempt 2 accepted.

**Read.** E08 meets the effect bar, but mostly through its first attempts (9 of 10; the chance of ≥ 9 of 10 at 65 % is about 9 %): the
restart turned the one loss into a win. On E15 the restart won 1 of 3; the two that lost again lost to the same classes in the
second attempt (the row-absolute shape, a rule clash), so the attempts look less independent on E15 than R-217's identical prompts
suggest, on three cases. The time cost stays bounded: a restart follows a blocked attempt, usually short (E08 r5 and the feasibility
run 57 s for both).

**What it does NOT say.** A rate for the second attempt (4 cases); that the restart raised E08 (its first attempts alone were
9 of 10); the probe set's level with restarts (not run).

## D-097's feasibility check: thinking on, default effort and `low`, five E15 repair prompts (R-232, R-236) — 2026-10-10 · **0 of 10 calls returned an action: every call thought to the 4,096-token cap (`finish_reason: length`), median reasoning 13,890 chars at the default and 13,901 at `low`; `low` does not bound the thinking on this server; by R-236 no measurement follows**

**Method.** The client's effort parameter (D-097, R-232: `chat_template_kwargs.reasoning_effort`, thinking on). Five recorded E15
prompts, each the step right after the first check that shows `A$1` failing (`pl-input-r1..r3`, `pl-history-e15-r1`, `-r2`, all
step 4), each sent once with thinking on and no effort (the template's default, `xhigh`) and once with `low`, through LM Studio
(`p0`, 16k, parallel 1), at the arm's cap (4,096) and temperature (0.3), with the arm's action schema; 19:47–19:57. The script's
prints were block-buffered into its log until the end; the calls were followed in LM Studio's server log
(`~/.lmstudio/server-logs/2026-10/2026-10-10.4.log`), which also shows `"reasoning_effort": "low"` arriving with the `low` requests.
Script in the session scratchpad (`effort_check.py`).

| effort | calls | finish | median reasoning | median s | actions |
|---|---|---|---|---|---|
| default (`xhigh`) | 5 | length × 5 | 13,890 chars | 55.8 | 0 |
| `low` | 5 | length × 5 | 13,901 chars | 54.9 | 0 |

**Read.** P0's reading stands on today's build and server: thinking on does not end within a step's cap, and `low` changes
nothing measurable (whether LM Studio drops the variable before the template or the model ignores the template's sentence is not
separable here). The prompt took about 8,400 tokens of the 16,384 (server log: `n_tokens = 12543` at the end of a call), so a
larger cap does not fit the profile either. By R-236 (no output, no measurement) D-097's step 0 stops here.

**What it does NOT say.** That a hard budget (llama.cpp's `--reasoning-budget N`, a profile change) would fail; that thinking
cannot help this model in a larger context.

## D-102's second probe set (`pl-plain2`, R-230) — 2026-10-10 · **21/24, 0 accepted with a regression, regression set 11/12 (bar 3 missed), 70.5 s alone; pooled with `pl-plain` the time holds (78.4 s, R-227), but `pl-plain2` misses bar 3 and E19 is ✓✓✓ in neither set: D-102 not met, its count back to 0**

**Method.** As `pl-plain` (`--set probe` × 3, `--set regression` × 1, `--hooks prove,minimap`, the defaults), detached, from the
worktree on `93a6476`, 19:02–19:43; profile checked before. Records moved to the main checkout's `runs/p0/`. Bars per set (D-080),
time pooled over both sets (R-227: each item's median over the accepted runs of both, then the median over items). Every miss
read in the store.

| | `pl-plain` | `pl-plain2` |
|---|---|---|
| fully right (≥ 17/24) | 21/24 | 21/24 |
| accepted with a regression (0) | 0 | 0 |
| regression set (12/12) | 12/12 | **11/12** |
| median s per item, alone (pooled, ≤ 82) | 95.1 | 70.5 (**78.4** pooled) |

Per item, `pl-plain` → `pl-plain2`: E08 ✓✓✓ → ✗✗✓, E15 ✓✓✗ → ✓✓✓, E16 ✓✓✗ → ✓✓✓, E19 ✓✗✓ → ✗✓✓, the other four ✓✓✓ in both.
✓✓✓ in at least one set: every probe item except E19.

**Every miss, read.** r1 and r2 E08: opening reads of `tests/test_e07_sheet.py`, then four identical reads of `sheet/refs.py`
("let me check the refs module for ref_name helper"), a file shown whole under the current files; LOOP-5 at 7, no edit (kind A,
here with a search intent on a source file). r1 E19: the visible tests green (71 of 71), one proof red (`test_g5_self_reference_is_a_cycle`:
`['A1', 'B1'] != ['B1']`); the model's note "the main test suite passed … run it once more to confirm", three identical runs,
LOOP-5 at 21 on a red proof, rightly (D-091's class: a red proof after a green acceptance, not acted on). reg E17: the same
`write_file` of `sheet/functions.py` sent four times from step 3 (an exact-resend episode, D-099's answer each time), LOOP-5 at 6,
hidden 3/10.

**What it does NOT say.** That the arm regressed on E17 (one run); that E19 cannot be ✓✓✓ on this arm (`pl-bundle`, the same arm
by flag, had E19 ✓✓✓); a level beyond these two sets.

## EXEC-1 on E15 × 10 (`pl-snip-e15-r1..r10`, R-226) — 2026-10-10 · **the instrument bar not met: in 0 of the 9 runs whose tests showed `A$1` failing was `run_snippet` called before the next `tokens.py` edit; 6 of 10 fully right (no effect shown, no harm); the snippet was called twice in ten runs, both in accepted runs and elsewhere; stays dark**

**Method.** `bench.run --items E15 --hooks prove,minimap,snippet` × 10, detached, one after another, after `pl-plain`, from the
worktree (D-101 on, D-104 dark), 18:36–18:57; records moved to the main checkout's `runs/p0/`. Per run: the first check whose
failing lines name `A$1` (D-094's calling line), the next `tokens.py` edit after it, every `run_snippet` step; the four losses read
in the store. Criterion fixed in R-226 (D-091's addendum).

| run | `A$1` red at | next `tokens.py` edit | snippets | ending |
|---|---|---|---|---|
| r1, r4, r10 | 3, 3, 4 | 5, 8, 7 | – | accepted, 10/10 |
| r5, r8 | 3, 4 | 5, 5 | 9, 13 | accepted, 10/10 |
| r7 | never | – | – | accepted, 10/10 |
| r2 | 5 | 6 | – | blocked by LOOP-5 at 13, eleven `tokens.py` edits, `parse("A$1")` still red, hidden 3/10 |
| r3 | 3 | 4 | – | blocked by LOOP-5 at 16, "parse_ref returns a 4-tuple" (kind E), 32 regressions |
| r6 | 3 | 4 | – | blocked by LOOP-4 at 13, circles on `tokens.py` around `A$1`, hidden 7/10 |
| r9 | 5 | 7 | – | blocked by LOOP-5 at 17, a read loop on `tests/test_e06_refs.py` (kind E), 33 regressions |

**Read.** The model goes from a red `A$1` straight to the next edit in every run; the snippet, offered in every prompt, is not
the step it takes there (as on E16, D-091: never called; `pl-exec`: unprompted in 10 of 24 runs, rarely at the red state). The
losses are the row-absolute tokenizer class (r2, r6) and `parse_ref`'s shape (r3, r9). Median seconds of the accepted runs 120.5.

**What it does NOT say.** That executing a candidate fix would not help if it were taken; a rate (6 of 10 against 53 %).

## The plain-arm probe set, D-102's first count (`pl-plain`, R-221) — 2026-10-10 · **bars 1–3 met (21/24, 0 accepted with a regression, 12/12), bar 4 missed (95.1 s per item against ≤ 82): the set does not count, D-102's count stays 0; the same arm measured 67.5 s in `pl-bundle`, so the time bar moves by about 28 s between two sets of one arm**

**Method.** `bench.run --set probe` × 3 and `--set regression` × 1, `--hooks prove,minimap`, the defaults (D-101 on since R-214,
D-104 dark), detached, from the worktree on `b5352e0`, 17:41–18:36, after D-104's screening in the same script; profile as R-052.
Records moved to the main checkout's `runs/p0/`. Bars as D-080, time as R-065 (the script that reproduces `pl-editcheck` and
`pl-newly`). Every miss read in the store.

| bar | `pl-plain` | `pl-bundle` (same arm) | `pl-newly` |
|---|---|---|---|
| fully right (≥ 17/24) | **21/24** | 23/24 | 19/24 |
| accepted with a regression (0) | 0 | 0 | 0 |
| regression set (12/12) | **12/12** | 10/12 | 12/12 |
| median s per item (≤ 82) | **95.1** | 67.5 | 79.7 |

Per item, `pl-newly` → `pl-plain`: E08 ✓✗✗ → ✓✓✓, E15 ✗✗✓ → ✓✓✗, E16 ✓✓✓ → ✓✓✗, E19 ✓✓✗ → ✓✗✓, the other four ✓✓✓.

**Every miss, read.** r2 E19: LOOP-5 at 25 after four identical `read_part` of `recalc_order` while `test_cycle_excluded`
failed (kind C), hidden 8/10. r3 E15: LOOP-5 at 13 after four reads of `tests/test_e06_refs.py`, "parse_ref returns a 4-tuple but
existing tests expect a 2-tuple" (kind E, R-191), hidden 10/10 with E06's `parse_ref` regression. r3 E16: the budget (40 steps)
on a red `test_absolute_part_stays`, `unexpected character '$' at position 3 at sheet/tokens.py:81 · called from … s.copy("A2",
"B2")`; the last steps rewrote the `#REF!` check on that line, not the `$` handling, hidden 9/9 at the end.

**The time.** Seconds per step 6.9 in all three runs (6.2–6.8 in the earlier sets), so neither the profile nor the session's
sandbox analysis during r2 explains it; accepted runs took more steps (E13 19, 19, 19 against 12, 18, 10; E15 13 and 25 against
17). `pl-bundle` ran the same arm (D-101 then on by flag, E06's new proofs) at 67.5 s: two sets of one arm differ by about 28 s
on R-065's measure, near the bar's 82.

**What it does NOT say.** That the arm got slower (the same arm measured 67.5 s an hour earlier); that D-102 can only be met by
luck (one pair of sets).

## R-222's refinement: does E15's first tested attempt predict the outcome? — 2026-10-10 · **no: at the first test run after the first `tokens.py` edit only 4 of 62 runs tokenize `A$1` (3 of them right, against 31 of the other 58); every first `tokens.py` edit only changes a regex constant; winners and losers start equally broken, and the run is decided during repair**

**Method.** No GPU, no model on the host. Every E15 run from `pl-input-r1` through `pl-noopcheck-e15-r5` (62). Each run's files at
the first check (`run_tests` or LOOP-2b's run) at or after its first landed edit of `sheet/tokens.py`, rebuilt from the record
(`FileStates` over E15's start state), tokenize `A$1`, `$A$1`, `$A1` in the sandbox (`run_in_sandbox`, read-only, no network); an
input counts as handled when it gives exactly one REF token. The first `tokens.py` edit is "loop" when its new text touches the
`tokenize` loop (a keyword heuristic: `tokenize`, `src[`, `ch `, `isalpha`), else "regex only". Criterion fixed before (from the
refinement): the first attempt predicts if runs handling `A$1` there end fully right at least twice as often and at least 20
points more often. A first unit (the first landed `tokens.py` edit alone) gave all three shapes raising in all 62 runs, an
instrument reading: that edit is usually one regex constant, as `pl-bundle-r1` step 3 shows; the unit was changed to the first
tested attempt. Script in the session scratchpad (`first_edit.py`).

| at the first tested attempt | runs | fully right |
|---|---|---|
| `A$1` handled | 4 | 3 (75 %) |
| `A$1` not handled | 58 | 31 (53 %) |

**Read.** The first attempt does not decide E15: nearly every run, winners included, reaches its first test with `A$1` failing
(most with `$A$1` and `$A1` failing too), and the winners repair it. Repair-phase measures (EXEC-1, D-097) aim at the place
where runs part. The 75 % on 4 runs says nothing.

**What it does NOT say.** Why the winners' repair succeeds (R-217: the same information); the heuristic's precision on "loop"
edits (0 of 62 flagged; a regex-only first edit is what the step lists show).

## D-104 on the GPU, E15 × 5 and E14 × 5 (`pl-noopcheck-*`, R-220) — 2026-10-10 · **criterion (2) not met: the instrument held (the checks ran and the failing line was quoted in both answers it gave), but E14 r4 went on to 4 no-ops after it, re-sending "unreachable" against green visible tests; E15 4/5, E14 4/5; stays dark**

**Method.** `bench.run --items E15` × 5 then `--items E14` × 5, `--hooks prove,minimap --cfg noop_runs_checks=true`, detached, one
after another, from the worktree on `b5352e0`, 17:24–17:41; records moved to the main checkout's `runs/p0/`. Per run: where
D-104's line fired, R-099's episodes, the ending; E14 r4 and E15 r5 read step by step. Bases since `pl-input-r1`: E15 30 of 57
fully right (53 %), E14 6 of 7 (86 %).

| run | D-104 fired | episodes (start, no-ops, resends, broken by) | ending |
|---|---|---|---|
| E15 r1–r4 | – | – | accepted, 10/10 |
| E15 r5 | – | – | blocked by LOOP-4 at 7 (two circles on `tokens.py`, `parse_ref` widened), hidden 3/10 |
| E14 r1–r3 | – | – | accepted, 10/10 |
| E14 r4 | step 6 | (4, 1, 0, step 5), (6, 4, 3, none) | blocked by LOOP-5 at 10, hidden 10/10 |
| E14 r5 | step 12 | (12, 1, 0, step 14) | accepted, 10/10 |

**E14 r4, read.** Step 3's tests: `ABS(-3.5)` gave `-3.5` and `ROUND(1.005,2)` gave `1.5025`, so the new code ran. Step 4 re-sent
step 2 ("unreachable … after the AVERAGE return"), D-100 answered with step 3's failing line; step 5 landed an edit; step 6
re-sent it with no check since, and D-104 ran the checks: the visible tests 50 of 50, one proof red (`ABS()` gives `#DIV/0!`, the
arity rule wants `#VALUE!`), regression proofs green; the answer quoted that line. Steps 7–10 kept the note "the ROUND and ABS
code is unreachable" and re-sent step 5 until LOOP-5. The information was in front of the model, the green visible tests
contradicting its note, and it did not act on it (R-217's lesson); the block is right (a proof red).

**Read.** The instrument works as built; the case it targets did not break in the one run where the loop went on. Fully right:
E15 4/5 against 53 %, E14 4/5 against 86 %. Not adopted; dark.

**What it does NOT say.** That D-104 cannot help (2 firings in 10 runs; E14 r5's episode broke at once after it); a rate.

## R-216: identical-edit episodes that re-send the run's own last edit, with and without a check after it — 2026-10-10 · **holds by the letter with a thin margin: 54 episodes in 41 labels had no check between the re-sent edit and the first no-op, and 31 % of them ended without a landed edit against 17 % of the 23 with a check; long unbroken loops occur on both sides (5 and 3)**

**Method.** No GPU. Every product-loop run from `pl-view-r1` through `pl-bundle-reg-r1`; R-099's episodes (`noop_episodes`) whose
first no-op re-sends the run's own last landed edit of that file (`locarness.noop.own_resend`, D-100's case): 77 episodes. "A
check after it": a recorded digest (`tests ran`) at or after the re-sent edit's step and before the first no-op (LOOP-2b's run
inside that edit's result counts). "Broken": a landed edit ends the episode (`broken_by`). Criterion fixed in R-216 before
computing. Script in the session scratchpad (`resend_study.py`).

| | episodes (labels) | broken by a landed edit | not broken | of them 4+ no-ops |
|---|---|---|---|---|
| no check after the re-sent edit | 54 (41) | 37 | **17 (31 %)** | 5 |
| a check after it | 23 (21) | 19 | **4 (17 %)** | 3 |

**Read.** (1) and (2) hold. The case that started it, `pl-bundle-reg-r1` E14: the tests at step 3 showed the new ROUND code
reached (`1.00` against `1.01`), step 4 moved the code, and steps 5–8 re-sent step 4 with "unreachable" in the note; D-100's
answer named step 4 and its note but had no failing line, because nothing ran after step 4. The margin is thin (4 of 23 against
17 of 54), and three long loops had a check (`pl-map3-r1`, `pl-editcheck-r3`, `pl-noop-e15-r1`, all E15): a test result in hand
does not end every loop.

**Design draft (not ruled; D-087).** When a no-op re-sends the run's own last edit and no check has run since that edit, code
runs the checks before answering (LOOP-2b's run, D-090) and D-100's answer quotes the failing line it got, as it already does when
a check exists. The planned measure it builds: LOOP-3 ("Auto-test" after an edit, PLAN; built at LOOP-2's threshold as LOOP-2b,
D-090), here at a second moment; it amends D-100. Criterion, if built: offline, `spikes/replay_run.py` over `pl-bundle-reg-r1` E14
shows the check and the quoted line at step 5; then E15 × 5 and E14 × 5 (about 15 min): the line in every such answer (instrument),
fewer episodes of 3+ no-ops than the record's rate, no harm.

**What it does NOT say.** That a test result would have changed E14's step 5 (the model misread one at step 3); a rate beyond the
record.

## D-101 on E10 × 10 (`pl-invmark-e10-r1..r10`, R-214) — 2026-10-10 · **0 opening read loops in 10 (R-214: adopt at ≤ 1); 9 of 10 fully right; the one loss (r7) never read a test file, so its prompts are the base arm's; D-101 adopted, on by default**

**Method.** `bench.run --items E10 --hooks prove,minimap --cfg inventory_marks_read=true` × 10, detached, one after another,
from the worktree on `c88401f`, 17:06–17:11; records moved to the main checkout's `runs/p0/`. Question (R-214): did D-101 cause
`pl-bundle-reg-r1` E10's opening read loop (E10: 0 loops in 11 runs before)? Rule fixed before: ≤ 1 opening read loop → adopt,
≥ 2 → remove. r7 read step by step, with the inventory line of each prompt.

**Result.** No opening read loop. r1 opened by reading `tests/test_e05_format.py`, as the `pl-bundle` loop did, saw it marked
"(shown above)" at step 2, and edited `sheet/sheet.py`. r7 (blocked by LOOP-5 at step 5, hidden 0/5): `read_file sheet/sheet.py`
and `run_tests` in turn, the note "check how csv is used elsewhere in the codebase" (R-203's search intent), no edit; it read no
test file, so its inventory line marked only the item's own test file at every step, as in the base arm: D-101 played no part.

**Decided (R-214 a):** D-101 adopted; `RunConfig.inventory_marks_read` defaults to `True` (test and break check `D-101-default`).
The line is now true after a read; D-101 is not credited with fewer loops (E08 × 10: 4 in 10 against 7 in 18).

**What it does NOT say.** That E10's `pl-bundle` loop was sampling alone (one loop in 22 E10 runs now); a rate for r7's search
loop.

## R-217: did the right and the wrong runs of an item see different information? — 2026-10-10 · **no: in 13 item groups across 5 arms every run's step-1 prompt is byte-identical, and at the first step where a failing and a passing run act differently the prompts are identical once the model's own earlier notes are masked (45 of 45 pairs); the difference is the sampled choice (temperature 0.3), not what the harness showed**

**The owner's theory (R-217):** every miss can be solved mechanically by giving the model the right amount of information. Its
testable form on the record: a failing run and a passing run of the same item differed in what the harness showed.

**Method.** No GPU. Arms `pl-newly`, `pl-bundle`, `pl-invmark-e08`, `pl-own2`, `pl-editcheck`; every item with at least one fully
right and one not fully right run in the arm (13 groups). (1) The step-1 prompts of all runs in a group compared byte for byte.
(2) For each failing run against each passing run: the first step whose call differs, and whether the two prompts at that step
are byte-identical. (3) Where they are not, the two prompts compared again with every `note` the model wrote masked. Scripts
in the session scratchpad (`divergence.py`).

**Result.** (1) Identical in 13 of 13 groups. (2) At the first different action the prompts are byte-identical in 19 of 45
pairs (at step 1, or after identical steps), and differ in 26. (3) In all 26, the prompts are identical once the notes are masked: the
actions before were the same, so the files, results and digests were the same; only the wording of the model's own notes
differed. Example: `pl-newly-r2` E08 (loop) and `pl-newly-r1` E08 (accepted) both read `tests/test_e07_sheet.py` at step 1; at
step 2, with the same files, history and inventory, r1 wrote `sheet/sheet.py` and r2 read the file again.

**Read.** On this record the theory's strict form does not hold: no failing run lacked information that a passing run had at
the point where they parted. The model is a sampler at temperature 0.3 (`locarness/run.py`, `complete(..., temperature=0.3)`),
and identical information gives different choices. The theory's broader form is what the history of this project measures:
what the harness shows changes how often the right choice is sampled (VIEW-1, the digest, the failing input and the test history
moved the probe set from 14/24 to 19–23/24); D-101 is a change of shown information that did not move it. So the mechanical
target is not "the missing fact" but "a prompt under which the right choice is sampled nearly always", plus guards that end a
wrong branch early (LOOP-5). **Found:** the temperature, 0.3 for every step, is in code with no decision behind it.

**What it does NOT say.** That more or different information cannot raise the rate (it has before); that temperature 0 would help
(a fixed choice repeats a wrong branch as reliably as a right one; nothing was run); anything beyond these five arms.

## The bundled probe set: D-101 on and E06's two new proof cases (`pl-bundle`, R-208) — 2026-10-10 · **bars 1, 2 and 4 met (23/24 fully right, 0 accepted with a regression, 67.5 s per item), bar 3 missed: regression set 10/12 (E10 an opening read loop, its first loss in 12 runs; E14 an identical-edit loop after a misread failure); D-101 not cleared; the set does not count toward D-102**

**Method.** `bench.run --set probe` × 3 and `--set regression` × 1, `--hooks prove,minimap --cfg inventory_marks_read=true`,
detached, one after another, from the worktree on `e6bcec2` (E06's proof gains `tokenize("A0")` raises and `-C3` with an empty
cell is 0, R-188; `bench.check` 0 problems), 16:20–17:00; profile as R-052, checked before the start. Records moved to the main
checkout's `runs/p0/`. Bars as D-080, time as R-065, computed by a script that reproduces `pl-editcheck` (20/24, 72.8 s) and
`pl-newly` (19/24, 79.7 s) exactly. Every miss read step by step (note, call, result, the inventory line of each prompt).

| bar (D-080, time R-065) | `pl-bundle` | `pl-newly` |
|---|---|---|
| fully right (≥ 17/24) | **23/24** | 19/24 |
| accepted with a regression (0) | **0** | 0 |
| regression set (12/12) | **10/12** | 12/12 |
| median s per item (≤ 82) | **67.5** | 79.7 |

Per item, `pl-newly` → `pl-bundle`: E08 ✓✗✗ → ✓✗✓, E15 ✗✗✓ → ✓✓✓, E19 ✓✓✗ → ✓✓✓, the other five ✓✓✓ in both (E06's numbers
are not comparable across the two sets: its proof is stricter now, R-188).

**Every miss, read.** r2 E08: kind A, `tests/test_e08_cycles.py` read four times, "check if there are any existing tests for
precedents or cycles beyond what's shown"; the file is the item's own test, marked "(shown above)" in every arm. reg E10: kind A,
`tests/test_e05_format.py` read four times, "check how format_value is imported/used elsewhere" (a search intent, R-203), LOOP-5
at step 4, hidden 0/5; E10's first loss and first read loop in 12 runs since VIEW-1. Its step-1 prompt is the base arm's; from
step 2 the line marks the file "(shown above)" (D-101) and the model reads it again. reg E14: the tests at step 3 showed
`ROUND(1.005, 2)` giving `1.00` against `1.01` (the new code was reached); the note called the code "unreachable" and steps 5–8
re-sent step 4's edit, each answered by D-100's own-resend line (no test had run after step 4, so no failing line was there to
quote); LOOP-5 at step 8, hidden 8/10: the identical-edit loop of HANDOVER §4 (E14: 2 losses in 15 runs before, one with an exact
resend). The inventory line plays no part in E14.

**Read.** The probe set is the best on record, with E15 and E19 ✓✓✓; D-101 showed no effect on read loops in its own E08 × 10, so
this is not read as D-101's effect. The regression bar is missed by two runs: E14's class is D-099/D-100's open case (a misread
failure re-sent as the same edit), unrelated to D-101; E10's loop ran with D-101's mark from step 2, so harm is not excluded.

**What it does NOT say.** That D-101 caused E10's loop (one run; the first read precedes any difference); that the probe set's
23/24 is the arm's level (three runs per item); anything about D-102's count (this set changed the arm and misses a bar).

## R-206: a read's note naming the next action, against an exact repeat, on every item since VIEW-1 — 2026-10-10 · **does not hold: besides E08 only E16 has ≥ 5 reads in both groups, and it repeats more with the next action named (0.29 against 0.21); pooled without E08 0.167 against 0.207 (bar: twice); on E08 itself 0.61 against 0.59 per read; R-203's per-run correlation does not survive the per-read unit**

**Method.** No GPU. Every `read_file`/`read_part` step of every product-loop run from `pl-view-r1` through `pl-invmark-e08-r10`
(1,031 reads). A note names the next action when it says what follows the read (`before rewriting/writing/editing/implementing/
changing/fixing/adding …`, `then I'll …`, `then write/edit/fix/add/implement`, `so I can …`); all 54 matches were read, all of
them such an intent. Outcome: the next step repeats the same read exactly. Criterion fixed in R-206 before computing. Script in
the session scratchpad (`next_action.py`).

| item | named: reads / repeats | not named: reads / repeats |
|---|---|---|
| E08 | 36 / 22 (0.61) | 96 / 57 (0.59) |
| E16 | 7 / 2 (0.29) | 116 / 24 (0.21) |
| the other 14 items | 11 / 1 | 765 / 158 |
| **pooled without E08** | **18 / 3 (0.167)** | **881 / 182 (0.207)** |

**Read.** Named next actions are rare outside E08 (18 of 899 reads) and do not go with fewer repeats; on E08 the 13 repeats of
`pl-view-r3` ("… before writing code", every note) show a named next action inside a long loop. R-203's run-level finding (the
first note of an E08 run, 1 of 7 against 10 of 16) stays a one-item correlation in the opening note; nothing here supports a
design that asks the note for its next action.

**What it does NOT say.** That the note's wording has no link to looping (one pattern, one unit); why the model re-reads a file it
has (R-067's question stays open).

## R-203: notes that ask to search across files, since VIEW-1, against read loops — 2026-10-10 · **the search intent holds by R-192's letter (5 loops in 5 labels; on E08/E19, 5 of 10 runs with an early search note loop against 16 of 100 without) but covers 3 of the 19 opening loops; since `pl-input-r1` kind A is mostly a re-read of one named file already in view ("check the existing sheet tests for conventions", 10 loops against 2 search loops)**

**Method.** No GPU. Every product-loop run since `pl-view-r1` through `pl-invmark-e08-r10`; each step's note from `steps.output`. A
pattern proposes search-intent notes (`other test files`, `any other tests`, `other tests that/which/might`, `beyond what's shown`,
`used elsewhere`, `which files`, …); all 78 matches were read: about 40 ask what other files hold or use something, the rest
are false matches (a helper that "references it", E19's self-reference notes, `parse_ref` callers already named). Criterion,
fixed in the script before it ran: (1) ≥ 3 read loops in ≥ 2 labels start with such a note; (2) on the same items, runs with
such a note in their first three steps loop more often than runs without, and the passing runs with one edit within two steps of
it. Script in the session scratchpad (`search_intent.py`).

| | runs | read loop | fully right |
|---|---|---|---|
| E08, an early search note | 4 | 3 | 0 |
| E08, none | 58 | 13 | 44 |
| E19, an early search note | 6 | 2 | 1 |
| E19, none | 42 | 3 | 30 |

**Read.** (1) 6 loops start with a matching note, one a false match (`pl-history-e15-r3`, a `parse_ref` note): 5 in 5 labels
(`pl-inv2-r2`/`-r3` E19, `pl-map2-e08-r1`, `pl-invmark-e08-r4`, `-r6`). (2) Met on E08 and E19; 2 of the 3 passing runs with an
early search note edited within two steps. **Reach:** of the 19 opening loops on E08/E19 since VIEW-1 (a loop starting at step
≤ 3), 3 start with a search note, 16 with a read intent on one file. Since `pl-input-r1` (inventory and mini-map on), 10 loops
say "let me first check the existing sheet tests for conventions" (or "for regressions") and read `tests/test_e07_sheet.py`,
which the prompt already shows whole from step 2; 2 state a search (`pl-invmark-e08-r4`, `-r6`). The main shape asks for a file
the model has: no missing fact is named in its notes.

**Design draft (not ruled; D-087).** PLAN §8's query-back, built for the workspace: an action `search(text)` answering with
`path:line: line` for each match in the workspace's text files, token-capped with a count of the rest (QB-1), a step like any
other (QB-2), and saying what it searched when nothing matched ("0 matches in 23 files", LOOKUP-1). The planned measure it
builds: the query-back `search` (PLAN §8, QB-1, QB-2, LOOKUP-1); replaces none. A screening cannot show an effect on loops at
this reach (about one search-intent loop in 20 E08 runs on today's arm); its criterion could only be the instrument (the action
used when a note states a search) and no harm.

**Found, not a cause.** E08 since `pl-input-r1`, the 23 runs opening with a read: when the first note names the next action
(`before rewriting`, `before writing`, `then write` …, a pattern on the note), 1 of 7 loop; without it, 10 of 16 loop. A
correlation inside the model's own output, one item, one pattern: nothing the harness sets; no planned measure asks the note for
the next action (NOTE-1 is run-end notes, CALL-1 extra calls).

**What it does NOT say.** Why the model re-reads a file it has (R-067's open question stands); that a search action would end
the search-intent loops (nothing was run with one); the numbers beyond this record (10 runs with an early search note).

## D-101 on the GPU, E08 × 10 (`pl-invmark-e08-r1..r10`, R-200) — 2026-10-10 · **criterion (2) not met: 4 opening read loops in 10 (bar ≤ 1; base 7 of 18); the marked line was in every looping prompt from step 2, so the false line is not kind A's cause; 7 of 10 fully right (base 11 of 18); stays dark**

**Method.** The arm (`--hooks prove,minimap`, defaults) with `--cfg inventory_marks_read=true`, `bench.run --items E08` × 10,
detached, one after another, run from the worktree on `ec12ba7`, 15:48–15:52 (14–40 s per run); profile as R-052, checked
before the start (16k, parallel 1, f16 K/V, flash attention on). Records moved to the main checkout's `runs/p0/`. Per run: the
first five actions, read loops starting at step ≤ 3, the ending; for r2, r3, r4, r6 and r10 every step's note, call, result,
and the inventory line of the prompt it saw (`steps.prompt`).

| run | opening | read loop | ending |
|---|---|---|---|
| r1, r8 | `tests/test_e07_sheet.py` once (r8 twice), then `write_file sheet/sheet.py` | no | accepted, right |
| r5, r7, r9 | an edit at step 1 | no | accepted, right |
| r2, r10 | `tests/test_e07_sheet.py` × 3, then `write_file` | **yes** (broke out at step 4) | accepted, right |
| r3 | `tests/test_e07_sheet.py` × 4, the same note | **yes** | blocked by LOOP-5 at 4, hidden 2/6 |
| r6 | `tests/test_e07_sheet.py`, then `tests/test_e08_cycles.py` × 4: "check if there's any existing test file for E08 cycles beyond what's shown" | **yes** | blocked at 5, hidden 2/6 |
| r4 | `tests/test_e07_sheet.py`, `run_tests` × 2, `sheet/__init__.py` × 4: "whether other test files reference precedents or cycle behavior" | no (it starts at step 4) | blocked by LOOP-5 at 7, hidden 2/6 |

**Read.** The instrument held: from step 2 every prompt's inventory line marks `tests/test_e07_sheet.py (shown above)` (D-101),
and r3 re-read it three more times with the note unchanged. r6 looped on the item's own test file, marked "(shown above)" from
step 1 in every arm. So a false "(read_file shows one)" is not what keeps the model reading: R-191's candidate is ruled out by a
run with the change. What the looping notes ask for, here and in R-067's kind A, is a search across files ("any other test
files that … reference these methods", "beyond what's shown"); no action searches file contents, and the mini-map's `used by`
names files, not lines. That is a reading of the notes, not a shown cause.

**What it does NOT say.** That the marked line harms (7 of 10 fully right against 11 of 18 in the base; ten runs); that a search
action would help (nothing was run with one); E08's loop rate (4 in 10 here, 7 in 18 before: the same within the noise).

## R-191: every read loop since VIEW-1 and edit place against failure place, read offline — 2026-10-10 · **56 loops in 552 item runs; two classes hold (R-192): E08's opening read of `tests/test_e07_sheet.py` (7 of 18 E08 runs since `pl-input`, every E08 loss), and E15's `parse_ref` shape (15 loops, the read-loop face of D-089's class); edit place against failure place separates nothing outside E15; one harness finding: the inventory line calls a file not shown that the prompt shows whole**

**Method.** No GPU, no model. `uv run python -m spikes.readloop_study --since pl-view-r1 --runs /home/user/AI/Locarness/runs/p0`
(R-193; the units are `bench.records.read_loops` and `edit_place_episodes`): 134 product-loop labels, `pl-view-r1` …
`pl-newly-reg-r1`, 552 item runs. A read loop is R-067's: three or more consecutive `read_file`/`read_part` steps with identical
arguments. An edit-place episode (R-133): one failing test red at the same raise site (the digest's `at path:line`) at two or
more consecutive checks (a `run_tests` result or LOOP-2b's), with at least one edit landed between each pair and none of them in
the site's file; a site in the test's own file (an assertion) is counted apart. Every loop's notes, the step before and after,
the ending and an unparsable edited file at its start were read in the script's output; for each class, the step prompts of a
looping and a passing run of the same item were read in the store (`steps.prompt`). Keep criterion fixed before (R-192): a class
holds with ≥ 3 episodes in ≥ 2 labels sharing a fact that was in view and not acted on, while the passing runs of the same item
at the same point lack it or act on it. E15's contract counts: `parse_ref`'s return length in each run's final `ws/sheet/refs.py`
(`ast`), and whether any recorded result shows the two-value shape broken (`too many values to unpack`, `Tuples differ: (0, 0,
False, False)`). Scripts for these counts in the session scratchpad.

| kind | loops | what the model says, what it does | endings | holds (R-192) |
|---|---|---|---|---|
| **A: opening read of a test file** (E08, E19: "add methods to `Sheet`") | 13 (+ 2 in `pl-view-r1`/`-r3` on source files, before LOOP-5) | "let me first check the existing sheet tests for conventions", the same file 3–4 times | 13 blocked (`pl-editcheck-r1` E08 broke out after 3 reads, wrote, and was blocked later) | **yes** |
| **E: `parse_ref`'s shape** (E15) | 15 | "the test expects `parse_ref('A1')` to return a 2-tuple, but we return a 4-tuple; I need to check what other tests expect"; reads `tests/test_e06_refs.py` (or `refs.py`, `sheet.py`) | 10 blocked; 5 accepted, each ending with two values for a plain reference | **yes** (D-089's class) |
| **B: about to edit, re-reads the file** | 8 | the note states the edit ("`_render` doesn't exist yet, I'll add it"), the file whole in view | 4 accepted (E16 ×4, edit at the 4th step), 4 blocked (3 in E15 runs with the shape broken, 1 E20) | count met; no loss of its own |
| **C: diagnosing a result** | 17 | 5 before the digest (clipped or noisy output, causes fixed by D-083); 5 on E13's unparsable `tokens.py` (no case since D-098); 7 single cases | 15 blocked, 1 budget, 1 accepted | no: no fact shared by 3 |
| **D: behind a pointer** | 1 (`pl-input-r3` E19) | as R-067 | blocked, files right | no |

**A, read.** Since `pl-input-r1` (mini-map and inventory on): E08 opens with a test-file read in 16 of 18 runs, 7 loop, and the 7
loops are all 7 E08 runs not fully right; the 9 that do not loop write `sheet/sheet.py` after one read (7) or two (2). E19: 0 of
18 since `pl-input-r1` (its loops ended with the mini-map, R-070). The step-2 prompts of `pl-newly-r2` (loop) and `pl-newly-r1`
(accepted) are the same up to the first note's wording (19,215 and 19,233 characters): both show `tests/test_e07_sheet.py` whole
under the current files and in the step history (`[1] … read_file tests/test_e07_sheet.py`, the text in the result), and both
end with the same inventory line, `Files in tests/ (read_file shows one): … tests/test_e07_sheet.py, tests/test_e08_cycles.py
(shown above)`: **the file just read and shown is not marked "(shown above)"**, while from step 3 the history says `-> shown
whole under Current files`. `FileView.inventory` (`locarness/fileview.py:80`) marks only the files under the show roots. The
passing run had the same line and acted (wrote `sheet.py`), so the line does not explain why this run looped and the other did
not: the cause stays open; the line is a false statement in every E08 prompt after the first read.

**E, read.** 86 E15 runs: 79 broke `parse_ref`'s two-value shape during the run, 7 kept it (2 of them right). Of the 37 that
broke it and ended fully right, every one ends returning two values for a plain reference (18 always two, 17 two or four by
input, 10 of them with a separate `parse_ref_full`/`parse_ref_abs`); of the 42 that broke it and lost, 36 still return four
values at the end. The fact in view at every E loop: the digest line `FAIL test_parse_ref … Tuples differ: (0, 0, False, False)
!= (0, 0) at tests/test_e06_refs.py:14: self.assertEqual(parse_ref("A1"), (0, 0))` (D-094's calling line), restated in the
model's own note, and after the first read the test file whole. The passing runs act on the same line by restoring the shape.
**Edit place, read:** 43 groups raised in code (431 by assertions, counted only). 14 are E15 red at `sheet/sheet.py` (`too many
values to unpack`) while every edit goes to `tokens.py`: the same shape, its other face (10 blocked, 4 accepted); the notes say
"Sheet methods unpack only 2" while the edits stay on the tokenizer. The other 29 (E09, E11, E13, E16, E06) are work order in
multi-part items: 21 of them in accepted runs, a site waiting while the model fixes another part first. R-133's question holds
only as E.

**Found, not a class.** `pl-rolenow-R2-r2` E15: the digest named the raise site `/usr/local/lib/python3.12/re/_compiler.py`
(16 lines, the only run of 8,216 failure lines with a site outside the workspace); the model's next note named that file and
read `tokens.py` three times. The site of an exception raised inside the standard library is the library's frame, not the
workspace line that called it.

**Design drafts (not ruled; D-087: the planned measure each builds or amends).**
- **A — the inventory marks every file shown above.** `FileView.inventory` appends "(shown above)" to a listed file that the
  current files section shows (after a read), not only to the show roots, so the prompt stops calling a shown file unshown.
  Amends INV-1 (D-084); planned measure: none new (checked: INV, VIEW, FEED-1, READ). Criterion, fixed before a run: offline,
  `spikes/replay_run.py` over `pl-newly-r2` E08 shows the marked line at step 2; then `bench.run --items E08` × 10 on the arm:
  at most 1 opening read loop (base since `pl-input`: 7 of 18; with p = 0.39 the chance of ≤ 1 in 10 is about 5 %) and no run
  worse than the base. About 15–20 min on the GPU.
- **E — no new mechanism.** The class is D-089's; its planned measures, CONTRACT-1 at acceptance (D-068) and MAP-9's
  edited-files source (D-092), are both built, dark, and measured on E15 without meeting their bars (0 of 3; 1 of 3, its losses
  tokenizer circles before the shape question arose). This study adds the winners' end state (two values for a plain reference
  in 37 of 37) and the loop as the place the model sits on the question. Recommendation: no draft until the owner rules whether
  D-092 is screened again with that fact in its criterion.
- **B — none.** It costs three steps and ends in the edit at LOOP-5's boundary in 4 of 8; its four losses carry E (3) or one
  E20 case.

**What it does NOT say.** Why the model re-reads (the notes state intent, not cause); that the inventory line causes kind A (the
passing run had it too; only a run with the change can say); that restoring the shape would win E15 runs (R-030: the row-absolute
`A$1` tokenizer shape is unsolved in most E15 losses as well); rates beyond these runs (temperature 0.3, one model, one profile).

## D-095 step B on the probe set × 3 + regression (`pl-newly`, R-183) — 2026-10-10 · **all four of D-080's bars met: 19/24 fully right, 0 accepted with a regression, regression 12/12, 79.7 s per item (≤ 82); the newly red line fired at 6 steps in 5 item runs (3 of them accepted); the five misses are classes on record (E08's opening reads × 2, an E19 opening read loop, E15 × 2)**

**Method.** As `pl-own2` (profile checked, `--hooks prove,minimap`, detached, one after the other), run from the worktree on
`355a22e` (D-095 steps A and B, D-094, D-098 adopted; D-099, D-100 live), 13:38–14:20; labels `pl-newly-r1..r3`,
`pl-newly-reg-r1`. `ab_report pl-editcheck pl-newly` with `pl-editcheck` linked read-only from the main checkout's `runs/` (all records there since R-186);
time per item as R-065 (all eight items accepted in both arms; the same computation gives `pl-editcheck` 72.8).

| bar (D-080, time R-065) | `pl-newly` | `pl-own2` | `pl-editcheck` |
|---|---|---|---|
| fully right (≥ 17/24) | **19/24** | 17/24 | 20/24 |
| accepted with a regression (0) | **0** | 0 | 0 |
| regression set | **12/12** | 11/12 | 12/12 |
| median s per item (≤ 82) | **79.7** | 84.1 | 72.8 |

Per item, `pl-editcheck` → `pl-newly`: E08 ✗✓✓ → ✓✗✗, E15 ✗✓✗ → ✗✗✓, E19 ✓✗✓ → ✓✓✗, the other five ✓✓✓ in both.

**Every failed run, read.** r2 E08 and r3 E08: four identical opening reads of `tests/test_e07_sheet.py` ("let me first check
the existing sheet tests"), LOOP-5 at step 4, no check ever ran (R-070 kind A; `pl-own2` the same in 2 of 3). r3 E19: opening
reads of `tests/test_e19_dependency_order.py` (three times) and the proof, LOOP-5 at step 5, no check (R-067's read loop).
r2 E15: a long tokenizer circle (`tokens.py` edited 17 times between steps 2 and 26), the line at steps 6 and 25; the budget
(28) ended it right after the fix to `refs.py`, on files hidden 10/10 without a final check (a right run ended by budget, as
`pl-rolenow` R0 r4). r1 E15: the line at step 8 (`6 newly red since the check at step 3`); from step 22 three identical
`replace` calls on `tokens.py` whose `new` equalled `old` (the note describing an `.upper()` fix), each answered by D-099's
"nothing changed … none of that is in `new`", with test runs between; LOOP-5 at step 25 on files known red (hidden 9/10).

**Read, not judged.** The line fired at 6 steps in 5 item runs: r1 E11, r2 E13, r3 E15 (all accepted), r1 E15 and r2 E15
(above). Three of the five misses ended before any test ran, where step B cannot speak. D-099 and D-100 were live in this set
too (R-134: measured again with the next change); this set meets every bar with them on.

**What it does NOT say.** That step B raised the score (19 against `pl-own2`'s 17 and `pl-editcheck`'s 20 is within three runs
per item); that the line changed what the model did beyond the notes read in the E15 × 3 entry below.

## D-095 step B on the GPU, E15 × 3 (`pl-newly-e15`, R-182) — 2026-10-10 · **2 of 3 accepted (10/10); no run blocked on right files (D-095's criterion (3)); the newly red line fired three times and was acted on twice; r3 ended in a read loop over a misread rule interplay (E06 "any other word raises" against E09's NAME tokens)**

**Method.** `bench.run --items E15 --hooks prove,minimap`, the arm with step B, run from the worktree (step B lived only on its
branch then; the records were moved to the main checkout's `runs/p0/` at the handover, R-186), bytecode cleared first; profile checked (16k, parallel 1, f16, flash on).

| run | end | steps | hidden | seconds | the newly red line |
|---|---|---|---|---|---|
| r1 | accepted | 16 | 10/10 | 109.7 | step 11: `9` and `18 newly red since the check at step 8 (edits at steps 9–11)` (the 4-tuple `parse_ref` broke callers); steps 12–14 rewrote `refs.py` and the parser; green |
| r2 | accepted | 10 | 10/10 | 76.4 | none (no check before the final one) |
| r3 | **blocked** (LOOP-5) | 18 | 9/10 | 154.1 | step 6: `1` and `2 newly red since the check at step 3` → step 7 slices the tuple (fixed); step 9: `1 newly red since the check at step 6 (edits at steps 7–9)`, E06 g4 after the whole-file rewrite of `tokens.py` |

**r3, read step by step:** the rewrite at step 9 made every non-reference word a NAME token; the line named E06 g4 ("any other
word raises", `tokenize("foo")`) as newly red. After a green main suite at step 12 only that goal stayed red; the notes of
steps 13–18 conclude that E06's rule conflicts with E09's NAME tokens and cannot both hold, though E09 makes a word a NAME only
when `(` follows; the model read `tests/test_e06_refs.py` four times identically and LOOP-5 ended the run on files known red
(the guard right). Why this instance: the interplay of two items' rules (M-11's shape), with the other rule (E09 g1) in a
goal the model did not open; the read loop is R-067's open class (the paused study's question, R-131).

**What it does NOT say:** a rate (3 runs); that the line raised the score (E15 earlier: `pl-history-e15` 2/3, `pl-own-e15` 2/5,
`pl-rolenow` R0 4/10). The probe set follows (R-183).

## D-095 step B offline: newly red failures first, two replays — 2026-10-10 · **the extension's criterion 1 met: `pl-input-r1` E15 step 8 opens its regression digest with "23 newly red since the check at step 3 (edits at steps 4–6, 8)", E06 g4 and E09 g1 among the first lines; an accepted run (`pl-own2-r1` E15) shows newly red lines only where tests had turned red**

**Method.** No GPU. `spikes/replay_run.py` (new, in the repository: step A's replay script was lost with a session
scratchpad): the run's recorded outputs in order with `ScriptedModel` through `run_bench_item`, its options rebuilt from its
`summary.json` through `bench.run.build_parser` and `bench_options` (now one function that `bench.run.main` uses too, D-088), on
commit `943dc10`; the sandbox runs the checks.

```bash
uv run python -m spikes.replay_run pl-input-r1 E15 --out /tmp/replay-e15 --runs ~/AI/Locarness/runs/p0 --grep "newly red"
```

| run | recorded end | replay end | the newly red lines |
|---|---|---|---|
| `pl-input-r1` E15 | blocked, step 12 | blocked, step 12 | step 8: acceptance `11 newly red since the check at step 3 (edits at steps 4–6, 8)` (13 → 21 failing), regression proofs `23 newly red …` (18 → 41), first lines E06 g4, g5, E09 g1, g2, g6 …, each `(newly red)` |
| `pl-own2-r1` E15 | accepted, step 22 | accepted, step 22, hidden 10/10 | none at steps 6, 13, 16 (failures only shrank); step 19: acceptance `3 newly red since the check at step 16 (edits at steps 17–19)` (`test_parse_ref` failing at 16, three E15 tests at 19), proofs `1 newly red` (all green at 16) |

**Read.** The line appears where the model's edits broke tests that passed, and nowhere else. In `pl-input-r1` E15 it would
have said at step 8 that the tokenizer edits at steps 4–8 broke 23 earlier goals; the recorded model went on to read files for
four steps (9–12) until LOOP-5 ended the run. What the model does with the line is the GPU step's question (D-095 criterion
(2): E15 × 3, then the probe set × 3 + regression), not run yet.

## R-175: REFINE-1, the request extender on E01–E20's vague requests — 2026-10-10 · **bar not met: with facts 46.0 of 114 goals recovered (57 needed), 5 contradictions (allowed 5), 37 more than without facts (15 needed); REFINE-1 stays planned; the facts carry it (46.0 against 9.0), the misses are the request's own detailed rules**

**Question (R-157, R-159):** does a fresh model call, given facts code gathered from the project, recover what a vague request
leaves out, and do the facts matter (against the same call without them)?

**Inputs.** `bench/spreadsheet/vague.toml` (approved, R-173); each item's start state (`Project.make_workspace`). **Facts, by
code:** every module's public signatures and docstring first sentences (`contracts.public_signatures`), the visible tests'
file and test names, the project spec; entries whose names or docstrings share a word with the vague request first; at most
2,000 tokens, cut, never summarised. **The call:** the local 27B (`p0`, the measurement profile), no run history,
temperature 0, thinking off, one strict JSON schema (`request` verbatim, `facts` with `source`, `readings` with the fact
numbers they rest on, `assumptions`, `questions`), `max_tokens` 2,048; `finish_reason: length` is a failure, never scored.
**Code checks:** `request` equals the input; a fact whose source file does not exist, or whose backticked names do not
appear in it, is moved to the assumptions. **Arms:** with facts; without facts (the same call and schema, an empty fact sheet).

**Scoring:** the 114 proof goals (`bench/spreadsheet/proofs/E*.py`, each goal's docstring quotes the request) are the stated
requirements. Per arm and goal: *recovered*, *partly* or *missing* in the answer's facts, readings and assumptions;
*contradictions* (a statement against a goal); *inventions* (a requirement no goal states). Claude scores with the quoted
line as evidence; the owner spot-checks 20 goals.

**The bar, fixed before the code** (R-176): the extender earns the probe-set A/B (vague alone, vague plus the extender, the
reference request) if the with-facts arm recovers **at least 57 of 114** goals (recovered + ½ partly), **contradicts at most
5**, and recovers **at least 15 more** than the without-facts arm. Otherwise REFINE-1 stays planned, the reading recorded.

**What it cannot say:** one call per item and arm (temperature 0, but no rate); the scorer is Claude (hence the owner's spot
check); the benchmark's requests were written by us, so "recovered" means recovering our own wording's content.

**Run** (`spikes.refine_probe run --label refine-r1` at `84c2962`, after a PC restart: LM Studio restarted, `p0` loaded, flags
read from the process, thinking off answering plainly; 40 calls in about 6.5 minutes): 38 answers ended `stop`; **E14 and E15
with facts ended `length`** at 2,048 tokens: long, substantive answers cut short (7,342 and 7,228 chars), not loops; a
failure under the bar, every goal of theirs scored missing. Code's check moved 4 facts to the assumptions (E06 1, E16 1,
E19 2, one of them a test file that does not exist, `tests/test_e11_dependency_order.py`).

**Scores** (`docs/trial/REFINE_SCORES.toml`: every goal marked in both arms, evidence for every recovered or partly mark of
the with-facts arm; `spikes.refine_probe score`):

| arm | recovered (r + ½ p) of 114 | contradictions | inventions |
|---|---|---|---|
| with facts | **46.0** | **5** | 8 |
| without facts | **9.0** | 2 | 14 |

- **Verdict:** criterion 1 not met (46.0 < 57); contradictions at the limit (5); the lead over no facts met (+37.0 ≥ 15):
  **REFINE-1 stays planned** (R-176). Without the two cut-off items the rate is 46.0 of 104 (44 %), still below half.
- **Read, not judged:** the facts carry the extender: five times the goals without them, and the no-facts answers invent
  more (UI menus, file dialogs, `Cell` classes, element-wise ranges) because they do not know what the project is. What the
  with-facts answers recover is the structure: which module, which method, which existing mechanism (`resolve`, `format_value`,
  `apply_function`, the redo stack). What they miss is the request's own detailed rules: exact error codes (`#CYCLE!`,
  `#VALUE!`), edge cases (empty input, a cell that held nothing, an unterminated string), precedence and associativity details,
  case rules. A vague request does not contain them and the code does not either; several surface as the answers' questions
  (E06: case and column letters; E12: the condition's errors and the arity; E13: the precedence of `&`), which the bar did
  not count. **The contradictions** are confident guesses against a stated rule: trailing zeros kept (E05), the raw input
  exported instead of the computed value (E10), booleans for comparisons (E11), a wrong arity "raises" (E12), dependents
  "directly or transitively" (E19).
- **Spot check:** 20 of the 228 marks drawn for the owner (`docs/trial/REFINE_SPOTCHECK.md`, `random.Random(175)`); skipped
  by the owner (R-178): **the scores are Claude's alone**, with the evidence in the scores file.


## R-172: the coding-functions trial closed — 2026-10-10 · **once-per-session delivery (live today) puts no preventing rule within 20 calls of any recorded miss; at the moment, place routing catches the file-shaped misses and function routing the command-shaped ones, one axis per rule covers 5 of 6 at about 78 rule mentions per 100 calls; no bar cleared on 6 located misses; nothing live changes**

Closed by the owner (R-172) after three measurements, entries R-161, R-166 and R-169 below. What carries forward: the units
(`locarness/activity.py`, `routing.py`, `routetrial.py`, `spikes/rule_routing_replay.py`, TRIAL-1..7) and the ground truth
(`docs/RULE_MISSES.toml`, 7 of 30 located; `docs/trial/RULE_SAMPLE.md` and `RULE_LABELS.toml`, unlabelled, R-165). The
owner's question (R-142) is answered in part: the domains do mix two kinds of rule (file-shaped and activity-shaped), and the
larger finding is about delivery, not routing: a rule pushed once per session is not in front of the session when it is needed.

## R-169: one axis per rule, at the moment — 2026-10-10 · **no difference shown under the bar: the split covers 5 of 6 misses (the most of any router) at 78.5 rule mentions per 100 calls, 0.8 above the 77.6 allowed; the noise is mostly the read (34 %) and collaborate (28 %) functions' rules**

**Why:** at the moment (entry R-166 below) the two routers covered different misses, function routing the command-shaped
ones, place routing the file-shaped one: the owner's "two systems mixed" (R-142) as a measurable split.

**Units.** Each rule gets one axis (`docs/FUNCTIONS.toml` `place_rules`, R-170): STRUCTURE, MODEL-SEES, N10, PLAN-FIRST, N8,
TRIANGLE, CLASS by place; the other 21 by function. A `Restricted` router keeps only its axis's rules from the place or the
function router; a `Union` router joins the two restricted ones; delivery `AtMoment(10)`. Same events, the same 7 located
misses (6 counted), presence within 10 calls, noise as rule mentions per 100 calls, loaded rules left out.

**The bar, fixed before the code** (R-171):
1. **split better** if it covers at least 4 of 6 misses with fewer than 77.6 rule mentions per 100 calls (function × moment10's);
2. **split worse** if it covers fewer than 4 of 6 with more than 23.1 (place × moment10's);
3. otherwise **no difference shown**.
4. Read, not judged: which axis covers which miss; K = 5 and K = 20.

**What it cannot say:** as entry R-166: 6 misses, presence is not prevention; the axis list is a judgement (R-170).

**Result** (`spikes.rule_routing_replay` at `af6eb93`, 3,022 events; code committed before the replay, the bar before the code):

| combination | present at K = 5 / 10 / 20 | which (K = 10) | mentions per 100 calls |
|---|---|---|---|
| place × moment10 | 1/6 · 2/6 · 3/6 | M-12, M-27 | 23.2 |
| function × moment10 | 2/6 · 4/6 · 4/6 | M-03, M-07, M-12, M-16 | 77.6 |
| **split × moment10** | 2/6 · **5/6** · 5/6 | M-03, M-07, M-12, M-16, M-27 | **78.5** |
| split × moment5 / moment20 (K = window) | 5/6 at 5 · 4/6 at 20 | | 116.9 / 50.4 |
| split × once | 0/6 at every K | | 7.0 |

- **Verdict:** bar 1 needs ≥ 4 of 6 (met: 5) and fewer than 77.6 mentions (not met: 78.5); bar 2 not met: **no difference
  shown**.
- **Read, not judged:** the split covers each axis's misses at once (function's three command-shaped ones plus M-12, place's
  M-27); M-18 stays uncovered. Its mentions by rule (loaded rules left out, 2,371 in all): N4 278, N3 265, N2 264 (the read
  function: 34 %, because nearly every shell command matches `cat`, `grep` or `sed`), N12 199, N5, N13, N14 159 each (with
  N12 the collaborate function: 28 %), N9 and N15 155 each, RUNS 130, N8 129, N10 94, the rest under 65.
- **Not done, on purpose:** quieting the read or collaborate function now would be tuning against these 6 misses after
  seeing them (the whack-a-mole the research rules warn about); any such change is a new measurement with its own bar.


## R-166: the coding-functions trial at the moment — 2026-10-10 · **no difference shown under the bar: function × moment covers 4 of 6 misses against place × moment's 2, but at 77.6 rule mentions per 100 calls against 23.1 (allowed: twice); the two axes cover different misses (function the run-handling commands, place the file edits); once-per-session delivery covers none at the moment**

**Why:** the first replay (entry R-161 below) saturated: every preventing rule had been surfaced 25–384 calls before its miss,
and the miss happened anyway. This measurement asks whether a rule is in front of the session **at** the moment.

**Units.** Routing and delivery are separate. A router says which rules apply to a call, without state: *place*, the rules
pushed for the domains the call touches (`PUSH_MIN`, top 5, as the live guard); *function*, the rules of the coding functions
the call is (`docs/FUNCTIONS.toml`). A delivery says when an applicable rule is surfaced: `SessionOnce` (today's: a rule's
first application in a session; at rule level the first replay's traces) and `AtMoment(K)` (surfaced unless the same rule was
surfaced in the session's last K calls). Four combinations: place × once, function × once, place × moment, function × moment.

**Measures.** *Presence at a miss:* one of the miss's rules surfaced at the miss's call or within the K calls before it, K = 10
(calls = the session's events, owner messages included). The 7 located misses of `docs/RULE_MISSES.toml`, rules always loaded
through CLAUDE.md left out (6 counted). *Noise:* rule lines per 100 calls, loaded rules left out.

**The bar, fixed before the code** (comparing the two moment deliveries):
1. **function × moment better** if it covers at least 2 more misses than place × moment, at no more than twice its rule lines
   per 100 calls;
2. **place × moment better** if it covers at least 2 more misses than function × moment, at no more lines per 100 calls;
3. otherwise **no difference shown**.
4. Reported, not judged: moment against once-per-session delivery for each router; K = 5 and K = 20.

**What it cannot say:** 6 misses is a small number, 4 of them about run handling (RUNS); a rule present at a miss does not
prove the miss would have been avoided (a replay cannot show changed behaviour).

**Result** (`uv run python -m spikes.rule_routing_replay` at `3c87de8`, 3,007 events, 24 sessions; code committed before the
replay, the bar before the code):

| combination | present at the miss, K = 5 / 10 / 20 | which (K = 10) | rule mentions per 100 calls |
|---|---|---|---|
| place × once | 0/6 · 0/6 · 0/6 | – | 2.5 |
| function × once | 0/6 · 0/6 · 0/6 | – | 7.0 |
| place × moment10 | 1/6 · **2/6** · 3/6 | M-12, M-27 | **23.1** |
| function × moment10 | 2/6 · **4/6** · 4/6 | M-03, M-07, M-12, M-16 | **77.6** |
| place × moment5 / moment20 (K = window) | 3/6 at 5 · 3/6 at 20 | | 32.5 / 16.0 |
| function × moment5 / moment20 (K = window) | 4/6 at 5 · 3/6 at 20 | | 114.1 / 49.7 |

- **Verdict (bar 1–3):** function × moment covers 2 more misses (bar 1's margin met) at 3.4 times place × moment's mentions
  (bar 1 allows 2): not met; bar 2 not met: **no difference shown**.
- **Read, not judged:** once-per-session delivery puts no preventing rule within 20 calls of any miss, for either router; at
  the moment, the two axes cover **different** misses: function routing the run-handling commands (M-03 `pkill`, M-07 the
  commit on red, M-16 the newest-file monitor), place routing the file edits (M-27 INV-1 in `fileview.py`); M-12 both; their
  union at K = 10 is 5 of 6. M-18 (a `pgrep` watcher) reaches neither at K = 10: `pgrep` is in no function's commands
  (operate names `lms`, `docker`, `nvidia-smi`, `llama-server`), and its file touch came 384 calls earlier.
- **Counting note:** a "mention" is one rule surfaced at one call; the live hook would print the rules of one call on one line,
  so lines would be fewer than mentions for both routers alike.

## R-161: the coding-functions trial, rule routing by place against by function — 2026-10-10 · **function routing not better under this bar (R-165): recall 6/6 both, 8.79 rule lines per session against 3.12; criterion 3 skipped for now; the recall measure saturates (every preventing rule was surfaced 25–384 calls before its miss), so a measurement at the moment follows (R-166)**

**Question (owner, R-142):** do the coding rules of `docs/RULES.md` reach the session better routed by what it is doing (the
functions of `docs/FUNCTIONS.toml`, R-154) than by where it works (the domains of `docs/DOMAINS.toml`, today's push)? Scope:
the rule push only; domains keep deciding which decisions govern a file (R-147). Offline, no GPU (R-148).

**Routers.** `PlaceRouter` is today's logic, moved unchanged out of `tools/decision_guard.py` (R-162): on the first Read or
Edit of a file in a domain per session, the non-global rules weighing at least `PUSH_MIN` (0.15) there, top 5.
`FunctionRouter`: on a session's first activity of a function, that function's rules from `FUNCTIONS.toml`. Each surfaces a
rule at most once per session. RULE_MOMENTS.md's families fire in both worlds and belong to neither router; they are reported
as a third column for context only.

**Events.** The 24 transcripts under `~/.claude/projects/*Locarness*/` (2026-10-04 to 2026-10-10), tool calls deduplicated by
their id (resumed sessions copy their prefix), a session = one `sessionId`, in time order.

**The bar, fixed before the replay** (all three must hold for "function routing is better"):
1. **Recall on recorded misses** (`docs/RULE_MISSES.toml`, confirmed R-164): a miss counts only once located (its session and
   tool call, read by hand). A router *hits* a located miss when one of the miss's rules was surfaced in that session at or
   before that tool call. **Primary count:** rules always loaded through CLAUDE.md (`FUNCTIONS.toml` `loaded`) are left out,
   and a miss whose rules are all loaded is left out of both counts. Function routing must hit **strictly more** located
   misses than place routing. Also reported: the count with loaded rules treated as surfaced everywhere.
2. **Noise:** the mean number of rule lines surfaced per session, function routing ≤ place routing (primary count, loaded
   rules left out).
3. **The owner's sample:** 40 tool calls drawn uniformly from the deduplicated events with `random.Random(161)`, shown with
   their context and labelled by the owner with the rules that apply, blind to both routers. A router's set for a call is
   the rules it surfaced in that session at or before the call; scored as F1 against the labels; function routing's F1
   ≥ place routing's.

**Verdicts:** all three hold: "function routing better"; criterion 1 or 3 reversed (fewer hits, or lower F1): "place routing
better"; anything else: "no difference shown". The verdict goes to the owner; nothing live changes without his ruling.

**Result so far (2026-10-10; criterion 3 waits for the owner's labels):** `uv run python -m spikes.rule_routing_replay` over
2,991 events in 24 sessions; 7 of 30 misses located by hand (`--find`, then `--show`; the rest had no call whose input and
result match the record exactly), 6 counted (M-28's only rule, STEPWISE, is loaded).

| | place | function |
|---|---|---|
| 1. recall, primary | 6/6 | 6/6 |
| recall, loaded rules everywhere | 7/7 | 7/7 |
| 2. rule lines per session (loaded left out) | 3.12 | 8.79 |
| 3. sample F1 | waits for labels | waits for labels |

Criterion 1 is not met (equal, not strictly more) and criterion 2 is not met (function routing surfaces 2.8 times as many
rules per session): **function routing cannot be "better" under this bar**; "place routing better" or "no difference shown"
hangs on criterion 3. **The instrument's blind spot, measured:** in every located case both routers had surfaced the
preventing rule 25 to 384 calls before the miss (M-03: RUNS 25 / 93 calls before; M-07: N3 132 / 156; M-12: N10 216 / 362;
M-16: RUNS 28 / 96; M-18: RUNS 384 / 353; M-27: N8 64 / 41), and the miss happened anyway. "Surfaced earlier in the session"
saturates; it cannot separate the two schemes, and it shows that a once-per-session push did not prevent these misses.

**What it cannot say:** 11 of the 28 rules name no recorded miss (criterion 1 is blind to them; only the sample sees them);
the sessions before 2026-10-08 had no routing live, so the replay says what each router *would* have surfaced, not what the
session did with it.

## R-152: ROLE-1 on today's arm, R0 against R2, `pl-rolenow` — 2026-10-10 · **no effect shown at 10 runs: E15 fully right R2 6/10, R0 4/10 (claim needed a gap of 6); no harm on E06 (R2 5/5, R0 4/5); R2 reads more (58 against 36 reads on E15) and is slower on E15 (median 161 s against 129 s); the failed runs fall in the classes already on record, in both arms**

**Set (R-152):** `bench.run --model p0 --hooks prove,minimap --role R0|R2`, the arm's defaults (D-094, D-095 A, D-098 adopted;
D-099, D-100 live), the measurement profile (R-052, checked: `--ctx-size 16384 --parallel 1 --cache-type-k f16 --cache-type-v f16
--flash-attn on`). Rounds 1–5: `--items E06,E15`; rounds 6–10: `--items E15`; in each round R0 then R2
(`pl-rolenow-R0-r<n>`, `pl-rolenow-R2-r<n>`). Run from `/home/user/AI/Locarness` at `f5a8d80` (the code is identical to the
worktree's; only docs differ). Estimate ~45–55 min (E15 52–178 s, E06 ~60 s per run on this arm).

**Claim rules, fixed before the runs** (a run is *fully right* when accepted, every hidden test passes, and no regression):
1. **E15, all ten rounds (R-152's (b)):** R2 has an effect if its fully-right count exceeds R0's by **6 or more** of 10
   (8 vs 2: Fisher p ≈ 0.02); harm if R0's exceeds R2's by 6 or more; otherwise "no effect shown at 10 runs".
2. **E06 and E15's first five rounds (R-146's design, (c)):** descriptive only, no claim: E06 is 7 of 9 fully right with R0 on
   this arm, so a gain cannot show; R2 harms E06 if its fully-right count is 3 or more below R0's of 5.
3. **Read, not claimed:** per E06 run, mechanism A (the evaluator's recursion passes `resolve`; `-C3` with an empty cell) and B
   (`tokenize("A0")` raises); per run, `read_file` steps on files shown whole (R2's second habit); time per item (R-065).
4. **Before any finding:** the step-1 prompt of one R2 run shows R2's opening (PROMPT-CHANGE-MEASURED); every non-accepted
   run is read step by step (VERDICT-READING).

**Checked before the result:** R2's step-1 prompt (`pl-rolenow-R2-r1` E06) opens with R2's three lines; the launch flags as
above. All 30 runs completed (11:18–12:17).

| item | R0 fully right | R2 fully right | reads (sum) | median seconds |
|---|---|---|---|---|
| E06 × 5 | 4/5 (r5 hidden 8/9) | 5/5 | 0 · 2 | 59.8 · 55.4 |
| E15 × 10 | **4/10** | **6/10** | 36 · 58 | 128.7 · 161.3 |
| E15 rounds 1–5 only ((c)'s design) | 1/5 | 1/5 | | |

**Claim 1 (E15, 10 runs):** gap 2 of 10, needed 6: **no effect shown at 10 runs**; no harm. **Claim 2:** E06 no harm.

**Every failed E15 run, from its recorded steps** (which guard ended it and on what; *why* this instance and not the
passing ones is the open question of the paused read-loop and edit-place study, R-131, R-133, so it stays open here):

| class | R0 | R2 |
|---|---|---|
| tokenizer edit circle: repeated `replace` on `sheet/tokens.py`, ended by LOOP-4 or LOOP-5 | r1 (11 edits), r5, r8 | r1, r3, r5 |
| read loop: identical reads, LOOP-5 | r2 (`sheet.py`, the E06 test) | r2 (`tokens.py` × 4) |
| edit circle on `sheet/sheet.py` while the failing test raises in parsing (`parse("A$1")`): R-133's "edit here, fail there" | r9 (9 identical edits) | – |
| budget: step 28 of 28 was a fully green `run_tests` (54 tests, 4 proofs, 77 regression proofs), `done` never sent; hidden 10/10 | r4 | – |

- **The habits are visible in behaviour, not in the result:** R2 read files 58 times against 36 on E15 and took a quarter
  longer per item; its failures are the same classes as R0's in the same numbers (3 circles, 1 read loop each).
- **Not a cause, an observation:** across both arms E15 was fully right in 2 of 10 runs of rounds 1–5 (E06 ran first in the
  same `bench.run`) and 8 of 10 of rounds 6–10 (E15 alone); Fisher p ≈ 0.02, found after the fact; each item gets a fresh
  workspace (`bench/runner.py`, `make_workspace`), so no carry-over is known.
- **A budget ending on a green state** (R0 r4) is a harness reading: the run was right and ran out at the step its tests
  passed (BUDGET-1's 20 + 2 per goal).


## R-146: ROLE-1 re-read offline, E06's 20 role runs — 2026-10-10 · **the role line does not decide E06; two mechanisms do, both visible in the edits: the evaluator edit's span (covers the recursive calls: resolver right 8 of 8; signature and new branch only: wrong 11 of 11) and reuse (tokenizer calls `parse_ref`: `A0` rejected 10 of 10; own regex: accepted 8 of 10); R2's "0 of 5" is three runs that missed only the tokenizer detail**

**Why re-read (R-141):** the owner found R2's 0 of 5 (R0 1 of 5) suspicious. **Method:** no GPU. All 20 runs of D-055 (a)
(`runs/p0/pl-role{R0..R3}-r{1..5}`, E06; all accepted, 2026-10-05, the loop before VIEW-1, PROVE-1, MAP-9 and the digest): the
hidden E06 tests rerun on each run's scored files (`E06-work/score`) in the sandbox image with no network; each run's actions
from the `steps` table; the evaluator edits' `old`/`new` text; the model's notes on the tokenizer and evaluator edits; the
final `sheet/tokens.py` for a `parse_ref` call; `tokenize("A0")` and four resolver cases run on each.

| variant | hidden 9/9 | hidden passed | resolver right (hidden) | evaluator edit covers the recursion | tokenizer reuses `parse_ref` | `A0` rejected |
|---|---|---|---|---|---|---|
| R0 | 1/5 | 34/45 | 1/5 (r2 half: `BinOp` passes `resolve`, `Neg` not) | 1/5 (+ r2 half) | 2/5 | 3/5 |
| R1 | 1/5 | 34/45 | 1/5 | 1/5 | 3/5 | 3/5 |
| R2 | 0/5 | 38/45 | 3/5 | 3/5 | 1/5 | 2/5 |
| R3 | 2/5 | 39/45 | 3/5 | 3/5 | 4/5 | 4/5 |

- **Mechanism A, the edit span:** every failing evaluator returns `#REF!` with a resolver because `evaluate(node.left)`,
  `evaluate(node.right)`, `evaluate(node.operand)` keep no `resolve`. The model's edit (`replace`) covered the signature and a
  new `Ref` branch only; the recursive calls lay outside its `old`. Every edit whose span held them (a `write_file`, or a
  `replace` whose `old` contained the recursion) passed `resolve` in all of them: 8 of 8. The notes do not show the choice:
  R2 r3 and r4 never mention passing `resolve` on and did it; R0 r5's note does. R2's first habit ("every caller keeps
  working") names this class; R2 3/5 against R0 1/5, but R3 (no role at all) also 3/5.
- **Mechanism B, reuse:** the task states that a word which is not a cell reference raises, and that `A0` is not one. A
  tokenizer calling `parse_ref` rejected `A0` in 10 of 10 runs; one with its own pattern `[A-Za-z]{1,3}\d+` accepted it in 8 of 10
  (two own patterns checked the row: R0 r4, R2 r2). `refs.py` was written first in all 20 runs, so reuse was always possible.
- **R2's 0 of 5:** r3, r4, r5 had the resolver right and failed only the tokenizer (own pattern); r1, r2 the reverse. That every
  R2 run has exactly one of the two is striking (p ≈ 0.04 if independent) but post hoc across four variants. 0 vs 1 of 5 has
  Fisher p = 1.0. R2's second habit ("read before you change") did change behaviour: 5 `read_file` steps in r3 and r5, 0 in all
  15 other runs, on files already shown whole; it added steps and time (r3 88.7 s), nothing else.
- **Correction to the D-055 (a) table below:** "resolver right" R0 2/5 counted r2, whose `Neg` path drops `resolve`; by the
  hidden test it is 1/5.
- **Today's arm:** E06 is 7 of 9 fully right with R0 (`pl-editcheck`, `pl-own`, `pl-own2`), so E06 no longer separates role
  lines. Mechanism A still occurs: `pl-own-r2` E06's hidden miss is `-C3` with an empty cell (the `Neg` path), and E06's proof
  checks the resolver only through `BinOp` (`C4*A2`, `bench/spreadsheet/proofs/E06.py` g6) and the tokenizer only with `"foo"`
  (g4). Both classes are facts code can see in an edit (a parameter added to a function whose own calls do not pass it; a
  validation pattern beside an existing validator), CONTRACT-1's territory (D-068, dark), not a role line's.

**What this does NOT say:** that role lines have no effect (n = 5; on a loop that no longer exists); that R3 is better (2 of 5
against 1 of 5). **Shortcut:** the probes ran from the session scratchpad, not a repository script; to reproduce one run:

```bash
cp -r runs/p0/pl-roleR2-r3/E06-work/score /tmp/r2r3
docker run --rm --network none --entrypoint sh -v /tmp/r2r3:/w -w /w locarness/sandbox:1 -c "python3 -m unittest tests_hidden.test_e06_refs_hidden -v"
```

## D-099 + D-100 (facts only) on the probe set again, `pl-own2` — 2026-10-10 · **two of D-080's bars missed (regression 11/12: E20 blocked; time 84.1 s per item against 82), two met (17/24 fully right, 0 accepted with a regression); not adopted (R-127); none of the eight failed runs had a NOOP answer; four episodes, all in accepted runs, all broken at the next edit, one single resend**

**Method.** As `pl-own` (R-052 profile checked, `--hooks prove,minimap`, detached, one after the other), `main` at `5b47b5c`
(D-100 amended to facts only, R-128); labels `pl-own2-r1..r3`, `pl-own2-reg-r1`. Report by `ab_report pl-editcheck pl-own2`;
time per item as R-065 (all eight items accepted in both arms); every failed run read step by step; the episodes by
`spikes/noop_study.py --since pl-own2-r1`.

| bar (D-080, time R-065) | `pl-own2` | `pl-own` | `pl-editcheck` |
|---|---|---|---|
| fully right (≥ 17/24) | 17/24 | 19/24 | 20/24 |
| accepted with a regression (0) | 0 | 0 | 0 |
| regression set | **11/12** (E20 blocked) | 12/12 | 12/12 |
| median s per item (≤ 82) | **84.1** | 88.5 | 72.8 |

**The NOOP answers.** Four episodes (r1 E15 twice, r2 E11, r3 E16), all in accepted runs, each broken by the next landed edit;
one exact resend (r1 E15 step 8). D-100's answer three times, D-099's once. The answer did not appear in any failed run.

**Every failed run, read.** r1 E06: LOOP-4 after `refs.py`'s pattern was edited back twice to the state after step 6 while the
failure (`unexpected name 'A'`) is raised in the tokenizer. r1 E19 (hidden 10/10): a cut-off step, then eight `read_part`s of
`recalc_order` without an edit; LOOP-5. r2 E08 and r3 E08: four identical opening reads of `tests/test_e07_sheet.py` (R-070
kind A; `pl-own` r2 E08 the same: 3 of 6 E08 runs today). r2 E13: D-098 refused step 2's unparseable line; step 5's `replace`
left a mangled pattern ("'ate' slipped in"); steps 6–9 sent a `replace` whose `old` no longer exists, answered "`old` occurs 0
times" four times, never re-read; LOOP-5 (the failed-replace gap the handover's §4 names). r2 E15: reads of
`tests/test_e06_refs.py` after `parse_ref` returned four values; LOOP-5. r3 E15: LOOP-4 on `tokens.py`'s patterns, never the
`tokenize` loop (R-133's second question). reg E20: four `read_part`s of `_format_csv`, each answered "has no function … named
'_format_csv'"; LOOP-5.

**What it does NOT say.** That D-099/D-100 lowered the score: they did not fire in any failed run, and the only code change
against `pl-own` was D-100's wording (NOOP steps only); 20, 19, 17 across three probe sets of the same arm family is within what
three runs per item can show. That they raised it either.

## R-126: D-100's match against the notes, and that large game codebase's derived reads — 2026-10-10 · **text overlap does not tell a re-send from a new change: of 53 overlap matches, 20 carry a note different from the earlier edit's (5 of 8 "inside a `replace`", 1 of 1 "inside a whole-file write", 10 of 36 exact); a large game codebase answers the same kind of question with a derived read whose band decides which facts the prompt may state**

**Method.** No GPU. Every "nothing changed" episode since `pl-view-r1` (60): the first no-op against the run's last landed edit of
that file (as `spikes/noop_study.py::_after_own_edit`), split by how the texts overlap and by the two notes: the same first 80
characters, similar (word overlap ≥ 0.5), or different. A one-off query in the session; the counts below are its output.

| overlap | same note | similar | different |
|---|---|---|---|
| equal | 19 | 7 | 10 |
| the no-op contains what was written | 1 | 3 | 4 |
| inside a `replace`'s `new` | 3 | 0 | 5 |
| inside a whole-file `write_file` | 0 | 0 | 1 (`pl-own-r2` E09) |

The "different note" cases include new changes on text an earlier, larger edit wrote: `pl-map3-r2` E09 step 12 and `pl-input-r2`
E09 step 11 ("the parser fails on empty calls like SUM()" after a `replace` that added NAME parsing), the same situation as
`pl-own-r2` E09, where D-100's "that change is already in the file" ended the run. Word overlap is no clean signal either:
`pl-editcheck-r2` E19 is "similar" (0.57) while its note asks for the opposite change ((row, col) against (col, row)).

**That large game codebase's axis and lens system, read for R-126** (`/home/user/AI/GameProjectFolder`, graphify then source; nothing changed
there). `game_codebase/core/score_model.py`: a **derived read** (`DerivedRead`: concept, value, directive, trace) is computed by code
from counted state and traits, banded, and rendered as a literal sentence per band; the number never reaches the prompt
(D-374 there). A legend (`DERIVED_CONCEPTS`) lists every concept with its derivation, whether it is built, and the trace code
it stamps when it changes a turn (the half Locarness plans as STAMP-1). The example the owner named, `familiarity`: earlier
meetings (counted) and warmth ((empathy + curiosity) / 2) give `just_met` / `seen_once` / `acquainted`; the `just_met` line
limits what the model may claim ("you know only what they have told you just now … claim nothing beyond that"). Its design
note (`docs/PERSONA_AXIS_LENS_DESIGN.md` §1–2): a card says what is always true, a read says what is true now and renders only
then. Locarness has the trace half planned (STAMP-1) and no read registry: its state lines (LOOP-1/2/4/5 notices, GREEN-1,
D-098's findings, the NOOP answers, the digest) are single fixed sentences in code.

**What it does NOT say.** Which answer helps: a replay ends where the recording ends. How the note bands would be judged by
code without a threshold that is itself a guess.

## D-099 + D-100 on the probe set, `--hooks prove,minimap` × 3 + regression — 2026-10-10 · **three of D-080's four bars met (19/24 fully right, 0 accepted with a regression, regression 12/12); time missed (88.5 s per item against 82; `pl-editcheck` 72.8); no exact resend in 9 episodes; one D-100 answer was wrong and ended a run (r2 E09: "already in the file" after a whole-file write)**

**Method.** After a PC restart: `lms server start`, `lms load qwen3.8-27b -c 16384 --parallel 1 --gpu max --identifier p0 -y`,
launch flags read from the process (16384, f16 K/V, flash attention on, parallel 1), the sandbox run with the harness's
options. `uv run python -m bench.run --model p0 --label pl-own-r1 --set probe --hooks prove,minimap` (r2, r3), then
`--label pl-own-reg-r1 --set regression` with the same hooks, one after the other by a detached script, `main` at `e337f19`
(D-099, D-100 live), config identical to `pl-editcheck`'s. Report: `uv run python -m spikes.p0.ab_report pl-editcheck pl-own
E06,…,E19`; time per item as R-065; the episodes by `spikes/noop_study.py --since pl-own-r1`; every run not fully right read
step by step; r2 E06's workspace rescored to name its hidden miss.

| bar (D-080, time R-065) | `pl-own` | `pl-editcheck` |
|---|---|---|
| fully right (≥ 17/24) | 19/24 | 20/24 |
| accepted with a regression (0) | 0 | 0 |
| regression set | 12/12 | 12/12 |
| median s per item, items both accepted (≤ 82) | **88.5** (missed) | 72.8 |

Per item (pl-editcheck → pl-own, median s of accepted runs): E06 67.7 → 61.4, E08 61.9 → 29.8, E09 67.7 → 89.8, E11 51.8 → 54.3,
E13 131.2 → 137.5, E15 152.6 → 87.2, E16 93.2 → 102.8, E19 78.0 → 116.5. The NOOP answers fired in 8 of 36 runs (10 times:
OWN 9, REPLACE 1), never in E19 or in `pl-own-r1` E09; the two largest rises (E19, E09) are not carried by them.

**Every run not fully right, read.** r1 E15 (blocked, 9/10, 3 regressions): D-100 answered step 6 correctly (step 5 had
written the text), step 7 went on with a working edit; LOOP-5 ended the run on reads of `sheet/refs.py` and
`tests/test_e06_refs.py` (steps 10–14) while `parse_ref` returned four values its callers did not take: the open read-loop
class (R-067). r1 E16 (blocked, hidden 9/9): D-099 answered step 13; the visible tests passed, two proofs failed (`expected
RPAREN but found :` copying `SUM(A1:B2)`); steps 14–18 alternated `run_tests` and reads of `sheet/sheet.py` until LOOP-5;
cause open. r2 E06 (accepted, 8/9): the hidden `test_resolver` expects `evaluate(parse("-C3"), lambda c, r: None)` to be 0 and
got `#REF!`; no proof covers it; no NOOP answer in the run. r2 E08 (blocked, 2/6): four identical reads of
`tests/test_e07_sheet.py` at steps 1–4 (the opening-read kind A of R-070); no NOOP answer. **r2 E09 (blocked, 10/11): D-100's
answer was wrong.** Step 3 wrote `sheet/parser.py` whole; step 6 sent a `replace` with `old` = `new` (412 chars of `_call`), note
"The parser fails on empty argument lists like SUM() … I'll fix _call"; D-100 matched it as a re-send (the text is inside what
step 3 wrote) and answered "this is the text step 3 wrote (its note: "Extend the parser to handle NAME tokens …"); that change
is already in the file"; step 7's note: "The parser's _call method already handles empty argument lists correctly … The test
failures may be stale"; three identical `run_tests` followed and LOOP-5 ended the run.

**The match measured.** Over every episode since VIEW-1 (60): the no-op's text equals what the run's last landed edit of the
file wrote in 36; contains it in 8; lies inside a `replace`'s `new` in 8; lies inside a whole-file `write_file`'s content in 1
(this r2 E09); other text 9 (`spikes/noop_study.py` reading, a one-off split in the session). Inside a whole file, any `old`
from that file "matches": the rule does not tell a re-send from a new edit there.

**What it does NOT say.** A rate (three runs per item). That the time miss comes from D-099 or D-100: they did not fire in
the runs that moved most. That D-100 raised the score: 19 against 20.

## D-100 on the GPU, E15 × 5 — 2026-10-09 · **D-100's four bars met: both episodes (r3) broke at the next edit, no resend, no LOOP-5 block inside one; 2 of 5 accepted (10/10); the three blocked runs had no no-op at all: two read loops (LOOP-5) and a circle (LOOP-4), classes D-100 does not touch**

**Method.** `uv run python -m bench.run --model p0 --label pl-own-e15-r1 --items E15 --hooks prove,minimap` (r2…r5), one after
the other by a detached script, `main` at `dd1d7b2` (D-100 built), the measurement profile (R-052, checked before the start).
Every step of r1, r4, r5 read with its note and result; the episodes by `spikes/noop_study.py --since pl-own-e15-r1`.

| run | end | hidden | regr | steps | s | NOOP codes |
|---|---|---|---|---|---|---|
| `pl-own-e15-r1` | blocked (LOOP-5, 4 reads of `sheet/tokens.py`) | 7/10 | 23 | 9 | 63.0 | none |
| `pl-own-e15-r2` | accepted | 10/10 | 0 | 18 | 137.4 | none |
| `pl-own-e15-r3` | accepted | 10/10 | 0 | 22 | 175.2 | OWN 2 |
| `pl-own-e15-r4` | blocked (LOOP-4, second circle at step 10) | 7/10 | 33 | 10 | 73.0 | none |
| `pl-own-e15-r5` | blocked (LOOP-5, 4 reads of `tests/test_e06_refs.py`) | 7/10 | 32 | 12 | 78.2 | none |

Bars (D-100, fixed before the build): no exact resend after the D-100 answer **met** (r3 step 5: two reads, then a working
`replace` at step 8; step 18: a working `replace` at step 19); no LOOP-5 block inside an episode **met**; no accepted run
with a regression **met**; E15 time (median of the 5) 78.2 s against 160.6 s **met**, but carried by the three early blocks.
The regressions of the blocked runs are the half-done change they stopped in: `parse_ref` already returned a 4-tuple while
`Sheet` and E06's tests still took two values.

**The three blocked runs, read step by step.** r1: steps 6–9 read `sheet/tokens.py` four times with notes about
`_REF.match` matching a prefix of `$AAAA1` (no edit, no test; the file whole in view); LOOP-5 ended the run. r5: steps 9–12
read `tests/test_e06_refs.py` four times ("parse_ref returns a 4-tuple but test_e06 expects a 2-tuple … I need to check
what the tests expect"); LOOP-5 ended it. r4: steps 8–10 added `_REF_WORD`, removed it, added it again; LOOP-4 ended it on
the second circle. Why the model reads instead of editing is the open read-loop question (R-067, R-070); not D-100's class.

**What it does NOT say.** A rate (five runs; E15 accepted 3 of 5 in `pl-noop-e15`, 1 of 3 in `pl-editcheck`, 4 of 6 in
`pl-input-e15`/`pl-history-e15`). That D-100 changed the accepted count: it fired only in r3. What it does across items:
the probe set measures that.

## D-099 on the GPU, E15 × 5 — 2026-10-09 · **3 of 5 accepted (10/10, no regression), time within the bar; two of D-099's bars missed: an exact resend after the new answer (r1 three times, r4 once) and a LOOP-5 block inside an episode (r1); in all 3 episodes the model re-sent the text its own previous edit had just written, so the answer's "None of that is in `new`" was wrong for them**

**Method.** `uv run python -m bench.run --model p0 --label pl-noop-e15-r1 --items E15 --hooks prove,minimap` (r2…r5), one after
the other by a detached script, `main` at `d5c45e6` (D-099 built), the measurement profile (R-052, checked before the start).
Every step of r1 and r4 read with its raw output and result; the episodes by `spikes/noop_study.py --since pl-noop-e15-r1`.

| run | end | hidden | regr | steps | s | NOOP codes |
|---|---|---|---|---|---|---|
| `pl-noop-e15-r1` | blocked (LOOP-5) | 3/10 | 0 | 8 | 54.6 | REPLACE 4, RESEND 3 |
| `pl-noop-e15-r2` | accepted | 10/10 | 0 | 18 | 150.6 | none |
| `pl-noop-e15-r3` | accepted | 10/10 | 0 | 17 | 161.6 | none |
| `pl-noop-e15-r4` | blocked (LOOP-4) | 8/10 | 0 | 28 | 224.4 | REPLACE 3, RESEND 1 |
| `pl-noop-e15-r5` | accepted | 10/10 | 0 | 25 | 197.4 | none |

Bars (D-099, fixed before the build): no exact resend after the new answer **missed** (r1 steps 6–8, r4 step 25); no LOOP-5
block inside an episode **missed** (r1); no accepted run with a regression met; E15 time (median of the 5) 161.6 s against
160.6 s (`pl-input-e15`, `pl-history-e15`; bar +10 %) met. Before: `pl-editcheck` E15 1 of 3, `pl-input-e15`/`pl-history-e15`
4 of 6.

**r1, read step by step.** Step 2 made `_REF` accept `$`; step 3 read `tokens.py`; step 4 (note "I need to add a separate
REF pattern that matches optional $ + 1-3 letters + optional $ + digits, and check it in the tokenize loop") added
`_REF_TOKEN` under `_REF`, and the harness's test run (LOOP-2b) answered `unexpected character '$' at position 0 at
sheet/tokens.py:81`: the tokenize loop never uses the pattern. Steps 5–8 sent `old` = `new` = the two lines step 4 had just
written, with step 4's note word for word; D-099 answered "Your note says: … None of that is in `new`", which was false:
the pattern the note asks for was there. The missing part, the loop at line 81, was never edited; LOOP-5 ended the run.
**r4.** Step 21 extended `_WORD`; step 22 re-sent step 21's original edit (`old` no longer in the file); step 23 sent the
text step 21 had written as `old` and `new`, with step 21's note; 24 and 25 repeated 22 and 23; the real defect (the
alternation order in `_WORD` matches `A` before `A$1`) was never named; LOOP-4 ended the run at step 28 after two circle
notices. The episode at step 6 (16 lines of `set`, note "fix all usages") was followed by a read and a working edit.

**What it does NOT say.** A rate (five runs). Whether a different answer would break this loop: none of the five runs shows
it. That the answer harmed: r2, r3, r5 had no episode.

## R-099: identical edits, every "nothing changed" since VIEW-1 read offline — 2026-10-09 · **48 episodes in 41 of 401 runs; in every one the note describes a change the edit does not make, while `old` is copied from the file exactly (82 of 83); 9 of the 78 blocked runs end inside one (6 on E15); corrected after `pl-noop-e15`: 40 of 48 re-send the text the model's own last edit had just written**

**Method.** No GPU, no model (R-099, R-115): `uv run python -m spikes.noop_study --since pl-view-r1` over every product-loop
run since VIEW-1 (`pl-view-r1` … `pl-hint-e16-r3`, `bench/records.py`). An episode runs from a NOOP-1 answer ("nothing
changed", D-054) to the next edit that landed or the run's end (`bench.records.noop_episodes`); for each: the model's raw
note and call, the step before, the steps between, the step that broke it with its note, the run's end. The file at each
no-op step is rebuilt from the run's landed edits (`editcheck.FileStates`) to count `old` in it. Every note was read by
Claude, no keyword classifier (R-115); the three kinds below are that reading.

| | count |
|---|---|
| runs with an episode / all runs | 41 / 401 |
| episodes / no-op steps | 48 / 97 (83 `replace` with `old` = `new`, 14 `write_file` of the file's own content) |
| episodes with an exact resend of the same call | 20 (up to 5 resends in one) |
| no-op `replace` whose `old` occurs exactly once in the file then | 82 of 83 (one 0) |
| no-op calls cut off (completion tokens) | none: largest 1,602 of 4,096 |
| broken by a landed `replace` / `write_file` / never (run ended) | 31 / 3 / 14 |
| the breaking `replace` vs the last no-op | another `old` 18; the same `old` rewritten 12; the same `old` plus inserted lines 1 |
| open at the run's end | 9 blocked (LOOP-5), 1 budget, 4 accepted (the next steps were `run_tests`, `done`) |
| blocked runs ending inside an episode | 9 of 78 |

**Three kinds, by reading every note.** (1) **The change is in the note, not in `new`** (36): the note names an edit at that
place ("add a check for dollar-prefixed references before the word check", "fix it to match references with optional
dollar signs") and `new` repeats `old` unchanged. 18 of all 48 episodes are on E15 and 6 of the 9 blocked endings: four
identical resends of a 93-char `tokens.py` `replace` (`pl-view5-r3`, `pl-inv-r1`, `pl-editcheck-r3`, and longer `old`s in
`pl-contract-e15-r2/-r3`, `pl-map3-r1`). (2) **A move or re-indent expressed as a same-text `replace`** (6): "move both
blocks before that return" (E14 × 3), "fix their indentation" (E16 `pl-history-r2`, `pl-hint-e16-r3`), "remove the orphaned
copies" (E16 `pl-editcheck-r1`): a `replace` that keeps `old` changes nothing where the text sits. (3) **A whole-file
"rewrite" that reproduces the file** (6): "I'll rewrite sheet.py with proper add/remove of the active set" sent 3–4 times
with the same content (E08 `pl-map2-e08-r3`, `pl-editcheck-r1`; E17 `pl-inv2-reg-r1`).

**Runs with an episode against runs without, per item (runs / accepted / fully right).** E08 3/2/2 vs 40/31/31; E09 5/3/3 vs
27/21/20; E11 2/2/2 vs 33/27/27; E13 4/2/1 vs 31/21/21; E14 3/2/2 vs 9/8/8; E15 13/4/4 vs 31/14/14; E16 5/3/3 vs 36/29/28;
E17 2/1/1 vs 6/5/5; E18 1/1/1 vs 7/6/6; E19 3/2/2 vs 36/22/22; the other ten items have no episode.

**Read.** The model sees the file right (it copies `old` exactly) and states the change right in its note; the change
does not reach `new`. The answer "nothing changed: `old` and `new` are identical. Make the change you mean, or run the
tests." is followed by the same call in 20 episodes, with notes repeating word for word (the prompt differs by one history
entry, as found for notes before, R-067). When the episode breaks, it is mostly by a `replace` elsewhere or the same `old`
rewritten; an insertion lost from `new` (the obvious mechanism) explains 1 of 13.

**What it does NOT say.** Why the change is left out of `new` (the evidence rule: the cause is open; the hypothesis an
insertion was dropped is refuted for 12 of 13).

**Corrected after `pl-noop-e15` (2026-10-09).** The reading above ("the change does not reach `new`") is wrong for most
episodes. Measured since (`spikes/noop_study.py`, last line): in 40 of the 48 episodes the first no-op re-sends the text the
run's own last landed edit of that file had just written (its `new` or `content` equal to, inside or around the no-op's
`old`), 18 of them with that edit's note word for word; 8 are other text. The model describes a change it has already
made, as if it had not; the change *is* in `old` and `new`. The three kinds above (by note) stand as descriptions of the
notes; the mechanism is the re-send. A rate or a cost: runs with episodes are fewer accepted in most items, but
episodes sit on the hard items and the comparison is not controlled. What a different answer would do: a replay ends
where the recording ends. The one `old` found 0 times was not read further.

## D-098's method check as a hint on the GPU, E16 × 3 — 2026-10-09 · **3 of 3 accepted, hidden 9/9, no regression, 10/10 proven; the hint fired once (r3) and was understood the next step; the repair took 4 steps because the model twice sent an identical `replace` (R-099's class)**

**Method.** `uv run python -m bench.run --model p0 --label pl-hint-e16-r1 --items E16 --hooks prove,minimap` (r2, r3), one
after the other by a detached script, on `main` at `e1642c7` (R-111), the measurement profile (R-052: 16k, f16 K/V, flash
attention on, checked before the start). Every step of every run read; for r3 the raw `output` and the `prompt` of steps
7–11 (`steps` table).

| run | end | hidden | regr | steps | s | D-098 findings |
|---|---|---|---|---|---|---|
| `pl-hint-e16-r1` | accepted | 9/9 | 0 | 11 | 99.0 | none |
| `pl-hint-e16-r2` | accepted | 9/9 | 0 | 11 | 97.0 | none |
| `pl-hint-e16-r3` | accepted | 9/9 | 0 | 14 | 130.8 | step 7 `EDIT-MISSING-METHOD` |
| `pl-editcheck-e16-r1..r3` (before) | 3 accepted | 9/9 | 0 | | 108.9, 92.7, 94.3 | one (r2 step 6, repaired at step 7) |

E16 time per item (R-065): median 99.0 s against 94.3 s (+5 %), carried by r3's three extra steps.

**r3, read step by step.** Step 7: a `replace` inserting module-level `_shift_node` and `_render` above `def _value` left
`_value` and `_resolve` inside `_render`; the result: `Sheet seems to no longer have _value; get (line 46) still calls
self._value; it is now inside _render (line 171)`. Step 8 (the hint in its prompt, the file whole in view, no clip):
note "The _value and _resolve methods got nested inside _render due to indentation issues from my previous replace",
`read_file`. Steps 9 and 10: `replace` with `old` equal to `new` (the two methods' text), notes "fix their indentation";
NOOP-1 answered "nothing changed" both times. Step 11: `write_file` of the whole file with the methods back in `Sheet`;
step 12's tests green. So the hint was read right at once; the 4 steps to the repair are the identical-edit pattern R-099
studies (a note describing a move while the edit equals the file), not the hint's wording.

**What it does NOT say.** A rate (three runs, one finding). Whether the old wording ("no longer has") would have changed
step 9: one instance each, `pl-editcheck-e16-r2` repaired with `write_file` directly. D-098's criterion (2), "closed within
2 steps of the finding", is missed by this one episode (4 steps).

## D-098's method check as a hint (R-095, R-096), offline replay — 2026-10-09 · **the same 34 findings as the D-098 build on every run since VIEW-1 (none lost, none new); a large game codebase 0 findings; the six foreign-code shapes silent**

**Method.** No GPU, no model (R-106, R-109): `uv run python -m spikes.editcheck_replay --since pl-view-r1 --split
pl-editcheck-e13-r1 --a large game codebase ~/AI/GameCodebase --commits 300` (6.5 s). Each product-loop run's recorded edits that landed
(result `replaced in` / `wrote` / `appended`) are applied in order to the item's start state with the loop's own
`editcheck.apply_edit`; every `.py` state is checked by `refusal` and `missing_methods` (`editcheck.replay_edits`). The A/B:
the same replay with the D-098 build's checks (`9a3fb2a:locarness/editcheck.py`) swapped in, findings compared as (label,
item, step, code).

| run set | runs | `.py` edits | EDIT-SYNTAX | EDIT-MISSING-METHOD | build vs hint |
|---|---|---|---|---|---|
| `pl-view-r1` … `pl-history-reg-r1` (before D-098) | 356 | 2,038 | 22 | 10 | identical |
| `pl-editcheck-e13-r1` … `pl-editcheck-reg-r1` (D-098 live) | 42 | 255 | 0 (refused edits never landed) | 2 (the two named live, E16) | identical |
| A large game codebase `game_codebase/adapters/fivem/fivem_turn.py` at HEAD `348928d` | | 378,200 chars | 0 | 0 | |
| A large game codebase, last 300 non-merge commits touching `.py` | | 1,223 file versions | 0 | 0 | |

Every one of the 12 method findings is the E16 shape (`Sheet`, no base, decorator or metaclass) and reads now "Sheet seems
to no longer have …"; one (`pl-input-r2` E16 step 9) ends "no definition found in this file". No recorded edit failed to
reproduce.

**What it does NOT say.** It does not reproduce the D-098 study's counts (315 runs, 1,874 edits, 19 refusals): that
script lived in a cleared scratchpad and no label cut-off gives its set (through `pl-history-r2`: 336 runs, 1,952 edits,
21 refusals); the A/B on the same runs is the comparison that holds. That large game codebase's 1,442 versions then are 1,223 now: its
HEAD moved, so the window of 300 commits moved. The six skipped shapes have no recorded case in the benchmark; their tests
are `tests/test_editcheck.py`.

## D-098 on the probe set, `--hooks prove,minimap` × 3 + regression — 2026-10-09 · **every bar met: 20/24 fully right (the best on record, with `pl-exec`), 0 accepted runs with a regression, regression 12/12, 72.8 s per item; E13 and E16 3 of 3; four findings, each followed by a different, working edit; a new pattern in 3 of 4 misses: identical edits resent**

**Method.** `uv run python -m bench.run --model p0 --label pl-editcheck-r1 --set probe --hooks prove,minimap` (r2, r3), then
`--label pl-editcheck-reg-r1 --set regression`, one after the other by a detached script, on `main` with D-094, D-095 step A
and D-098 (no flags), on the measurement profile (R-052). Every miss read step by step; every D-098 finding (`metrics`) read
with the model's next step.

| item | r1 | r2 | r3 | `pl-history` | `pl-map3` |
|---|---|---|---|---|---|
| E06 | ✓ 68 s | ✓ 80 s | ✓ 47 s | ✓✓✓ | ✓✓✓ |
| E08 | ✗ LOOP-5, 3/6, 7 regr. | ✓ 75 s | ✓ 49 s | ✓✓✓ | ✓✓✓ |
| E09 | ✓ 116 s | ✓ 66 s | ✓ 68 s | ✓✓✓ | ✓✓✓ |
| E11 | ✓ 43 s | ✓ 60 s | ✓ 52 s | ✗✓✓ | ✓✓✓ |
| E13 | ✓ 131 s | ✓ 100 s | ✓ 144 s | ✗✓✓ | ✓✓✗ |
| E15 | ✗ LOOP-5, 7/10, 23 regr. | ✓ 153 s | ✗ LOOP-5, 3/10 | ✓✓✗ | ✗✗✓ |
| E16 | ✓ 142 s | ✓ 93 s | ✓ 72 s | ✗✗✓ | ✗✓✗ |
| E19 | ✓ 59 s | ✗ LOOP-4, 10/10 (a proof red) | ✓ 98 s | ✓✓✓ | ✓✓✓ |

| bar (D-080, time per item R-065) | `pl-editcheck` | `pl-history` | `pl-map3` |
|---|---|---|---|
| 1 no accepted run with a hidden regression | **0, met** | 0 | 0 |
| 2 fully right ≥ 17/24 | **20/24, met** | 19/24 | 19/24 |
| 3 regression run | **12/12, met** | 12/12 | 11/12 |
| 4 median of item medians | **72.8 s, met** | 75.7 s | 99.7 s |

**D-098's findings (4), each read with the next step.** r1 E13 step 2 refused (`… line 42, column 59: if j + 1 < len(src) and
src[j + 1] == '"":`), next: "my replacement text contained a raw double-quote inside a Python string literal", a different
replace, applied. r2 E13 step 2 refused (the same line), next: a whole-file rewrite, applied. Regression E18 step 5 refused
(`'{' was never closed at line 31, column 33: self._undo_stack.append({`), next: a different replace, applied. r1 E16 step 8:
`Sheet no longer has _value; get (line 46) still calls self._value; it is now inside _Placeholder (line 155)`, next: the
stray class removed ("got orphaned inside a stray _Placeholder class due to my earlier replace"). **All three refused edits
were accidents, none was resent** (the deliberate-intermediate-state risk, R-092: not seen).

**The four misses, read.** r1 E08: three reads of `tests/test_e07_sheet.py`, a rewrite, a red test, then four `write_file`
calls whose content equals the file ("nothing changed", NOOP-1) while the note describes a fix; LOOP-5 after D-095's `done`
path failed. r1 E15: tokenizer circles, then four reads of `tests/test_e06_refs.py` (R-030's class B). r3 E15: four `replace`
calls with `old` equal to `new` while the note describes the `$` branch; LOOP-5. r2 E19: the heap's tie-break toggled between
`(row, col)` and `(col, row)`; step 8 returned to files with a red proof, LOOP-4 blocked (right by the item's checks: one proof
red, though hidden 10/10). **A new pattern, 3 of 4 misses (and `pl-history-r2` E16): the model's note describes a change and the
edit it sends is identical to the file** (NOOP-1 says so, the model resends).

**What it does NOT say.** A rate (three runs). Which of D-094, D-095 and D-098 carries the gain over `pl-map3` (they are measured
together here, each screened alone before).

## D-098 on the GPU, E13 × 3 and E16 × 3 — 2026-10-09 · **6 of 6 accepted, hidden all green, no regression; E13's syntax defect refused in all 3 runs and never resent; E16's missing method named once and repaired the next step**

**Method.** `uv run python -m bench.run --model p0 --label pl-editcheck-e13-r1 --items E13 --hooks prove,minimap` (r2, r3), then the
same for E16, run one after the other by a detached script (`setsid nohup`), each with its own log, on `main` at `8efdfb5`
(D-098 built, no flag) and the measurement profile (R-052). Per run: the D-098 metrics on the steps (`EDIT-SYNTAX`,
`EDIT-MISSING-METHOD`), each finding's result, and the model's next step.

| run | ending | hidden | steps | seconds | D-098 | the model's next step |
|---|---|---|---|---|---|---|
| E13 r1 | accepted | 10/10 | 15 | 132.3 | step 1 refused: `unterminated string literal … at line 47, column 59: if j + 1 < len(src) and src[j +` | rewrote `sheet/tokens.py` whole ("the previous edit left a broken string literal … rewrite the whole file cleanly") |
| E13 r2 | accepted | 10/10 | 21 | 154.2 | step 3 refused (line 42) | a different `replace`, applied |
| E13 r3 | accepted | 10/10 | 10 | 85.2 | step 1 refused (line 46) | read the file ("the previous edit broke tokens.py with a bad escape"), then fixed it |
| E16 r1 | accepted | 9/9 | 11 | 108.9 | none | — |
| E16 r2 | accepted | 9/9 | 10 | 92.7 | step 6: `Sheet no longer has _value; get (line 46) still calls self._value; it is now inside _Unused (line 136)` | rewrote `sheet/sheet.py` with the methods back on `Sheet` ("accidentally moved _value and _resolve into a new _Unused class") |
| E16 r3 | accepted | 9/9 | 11 | 94.3 | none | — |

**Read.** E13's own defect (`'"":`) came in all three E13 runs, at steps 1 and 3; each time the edit was refused, the file stayed
parseable, and the model's next action was different (a whole-file rewrite, another replace, a read then the fix): **no refused
edit was resent**, the risk R-092 asked about. E16's missing-method shape came once, was named with its caller and the class it
fell into, and the next step repaired it. Bars (D-098 criterion 2): episodes closed within 2 steps: **met** (a refused edit
opens none; E16 r2's closed the next step); no accepted run with a regression: **met**; time per item (R-065): E13 median 132 s
(`pl-map3` 142), E16 median 94 s (`pl-map3` 104). Against earlier arms: E13 3/3 (`pl-history` 2/3, `pl-input` 1/3, `pl-map3`
2/3), E16 3/3 (`pl-history` 1/3, `pl-input` 3/3, `pl-map3` 1/3).

**What it does NOT say.** A rate (three runs per item). The probe set for no harm on other items is not run.

## D-095 step A on the probe set, `--hooks prove,minimap` × 3 + regression — 2026-10-09 · **every bar met: 19/24 fully right, 0 accepted runs with a regression, regression 12/12, faster per item (75.7 s against 99.7); D-095 fired 3 times, each on red files, ending no right run; 4 of the 5 misses carry D-098's defect class**

**Method.** `uv run python -m bench.run --model p0 --label pl-history-r1 --set probe --hooks prove,minimap` (r2, r3), then
`--label pl-history-reg-r1 --set regression`, each started detached (`setsid nohup`) after the previous one ended, from the main
checkout (D-095 step A at `3931542`; later commits on `main` were docs only), on the measurement profile (R-052). Every miss
read step by step; every run searched for D-095's lines.

| item | r1 | r2 | r3 | `pl-map3` | `pl-input` |
|---|---|---|---|---|---|
| E06 | ✓ 73 s | ✓ 64 s | ✓ 60 s | ✓✓✓ | ✓✓✓ |
| E08 | ✓ 25 s | ✓ 29 s | ✓ 24 s | ✓✓✓ | ✓✗✓ |
| E09 | ✓ 74 s | ✓ 64 s | ✓ 82 s | ✓✓✓ | ✓✓✓ |
| E11 | ✗ LOOP-4, 5/8, 16 regr. | ✓ 67 s | ✓ 88 s | ✓✓✓ | ✓✓✓ |
| E13 | ✗ LOOP-5, 0/10 | ✓ 175 s | ✓ 168 s | ✓✓✗ | ✓✗✗ |
| E15 | ✓ 76 s | ✓ 147 s | ✗ LOOP-4, 3/10, 33 regr. | ✗✗✓ | ✗✓✗ |
| E16 | ✗ LOOP-5, 4/9, 31 regr. | ✗ LOOP-5, 3/9, 31 regr. | ✓ 85 s | ✗✓✗ | ✓✓✓ |
| E19 | ✓ 72 s | ✓ 62 s | ✓ 47 s | ✓✓✓ | ✓✓✗ |

| bar (D-080, time per item R-065) | `pl-history` | `pl-map3` |
|---|---|---|
| 1 no accepted run with a hidden regression | **0, met** | 0 |
| 2 fully right ≥ 17/24 | **19/24, met** | 19/24 |
| 3 regression run | **12/12, met** | 11/12 |
| 4 time: median of each item's median accepted seconds | **75.7 s, met** (faster on 6 of 8 items) | 99.7 s |

**D-095's firings (3):** r1 E11 step 14, a return to untested files, tested red, counted (blocked at 16 on a known red
return); r2 E16 step 14, LOOP-5 on files not known red, the `done` path ran, the acceptance failed (14 visible failures), blocked;
r3 E15 step 13, an untested return tested red, counted (blocked at 14). Each on red files: no right run ended, none rescued.

**The five misses, read.** r1 E13: E13's syntax error again (`src[j + 1] == '"":`, line 47), read as correct five times.
r1 E16: a module-level `_shift_formula` inserted inside `Sheet`, `_value`/`_resolve` out of the class, `get` still calls them;
the note names the cause, no fixing edit. r2 E16: the same shape (helpers inserted, `_value`/`_resolve` at module level); the
note names the fix ("fix their indentation") and four `replace` calls send `old` equal to `new` (NOOP-1 answers "nothing
changed"). r1 E11: comparison precedence; edits call `self.expr_inner` and `self._cmp_operand`, defined nowhere, then circles.
r3 E15: the tokenizer branch for `$` toggled between two states (R-030's class A), circles. **Four of five (E13, E16 twice,
E11) carry the class D-098 targets** (a syntax error, or a method gone from its class or never defined, still called).

**What it does NOT say.** That D-095 raised the score: it rescued nothing here; 19/24 equals `pl-map3`. That D-098 would turn
the four misses: E13's model saw its line, and r2 E16's model named the fix.

## R-081: edits that leave a defect, every edit since VIEW-1 replayed offline — 2026-10-09 · **real but not dominant: a syntax error or a call to a missing method is in 10 of 68 lost runs (8 still open at the end, none of those runs right); 9 of 31 read loops start with such a defect open (3× the base rate), 22 do not; a lost method alone is mostly an intended refactor**

**Method.** No GPU, no model. A study checker in the session scratchpad (`editcheck.py`, standard library only): `SYNTAX` (the
file does not parse: line, column, the line's text), `LOST` (a class lost methods it had before the edit), `UNDEFINED` (a name
used but defined nowhere it could come from, `symtable`), `NOATTR` (`self.X` used where the class and its in-file bases have no
X); with the state before the edit, only what the edit introduced counts (a mixin's attributes live in another file).
**Baseline (owner R-081):** that large game codebase's `game_codebase/adapters/fivem/fivem_turn.py` (387,746 bytes, 5,964 lines, 14 functions, no classes),
copied into the scratchpad, not the repository: 0 findings in 49 ms; planted defects all found (E13's line
`if src[j + 1] == '"":` → `SYNTAX, line 560, col 22`; an undefined call; E16's and E11's shapes on a small class). One false
finding on the first pass (`__conditional_annotations__`, a name the compiler makes) was fixed before the study. Then every
product-loop run since VIEW-1 (315 runs): each successful edit of a `.py` file applied to the item's start state in order,
each state checked; an episode opens at the edit that introduces a defect and closes at the first later state without it;
read loops (≥ 3 identical reads in a row) and circle notices are taken from the store.

| kind | episodes | closed within 3 steps | open at the run's end | those runs fully right |
|---|---|---|---|---|
| SYNTAX | 18 | 4 | 4 | 0 of 4 |
| NOATTR (a call to a missing method) | 17 | 12 | 3 | 0 of 3 |
| LOST (a method gone from its class) | 22 | 5 | 16 | **12 of 16** (intended refactors) |
| UNDEFINED | 156 | 125 | 3 | 1 of 3 |

- **SYNTAX is E13's defect above all:** `if j + 1 < len(src) and src[j + 1] == '"":` (meant: `'"'`) in 6 of the 18 episodes
  (lines 35, 42, 47), the model reading the line and calling it correct; 10 of 18 stayed open more than 3 steps. Today's digest
  gives the message and the line number; Python's own error also has the column and the line's text.
- **A lost method matters only when it is still called** (E16 `pl-history-r1`: `Sheet` lost `_value` and `_resolve`, `get`
  still calls them → NOATTR); alone, LOST is mostly a deliberate rewrite (E08 drops `_resolve`, E11 replaces `comparison`).
- **UNDEFINED is ordinary work in progress** (`parse_ref` used before its import, a helper defined one edit later): 125 of 156
  closed within 3 steps.
- **Read loops:** a serious defect (SYNTAX, NOATTR, or UNDEFINED open more than 3 steps) is open in 9% of all 3,398 steps and at
  the start of 9 of 31 read loops (29%): the class explains a third of them; 22 loops start on code without such a defect.
  Circle notices: 4 of 43 (no link).
- **Failures:** 10 of the 68 runs that were not fully right contain a SYNTAX/NOATTR episode (or a LOST one in a run not right),
  8 with it still open at the end.

**That large game codebase's commits as a second baseline (owner R-085, same day).** D-098's two findings (a syntax error after an edit; a
method removed from its class and still called) run over that large game codebase's last 300 commits that touch `.py` files, read-only
(`git show` of each changed file before and after the commit, nothing copied): 1,442 file versions in 30 s, 638 of them with
classes, 4 committed edits that removed methods from a class: **0 findings**, and no name newly undefined by a committed edit.
Working, committed code gives D-098 nothing to say, including real refactors.

**What it does NOT say.** That telling the model the defect's place would fix it (E13's model saw the line); the checker's
recall beyond these kinds (a wrong-but-valid edit is invisible to it); runs before VIEW-1.

## D-095 step A on the GPU, E15 × 3 — 2026-10-09 · **2 of 3 accepted with hidden 10/10 (`pl-input-e15` 2 of 3, `pl-map3` 1 of 3); the new rules never fired; r3 a read loop on red files, rightly blocked; every bar met**

**Method.** `uv run python -m bench.run --model p0 --label pl-history-e15-r1 --items E15 --hooks prove,minimap` (r2, r3 the same),
started detached (`setsid nohup`, the RUNS rule) one after the other from the main checkout at `3931542` (D-095 step A, no
flag), on a server loaded after the owner's restart with the measurement profile (16k, f16 cache, flash attention, R-052).
`summary.json` config: hooks `prove, minimap`, `regression_proofs` true, `budget_per_goal` 2. Each run's record searched for
D-095's lines (untested return tested, known green, circle notice, LOOP-5's `done` path); r3 read step by step.

| run | ending | hidden | regressions | steps | seconds | D-095 fired |
|---|---|---|---|---|---|---|
| r1 | accepted | 10/10 | 0 | 23 | 188.2 | no |
| r2 | accepted | 10/10 | 0 | 17 | 155.2 | no |
| r3 | blocked (LOOP-5) | 3/10 | 23 | 7 | 43.9 | no: the state was known red |

**r3, read.** Step 3's auto-test was red (13 visible, 18 regression-proof failures, the call lines in view); from step 4 the
note states the right plan ("add a branch that tries `_REF` before falling through, and also fix `parse_ref` … it returns a
4-tuple but `sheet.set/get` unpack as 2") and the action reads `tests/test_e06_refs.py`, four times: R-067's kind B (the edit
planned, a read done). The files had a red verdict from step 3 and only reads followed, so D-095 kept LOOP-5's block: right.

**Bars (D-095's criterion step 3).** No run blocked on right files: **met** (r3's files fail). No pattern the model added left
unread in `sheet/tokens.py` (R-058): **met** (none in any run). Time per item (R-065): accepted median 171.7 s against
`pl-map3`'s 178 s on E15. **What it does NOT say:** anything about D-095's mechanism on the GPU; it never fired in these runs.
Its effect is the offline replay table below; this screening shows no harm on E15. The probe set measures the rest.

## D-095 step A: the check history, offline replays of every LOOP-4 block on record — 2026-10-09 · **6 of 18 LOOP-4 blocks since VIEW-1 were on files that pass every check; with step A they no longer block, the other 12 still do; `pl-input-r3` E19 ends accepted**

**Method.** No GPU. Each run's recorded model outputs replayed in order with `ScriptedModel` through `run_bench_item`, with
the run's own hooks and overrides from its `summary.json` (the D-095 criterion runs through `bench.run.build_parser`), on the
code of commit `9cf635f`; the sandbox runs the checks. A replay shows what the harness now does with the same actions; it
cannot show what the model would have done next (the script ends where the recorded run ended: "error, script exhausted").
Today's harness differs from the older runs' (the digest's call line, D-094; the mini-map where the arm had it), so a check's
verdict is today's checks on the recorded files.

| run | recorded end | replay end | returns the harness now tests |
|---|---|---|---|
| `pl-input-r3` E19 (LOOP-5) | blocked, step 6 | **accepted, step 6** (hidden 10/10) | step 6: LOOP-5 tried `done`, the acceptance passed |
| `pl-input-e15-r3` E15 | blocked, step 18 | continues | 15 untested, found red (a circle); **18 untested, green** (54, 4, 77 tests all passed) |
| `pl-input-r2` E13 | blocked, step 18 | continues | **17 untested, green** (46, 7, 64 all passed): the model had right files at step 14 and edited them away; 18 known red (one circle) |
| `pl-budget-r3` E19 | blocked, step 9 | continues | **8 untested, green**; 9 untested, red |
| `pl-budget-reg-r1` E14 | blocked, step 11 | continues | **10 untested, green; 11 known green** |
| `pl-map3-reg-r1` E14 | blocked, step 29 | continues | **23 known green**; 29 untested, red |
| `pl-view5-r1` E11 | blocked, step 16 | continues | **15 known green**; 16 untested, red |
| 11 more (`pl-budget-r3` E15, `pl-contract-e15-r1`, `pl-exec-r2`/`-r3` E15, `pl-inv-r1` E09, `pl-inv2-r3` E13, `pl-map2-e19-r1`, `pl-map3-r3` E13, `pl-map4-e15-r1`/`-r3`, `pl-regress3-r1` E13/E15) | blocked | **blocked, same step** | every return red (tested now or known): the guard stays right |

**Read.** LOOP-4 was built for a model that returns to failing files (D-029). In 6 of its 18 blocks since VIEW-1 the return was
to files that pass every check today (never tested at the time, or tested green earlier in the run), and in two of them
(`pl-input-r2` E13, `pl-budget-r3` E19) the model had reached right files and edited them away before coming back. D-095's
criterion 1 is met: E19 r3 ends accepted, E15 r3's step 18 is a green check and the run is not blocked, and a run whose
circles are on red files still blocks (`pl-contract-e15-r1`: both circles on known red files, blocked at 16 as recorded).
Criterion 2 (the record re-read) is this table.

**What it does NOT say.** That the six runs would have been accepted: the model's next step after a green check is not
recorded. Whether the step-A arm helps on the GPU: E15 × 3 and the probe set measure that.

## R-070: read-loop kind A, the opening steps of every E08 and E19 run compared — 2026-10-09 · **with the mini-map and the test inventory together, E08 opens by reading `tests/test_e07_sheet.py` in 10 of 10 runs (2 loop); the map names that file first as a user of `Sheet`; E19's loops stopped with the mini-map**

**Method.** No GPU. Every E08 and E19 run since VIEW-1 (64 runs, `runs/p0/pl-*`): the first four actions, the first note, and
the step-1 prompt checked for the test inventory line (`Files in tests/ (read_file shows one)`, INV-1) and the mini-map
(`… · used by: …`, MAP-9). The six kind-A loops of the R-067 entry are marked.

| item | inventory | mini-map | runs | open with a test-file read | kind-A loops | accepted |
|---|---|---|---|---|---|---|
| E08 | yes | yes | 10 | **10** | **2** | 8 |
| E08 | yes | no | 8 | 3 | 0 | 8 |
| E08 | no | yes | 3 | 1 | 1 | 2 |
| E08 | no | no | 13 | 2 | 0 | 9 |
| E19 | yes | yes | 16 | 4 | **0** | 13 |
| E19 | yes | no | 4 | 2 | 2 | 1 |
| E19 | no | no | 10 | 1 | 1 | 5 |

**Read.**
- **E08's opening comes from the prompt.** E08's step-1 prompt (`pl-input-r2`) has one mini-map line for the task's name:
  `Sheet: defined in sheet/sheet.py · used by: tests/test_e07_sheet.py (4), tests/test_e08_cycles.py (4)`, and the inventory line
  below it ends `tests/test_e08_cycles.py (shown above)`. The first "user" the map names is the one test file not shown, and the
  inventory says `read_file` shows one. With both lines, every E08 run opens by reading it ("Let me first check the existing sheet
  tests for conventions"); most read it once or twice and write `sheet/sheet.py` next, 2 of 10 read it four times (LOOP-5).
- **E19's kind-A loops are gone since the mini-map:** all four were in arms without it (`pl-budget`, `pl-inv2`); with the map,
  E19 opens with the edit in 12 of 16 runs (D-088's reading: "the search class is gone").
- **The loop itself is the tail of a habit the prompt sets up**, not a missing view: the file's whole text is in the read's answer
  and in the history after the first read.

**What it does NOT say.** That the map's "used by" line causes the loop (10 runs, 2 loops; a correlation from the record), or that
any change to it would help: nothing was run with a change. Whether a test file belongs among a symbol's users in the map is a
design question (MAP-9 is adopted, D-088).

## R-067: every read loop on record, read offline — 2026-10-08 · **67 loops (≥ 3 identical reads in a row); 22 since the digest (D-083): 21 with the file whole in view, 1 behind a pointer; four kinds, the largest a start-of-item loop on a test file (6, all ended with no edit)**

**Method.** No GPU. Every `runs/p0/pl-*/<item>-work/store.db` (the product loop): a read loop is three or more consecutive
`read_file`/`read_part` steps with identical arguments. Per loop: the step before and after, the run's ending, whether the final
files were right (hidden all green, no regression), the read's answer (whole, part, pointer), whether the prompt's "Current
files" showed the path whole, as a pointer, or not at all (test files are listed by name, INV-1), and the model's notes. Loops
before VIEW-1 (`pl-base` … `pl-viewbad`, 40) and from `pl-regress`/`pl-regress2` (5, before the digest) are counted but not
classified: their causes (clipped answers, D-072; clipped verdicts, D-083) are fixed. Scripts in the session scratchpad.
Sampling: `temperature` 0.3 for every step (`run.py`).

| kind | loops | what the model says, what it does | endings |
|---|---|---|---|
| **A: start of item, a test file** | 6 (`pl-budget-r1` E19, `pl-exec-r3` E08, `pl-input-r2` E08, `pl-inv2-r2` E19, `pl-inv2-r3` E19, `pl-map2-e08-r1` E08) | steps 1–4: "I need to add `dependents()` and `recalc_order()` … let me first check if there are any other test files" (or "the test files"), then `read_file` of one test file, the same one each time | 6 blocked, **no edit made**; E08 and E19, both "add methods to `Sheet`" |
| **B: about to edit, re-reads the file** | 8 (`pl-exec-r1` E15, E16; `pl-exec-e16-r2` E16; `pl-view5-r3` E16; `pl-input-r1` E15; `pl-input-r3` E15; `pl-map3-r2` E15; `pl-inv2-r2` E15) | the note states the edit ("I need to add `_render` …", "I need to use a fullmatch …"); the action reads the file it was going to edit, whole in view | **4 broke out with the edit after 3 reads and were accepted** (E16 ×3, E15 once); 4 ended by LOOP-5 at the 4th |
| **C: diagnosing a test result** | 7 (`pl-budget-r1` E11; `pl-budget-reg-r1` E12; `pl-exec-r2` E09; `pl-exec-reg-r1` E17; `pl-inv-r1` E13 ×2; `pl-inv2-r2` E13) | after a red run: "the parser's `expr()` …", "a syntax error at line 47 …", "how text functions should be evaluated"; reads the suspected file (or a test file, to learn a convention) | 7 blocked; the two `pl-inv-r1` E13 loops are the "line 46" case fixed by the digest's location (D-083 addendum) |
| **D: behind a pointer** | 1 (`pl-input-r3` E19) | "Let me read the current sheet/sheet.py to see what's been added so far": the file over `file_clip`, prompt and answer a pointer to `read_part` | blocked by LOOP-5, **files right** |

**Read across them.**
- **The view is not the cause in 21 of 22.** The file was whole in the prompt and in the answer; the answer also stands in the
  step history. A read whose answer is already in view is the rule here, not the exception.
- **Kind A is the cleanest case.** Every one opens the item, plans the edit in its note, and reads one test file four times; the
  note asks for "other test files"; in 4 of the 6 the inventory line already named them (INV-1; `pl-budget-r1` predates it,
  `pl-map2-e08-r1` was D-088's screening without it). It happens on the two items whose request
  is "add methods to `Sheet`" (E08, E19), and never ended in an edit.
- **Kind B often ends on its own at the guard's boundary:** 4 of 8 edited at the 4th step and were accepted. LOOP-5 fires at the
  4th identical step (`stall_repeats` 3), so the same loops end either way depending on one step.
- **Notes repeat word for word in 11 of 27** (since VIEW-1): the prompt changes only by one history entry, and at temperature 0.3
  the model returns the same step.
- **READ-2's lesson stands:** answering a read with a pointer made this model ask again (D-056); kind D is that lesson arising by
  itself when a file grows past `file_clip`.

**What it does NOT say.** Why the model reads instead of acting; the notes state intent, not cause. Whether any mechanism helps:
nothing was run with a change.

## D-094: the failing input in the digest on the probe set, `--hooks prove,minimap` × 3 + regression — 2026-10-08 · **bars 1–3 met: 18/24 fully right, 0 accepted runs with a regression, regression 12/12; bar 4 missed by 0.1 s (median 82.1 against 82) through which runs were accepted, not slower runs; read loops end 4 of the 6 misses; two harness findings**

**Method.** `uv run python -m bench.run --model p0 --label pl-input-r1 --set probe --hooks prove,minimap` (r2, r3 the same), then
`--label pl-input-reg-r1 --set regression`, one at a time on the f16 16k server (R-052). `summary.json` config of every run: hooks
`prove, minimap`, `regression_proofs` true, `budget_per_goal` 2. **r2 was stopped by accident during E19** (the owner, a session
end); E19 alone was re-run under the same label on the same code and server (`--items E19`; `write_summary` merges, the other
seven items stay). Every non-accepted run read step by step (action, path, note, the harness lines), the prompt checked where a
read repeated, and the final workspace re-tested in the sandbox (`tests`, `tests_proof`, `tests_regress`).

| item | r1 | r2 | r3 | `pl-map3` |
|---|---|---|---|---|
| E06 | ✓ 81 s | ✓ 58 s | ✓ 65 s | ✓✓✓ |
| E08 | ✓ 25 s | ✗ LOOP-5 at step 4, hidden 2/6 | ✓ 23 s | ✓✓✓ |
| E09 | ✓ 141 s | ✓ 104 s | ✓ 70 s | ✓✓✓ |
| E11 | ✓ 51 s | ✓ 74 s | ✓ 64 s | ✓✓✓ |
| E13 | ✓ 127 s | ✗ LOOP-4, 6/10, 29 regressions | ✗ LOOP-5, 2/10 | ✓✓✗ |
| E15 | ✗ LOOP-5, 7/10, 52 regressions | ✓ 141 s | ✗ LOOP-5, 10/10, E06 contract broken | ✗✗✓ |
| E16 | ✓ 133 s | ✓ 124 s | ✓ 83 s | ✗✓✗ |
| E19 | ✓ 411 s | ✓ 85 s | ✗ LOOP-5 at step 6, **files right** | ✓✓✓ |

| bar (D-080) | `pl-input` | `pl-map3` |
|---|---|---|
| 1 no accepted run with a hidden regression | **0, met** | 0 |
| 2 fully right ≥ 17/24 | **18/24, met** | 19/24 |
| 3 regression run | **12/12, met** | 11/12 |
| 4 median seconds per accepted item ≤ 82 | **82.1, missed** | 78.0 |

**Bar 4, read.** The median of 18 accepted runs is the mean of the 9th and 10th (E06 r1 81.3 s, E16 r3 82.9 s). Per item the
arm is as fast or faster on E06, E08, E15 and equal on E09, E11; the median moved because of which runs were accepted: E16, a
1–2 minute item, three times (`pl-map3` once), and one fast E08 (23–48 s) lost. With r2's E08 accepted at its usual ~25 s the
median is about 81 s. Median steps per accepted run 11 (`pl-map3` 12, `pl-exec` 14); median seconds per step 7.6 (6.8, 7.4):
fewer steps, slightly slower steps (longer digest lines are a plausible cause, not measured). E19 r1's 411 s is one auto-test
whose acceptance and proof checks each hit the 120 s `test_timeout` (exit 124) on a looping `recalc_order`; it does not move
the median. **Instrument note:** a median over all accepted runs shifts with which items are accepted; accepting more of the
slow, hard items raises it.

**The six misses, read in full.**
- **r1 E15** (LOOP-5): step 4 replaced `_WORD` (every name, `SUM` included) with a reference shape and deleted `_REF`; step 5 made
  the digits mandatory, step 8 made `_REF` upper-case only. The step-8 digest named the inputs (`=SUM(A1:A3)`, `tokenize("a1+B2")`)
  and the broken goals in sentences (E09's NAME token, E06's `b2 -> B2`); the model read it as "too permissive" and then read
  `sheet/tokens.py` four times. The 52 regressions are one tokenizer that no longer reads names or lower-case refs.
- **r2 E08** (LOOP-5): four identical reads of `tests/test_e07_sheet.py` at steps 1–4, the file whole in each answer; the read-loop
  class `pl-exec` noted on E08 and E17. `pl-map3` r2 and r3 read it twice before writing.
- **r2 E13** (LOOP-4): at step 9 one visible failure, every proof green; steps 10–12 changed `_check`'s signature and broke 15
  more tests (46 ran, 16 failed); the model then alternated two call sites (states 14 and 15, the second known red). D-095's
  "newly red" case; the guard was right (final files fail).
- **r3 E13** (LOOP-5): four identical `replace` calls on `sheet/evaluate.py` whose `old` joins two lines that are not adjacent (an
  import line and `_COMPARE_OPS = …`); the file was shown whole (3,870 chars); the harness answered "`old` occurs 0 times".
- **r3 E15** (LOOP-5): the tokenizer solved (hidden 10/10, proofs OK), E06's `parse_ref` contract left broken (1 visible, 2
  regression proofs red); the last test ran at step 13, then a read loop on `sheet/tokens.py`.
- **r3 E19** (LOOP-5): two edits added `dependents` and `recalc_order`, which took `sheet/sheet.py` to 13,250 chars, over `file_clip`
  (12,000); from then on the prompt and every read showed the pointer "too big to show whole; use read_part …"; the model read
  the file four times ("to see what's been added so far") and never ran the tests. The final files pass every check and hidden
  10/10: **a guard ended a right, untested run** (D-095's family, here LOOP-5). In r1 the model used `read_part` on the same pointer.

**Classes.** Read loops end 4 of 6 (r1 E15, r2 E08, r3 E15, r3 E19). D-094's own class (the input not in view) ended none: where a
test ran, the failing input was in the line. **Harness findings, not fixed:** (1) a file the model's own edits push over
`file_clip` disappears from its view mid-run (r3 E19); (2) a failed `replace` says only "occurs 0 times", not where the `old`
first diverges from the file (r3 E13); (3) after one check times out, the next checks on the same state run their 120 s too (r1 E19).

**What it does NOT say.** A rate (three runs per item). That D-094 caused any accepted run. The cost per step (7.6 against 6.8 s)
is not separated from run-to-run drift.

## D-094: the failing input in the digest, E15 × 3 — 2026-10-08 · **instrument held in 3/3; 2 of 3 accepted with hidden 10/10 and no regression (bar 3 met; `pl-map3` 1 of 3); the `A$1` tokenizer class solved in 3 of 3; r3 blocked by LOOP-4 on files that pass every check; criterion 2 not met as written (r1 leaves the replaced `_REF` unread)**

**Method.** `uv run python -m bench.run --model p0 --label pl-input-e15-r1 --items E15 --hooks prove,minimap` (r2, r3 the same),
one at a time, on the running server: Qwen3.8-27B UD-Q3_K_XL, 16k, f16 K and V cache, flash attention on, the server
`pl-map3`, `pl-exec` and `pl-map4` ran on (R-052). `summary.json` config: hooks `prove, minimap`, `regression_proofs` true,
`budget_per_goal` 2. Each raw record read with a scratch reader (every step's action, note and failing digest lines; the
patterns defined in the final `sheet/tokens.py` and whether anything reads them); r3, the non-accepted run, read step by
step and its final workspace re-tested in the sandbox (`tests`, `tests_proof`, `tests_regress`: all OK).

| run | ending | hidden | regressions | steps | seconds | failing lines with the test line | unread pattern in `tokens.py` |
|---|---|---|---|---|---|---|---|
| r1 | accepted | 10/10 | 0 | 13 | 100.2 | 34/34 (4 name `A$1` via the E15 test) | `_REF`: the original, left after `_ABSREF` took over |
| r2 | accepted | 10/10 | 0 | 25 | 207.7 | 108/108 (6 name `A$1`) | none |
| r3 | **blocked** (LOOP-4) | 10/10 | 0 | 18 | 165.9 | 39/52; the other 13 are import errors (a `}}` syntax error in `sheet/sheet.py` at step 14), no test frame, unchanged by design | none |

**Read in full.**
- **The input reaches the model and it acts on it** (r1): at step 7 the one remaining visible failure reads
  `… unknown name 'A' at position 0 at sheet/tokens.py:81 · called from tests/test_e15_absolute_refs.py:17: self.assertEqual(parse("A$1"), Ref(0, 0, False, True))`;
  step 8's note: "'A$1' has $ in the middle after letters", and it widens `_WORD`, the fix `pl-hard-r3` once found.
- **The tokenizer class (R-030's class A, 21 of 28 earlier losses) did not end any run**: hidden 10/10 in all three.
- **r3 ends on the contract class (R-030's class B) and a guard.** The model alternates two designs for `parse_ref`:
  a 2-tuple for plain names and a 4-tuple with `$` (steps 11, 15), or always a 4-tuple with the callers fixed (13, 17).
  At step 17 the auto-test digest shows E06's contract broken (`(0, 0, False, False) != (0, 0) at tests/test_e06_refs.py:14: self.assertEqual(parse_ref("A1"), (0, 0))`,
  R-040's form); step 18 restores the variable form, which makes the files equal to those after step 16. That state was
  never tested (step 17 changed it before the tests ran), so LOOP-4 counted the return as a second circle and blocked the
  run. The final workspace passes the visible tests, the proofs, the regression proofs and the hidden tests: **the guard
  ended a right run** (the class of D-086's green-repeat case, here for a return to an untested state).

**Criterion (D-094, fixed before the build).** (1) instrument in every raw record: **met** (every failing line with a test
frame carries it). (2) no run ends with a pattern in `sheet/tokens.py` that nothing reads: **not met as written**: r1's
unread `_REF` is the start state's pattern after the model routed the tokenizer through its own `_ABSREF`, not an
unread attempt of the kind R-030 counted. (3) at least 2 of 3 accepted with hidden 10/10 and no regression: **met** (2 of 3;
`pl-map3` 1 of 3). Then: the probe set × 3 + regression for no harm (not run).

**What it does NOT say.** A rate (three runs). That D-094 caused r1's step 8 rather than the model finding the shape on its
own (one run shows the sequence; `pl-hard-r3` found it without the line). Anything about the other items: the change
reaches every item's digest, the probe set is what measures harm.

## R-030: every E15 run on file, read offline — 2026-10-08 · **28 of 40 runs not accepted; 25 of them end editing `sheet/tokens.py`; the row-absolute shape `A$1` is unsolved in all 21 partial runs; the contract (E15's stated probe) decides only 5**

**Method.** No GPU. All 41 E15 records under `runs/p0/*/E15.jsonl` (40 with a `summary.json`: `pl-hard`, `pl-prove`, `pl-view`,
`pl-view5`, `pl-read2/3`, `pl-regress*`, `pl-budget`, `pl-inv*`, `pl-map3`, `pl-contract-e15`, `pl-exec`, `pl-map4-e15`,
`pl-viewbad`). Per run: the outcome from the summary, the files of the last four edits, the patterns defined in the final
`sheet/tokens.py` that nothing reads, and the failing hidden tests, re-run in the sandbox image on each run's scored
workspace (`docker run … --entrypoint python3 locarness/sandbox:1 -m unittest … -p 'test_e15*'`; the counts match each
summary's `hidden_passed`). Two instrument errors of this reading were caught before any conclusion: a first classifier
called "the loop handles `$`" from a name in the loop body (wrong for `map4-e15-r3`) and missed a restored contract inside a
`write_file` (`map4-e15-r2`); the first sandbox call used the image's own entrypoint and printed nothing for all 21 runs.
Scripts kept in the session scratchpad, not the repository (a one-off reading).

| class | runs | the record |
|---|---|---|
| **A: the row-absolute shape `A$1` unsolved** (hidden 3–9/10) | 21 of 28 | `test_precedents_uses_plain_names` (`=$A$1+B$2`) fails in all 21, `test_tokenizer_keeps_dollar_signs` (`tokenize("A$1")`) in 17. In the loop `_WORD` consumes the letters and stops at `$` ("unknown name 'A'"); the reference adds a branch **before** `_WORD`, `pl-hard-r3` widened `_WORD` itself. Failing runs add patterns the loop never reads (`_REF_START`, `_ABS_REF`, `_ROW_ABS`, `_DOLLAR_REF`, `_REF_ANY`: 6 runs end with one) or toggle a pattern until LOOP-4/LOOP-5 |
| **B: right, the contract left broken** (hidden 10/10, the E06 `parse_ref` regression) | 5 of 28 | `pl-inv2-r2`, `-r3`, `pl-prove-r1`, `-r3`, `pl-read2-r3`: D-092's class, ended by LOOP-5 or the budget |
| **C: right, out of steps** (10/10, no regression) | 2 of 28 | `pl-regress-r1`, `pl-viewbad-r1`: budget endings |

**Where the runs end.** 25 of the 28 non-accepted runs have at least two of their last four edits in `sheet/tokens.py`.
**What the model sees.** The digest names the raise site (`unknown name 'A' at position 0 at sheet/tokens.py:81`) and the test
(`test_row_absolute_only`), never the input that failed (`A$1`); the test file says it in one line the model rarely opens.
**EXEC-1 on E15** (`pl-exec`, the snippet offered): called once in three runs (r3, step 6), on `tokenize('$a$1')`, a shape that
already worked; the failing shape was never tried.

**What it does NOT say.** It names where E15's runs fail, not what would fix it: nothing was run with a change. E15 is tagged
as probing "a contract change breaks callers"; on this record it mostly probes the tokenizer branch order (21 runs) and the
contract only in 5.

## D-092: MAP-9's edited-files source on E15 × 3, then E08 and E19 — 2026-10-08 · **instrument met 3/3; E15 1 of 3 accepted (bar 3 not met, the same as `pl-map3`); both losses are tokenizer edit circles before the contract question arose; no harm on E08 and E19**

**Method.** `bench.run --items E15 --hooks prove,minimap --cfg 'minimap_sources=["request","edited"]'` × 3
(`pl-map4-e15-r1..r3`), then `--items E08` and `--items E19` once each with the same arm (`pl-map4-e08-r1`, `pl-map4-e19-r1`);
the defaults in force (`auto_tests`, regression proofs, GREEN-1). Run from the main checkout at `81b4ad2` (owner R-026). The
arm confirmed in each `summary.json` (`cfg: {"minimap_sources": ["request", "edited"]}`) and the line confirmed offline in a
scripted E15 run before the first GPU run. Every run read from its raw record (each step's `output`, `result` and the
prompt's tail in `<item>-work/store.db`).

| run | outcome | the raw record |
|---|---|---|
| e15-r1 | blocked, 9 steps, hidden 3/10, 23 regressions, 66 s | widens `parse_ref` to a 4-tuple at step 2; from step 3 every tail carries `- parse_ref: defined in sheet/refs.py · used by: sheet/sheet.py (5), sheet/parser.py (3), tests/test_e06_refs.py (3)`; step 4's note reads it as callers to adapt ("update sheet.py to unpack 4-tuples"); steps 6–9 circle on the tokenizer (adds `_REF_START`, removes it, adds it again: `_REF` exists, the `tokenize` loop never uses it), LOOP-4 blocks before the caller fix |
| e15-r2 | **accepted**, 19 steps, hidden 10/10, no regression, 166 s | widens at step 2, adapts `sheet.py` (steps 5, 7, 8); the digest at step 9 names `tests/test_e06_refs.py:14` (expects a 2-tuple); reads that test (10) and the E06 regression proof (11), restores the two-value `parse_ref` and adds `parse_ref_full` for the parser (12–14): the right design. The step-10 note cites the red test, not the map line; `pl-map3-r3` was accepted the same way without D-092 |
| e15-r3 | blocked, 17 steps, hidden 7/10, 23 regressions, 138 s | widens at steps 2–3; reads `sheet.py` twice (11–12) without fixing it; opens `tests/test_e06_refs.py` at step 13 to see what `a$1` should tokenize to, not for the contract; steps 15–17 toggle `_ROW_ABS` between `\$?` and `\$`, LOOP-4 blocks |
| e08-r1 | accepted, 4 steps, 6/6, 26 s | the map (5 lines) from step 3; one false caller: `get … used by sheet/tokens.py (1)` is `dict.get` (callers are matched by name) |
| e19-r1 | accepted, 13 steps, 10/10, no regression, 125 s | the map (8 lines and "+k more") from step 2; a recalc-order bug found by the tests and fixed by the model |

**Against D-092's criterion.** (1) The instrument: met in 3/3 (the `parse_ref` line in every tail after the edit of
`sheet/refs.py`). (2) In form 2 of 3 (r2 restored the contract, r3 opened the E06 test), but neither was caused by the map:
r2 followed the red test the digest named, r3 opened it for a tokenizer question. (3) **Not met**: 1 of 3 accepted, as in
`pl-map3`. (4) Informative: every run widened `parse_ref`. No-harm runs: E08 and E19 accepted.

**What it does NOT say.** Three runs per item, so 1 of 3 is not a rate. The two losses ended on a **different class**, the
tokenizer: the model edits the regex definitions in `sheet/tokens.py` and never the `tokenize()` loop that consumes them,
and LOOP-4 ends the run before the contract question gets its turn. D-089 recorded the same tokenizer circles. So this
screening cannot say whether the map would move the contract decision; it says the map does not prevent the tokenizer
circle and does no harm where it was tried.

**Decision.** D-092 stays dark (its bar 3 is not met); adoption, a further measurement, or the tokenizer class is the
owner's call.

## D-091: the arm with the snippet hook on the probe set, `--hooks prove,minimap,snippet` × 3 + regression — 2026-10-08 · **20/24, no accepted run with a regression, regression 11/12; the time bar not met (95 s against 82); the snippet taken up in 10 of 24 runs, in 1 of the 2 runs that reached its state**

**Method.** `bench.run --set probe --hooks prove,minimap,snippet` × 3 (`pl-exec-r1..r3`) and `--set regression` × 1
(`pl-exec-reg-r1`); the defaults in force, including `auto_tests` (D-090, adopted the same day), so **two changes sit on
`pl-map3`'s arm at once**. Criterion fixed in D-091 (two readings). The action confirmed in every step-1 prompt. Every
non-accepted run read from its raw record.

**Result.**

| item | r1 | r2 | r3 | `pl-map3` |
|---|---|---|---|---|
| E06 | ✓ | ✓ | ✓ | ✓✓✓ |
| E08 | ✓ | ✓ | ✗ LOOP-5 at 6: its own shown test file read four times | ✓✓✓ |
| E09 | ✓ | ✗ LOOP-5 at 15: green at 11, six proofs red (`SUM()`), the cause named, `parser.py` read four times, **no snippet** | ✓ six snippets after the fix | ✓✓✓ |
| E11 | ✓ (2 snippets) | ✓ (1) | ✓ (6) | ✓✓✓ |
| E13 | ✓ | ✓ (1) | ✓ | ✓✓✗ |
| E15 | ✓ 25 steps: widened, read E06's test at 7, restored at 12 | ✗ LOOP-4 at 7: an early undo-redo circle, 23 regr. | ✗ LOOP-4 at 15: widened, one snippet on the tokenizer, callers sliced, 33 regr. | ✗✗✓ |
| E16 | ✓ | ✓ | ✓ | ✗✓✗ |
| E19 | ✓ (1 snippet) | ✓ | ✓ | ✓✓✓ |

**20 of 24** (`pl-map3` 19, `pl-inv2` 17), **0 accepted runs with a regression**, median **95.5 s** per accepted item
(`pl-map3` 78.0; bar 82). Regression run **11 of 12**: E17 blocked by LOOP-5 at step 5 (its own shown test file read
four times, the E08 r3 shape), every other item green. `pl-exec-r1` is the first full probe-set run on record (8 of 8).

**Against the bars.** (1) met. (2) met: 20 of 24. (3) met: 11 of 12, no accepted run with a regression. (4) **not met:**
95.5 s. The seconds per step are nearly the same (7.5 against 7.1), the accepted runs take more steps (median 14 against
12): 19 snippet calls across the three runs and more confirm runs; `auto_tests` fired 45 times, each a sandbox run inside
a step. **Which of the two changes costs the time is not separable from this run**; a run with one change at a time is.
(5) the instrument: **two runs reached the state** (acceptance green, a proof red). E09 r2 did not call the snippet,
named the cause, and stalled on reads. E09 r3 fixed the parser first (step 7) and then ran six snippets confirming
`parse("SUM()")` gives `Call(name='SUM', args=())` and `calc("SUM()")` gives 0, before a green run; the snippet served
as the check the model wanted, after the edit, not as the trace before it. (6) E09 against `pl-map3`: 3 of 3 there, 2
of 3 here. Elsewhere the model used the action unprompted in 8 more runs: to see a tokenizer's output, to run the
pipeline before the tests (E11 r1 found a missing helper that way), to ask whether a method exists (E19 r1).

**Read in full, beside the bars.** The misses are the known classes: E15 × 2 (the widened contract; the accepted r1 is the
second run on record to restore it after reading E06's test), E08 and E17 (the read groove on a shown test file, the
inventory in the prompt, LOOP-5 ending it), E09 r2 (the proof-detail state, the one the snippet is for, with the snippet
not taken). **D-090 at scale:** 45 firings on the probe set and the regression run, red digests in most; the model went
on with its plan or fixed the named name next; no run shortened or lengthened by it that the record can attribute.

**Decided.** The arm with the snippet hook is **not adopted**: bar 4 failed and the gain (20 against 19) is within the
sample. The snippet is taken up by this model, which was the open question, and in the one state it was built for it
came after the fix, not before. **Stays dark.** The time needs one change at a time: the owner's call (HANDOVER).

## D-091: EXEC-1 `run_snippet`, E16 × 3 + E14 × 1 — 2026-10-08 · **the action was offered in every prompt and never called (0 of 4 runs); the red-proof-after-green state did not arise; no harm; unmeasured on its class, stays dark**

**Method.** `bench.run --items E16 --hooks prove,minimap,snippet` × 3 (`pl-exec-e16-r1..r3`) and `--items E14` × 1
(`pl-exec-e14-r1`) as the no-harm run; the defaults carry regression proofs, GREEN-1 and, since D-090's adoption,
`auto_tests`. Criterion fixed in D-091 before the build. The action confirmed in every step-1 prompt
(`- run_snippet(code: string): run a few lines of Python against the workspace …`), the hook in each `summary.json`.
Every run read from its raw record.

**Result.**

| run | `run_snippet` calls | red proof after a green acceptance | end | hidden |
|---|---|---|---|---|
| `pl-exec-e16-r1` | 0 | never: a `sheet.py` edit at step 12 put a method outside the class, every test red on `_resolve`, the file read and the same tests run three times | blocked, LOOP-5 at 17 | 3/9, 28 regr. |
| `pl-exec-e16-r2` | 0 | never: green at the first `run_tests` (step 16) | accepted, 17 steps | 9/9 |
| `pl-exec-e16-r3` | 0 | never: green at the first `run_tests` (step 10) | accepted, 11 steps | 9/9 |
| `pl-exec-e14-r1` | 0 | never: green at the harness's run (step 3) | accepted, 5 steps, GREEN-1 | 10/10 |

**Against D-091's bars.** (1) **uninformative in all four runs:** no run reached the state the action is for (a red
proof with the acceptance green), so whether the model would call it there is not measured. (2) met in number, 2 of 3
accepted with 9/9 and no regression (`pl-map3` 1 of 3), but the misses it would have changed did not occur and the one
miss is another class (a broken edit, then a read stall). (3) met trivially: no snippet calls. **No harm shown:** the
extra action in the schema did not change the runs' shape; E14 as in `pl-auto`.

**Read in full, beside the bars.** The model never chose the action, in four runs where it did not need it; the
criterion's bar 1 was written for that and says so. Whether it picks the action up when a proof is red is the open
question, and only a run that reaches that state answers it: the probe set with the hook, or E16/E19 runs until one
does. **D-090's red case appeared here for the first time**, seven times across the E16 runs (`auto_tests` fired with
a red digest at steps 5 and 8 of r1, 5, 8 and 11 of r2, 3 and 6 of r3): each time the digest named the missing piece
(`'Sheet' object has no attribute 'copy'`, `name '_shift_formula' is not defined`) and the model continued its plan
or fixed the named name next; no run was shortened or lengthened by it that three runs can show, and no harm.

**Decided.** D-091 **built, screened, unmeasured on its class; stays dark**, the criterion unchanged. Next: the owner's
call (HANDOVER).

## D-090: LOOP-3 as `auto_tests`, E14 × 3 — 2026-10-08 · **the harness ran the tests at the third edit in 3/3, green each time; 3/3 accepted in 5 steps; the red case did not arise, no harm shown**

**Method.** Owner's method, the item that carried the class alone. `bench.run --items E14 --hooks prove,minimap --cfg
auto_tests=true` × 3 (`pl-auto-e14-r1..r3`; the defaults carry regression proofs and GREEN-1). Criterion fixed in D-090
before the build. The flag confirmed in each `summary.json` (`cfg: {auto_tests: true}`), the harness's run in each
run's third edit result (`guards.auto_tests` 1). Every run read from its raw record.

**Result.**

| run | edits before the harness ran | the harness's digest | the model's next step | end | hidden |
|---|---|---|---|---|---|
| r1 | 3 (the third fixed the unreachable ROUND block) | exit 0, 50 + 6 + 71 green | "all tests already pass per the harness run after step 3", two confirm runs, GREEN-1 | accepted, 5 steps, 34 s | 10/10 |
| r2 | 3, the same shape | all green | one confirm run, `done` | accepted, 5 steps, 31 s | 10/10 |
| r3 | 3, the same shape | all green | one confirm run, `done` | accepted, 5 steps, 29 s | 10/10 |

**Against D-090's bars.** (1) met: every third untested edit's stored result carries the digest, no run has more than
three edits between test results. (2) met: 3 of 3 accepted, hidden 10/10, no regression (`pl-map3-reg-r1` had E14 blocked
after 13 untested edits; `pl-inv2-reg-r1` accepted it in 14 steps). (3) read: **all three are uninformative about the
red case.** Each run's third edit was the fix that made ROUND reachable, so the harness's run was green and the digest
told the model nothing a `run_tests` would not have; the model's reaction is one or two confirm runs (GREEN-1 took one).
The 13-edit run of `pl-map3-reg-r1` began after a red proof at step 13 and never recurred here; whether a red digest
at the third untested edit shortens such a run is not measured. No harm shown: the mechanism cost one sandbox run per
run and no steps.

**Decided.** D-090 **measured on its item, no harm, the targeted case unseen**. **Adopted as the default** (owner, Q10 a,
same day) on the no-harm evidence; the red case is read from the next probe-set run. LOOP-3 is built.

## D-088: the adopted arm on the probe set, `--hooks prove,minimap` × 3 + regression — 2026-10-08 · **all four bars met; 19/24, E19 3/3, no accepted run with a regression; regression 11/12**

**Method.** `bench.run --set probe --hooks prove,minimap` × 3 (`pl-map3-r1..r3`) and `--set regression --hooks prove,minimap`
× 1 (`pl-map3-reg-r1`); the defaults of D-079 (budget 20 + 2 per goal), D-080 (regression proofs) and D-086 (GREEN-1) in
force, confirmed in each `summary.json`; the mini-map confirmed in the step-1 prompts. Criterion fixed in D-088 before the
run (D-080's four bars at `pl-inv2`'s level). Every non-accepted run read from its raw record (`steps.output`, `prompt`).

**Result.**

| item | r1 | r2 | r3 | `pl-inv2` |
|---|---|---|---|---|
| E06 | ✓ | ✓ | ✓ | ✓✓✓ |
| E08 | ✓ | ✓ (GREEN-1) | ✓ | ✓✓✓ |
| E09 | ✓ | ✓ | ✓ | ✓✓✓ |
| E11 | ✓ | ✓ | ✓ | ✓✓✓ |
| E13 | ✓ | ✓ | ✗ LOOP-4 at 6, hidden 1/10 | ✓✗✗ |
| E15 | ✗ LOOP-5 at 18, 8/10, 1 regr. | ✗ LOOP-5 at 10, 7/10, 23 regr. | ✓ (GREEN-1) | ✓✗✗ |
| E16 | ✗ LOOP-5 at 27, hidden 9/9, one proof red | ✓ | ✗ LOOP-5 at 25, 8/9, one proof red | ✓✓✓ |
| E19 | ✓ | ✓ | ✓ | ✗✗✗ |

✓ = accepted, every hidden test green, no regression. **19 of 24** (`pl-inv2` 17), **0 accepted runs with a regression**,
median **78.0 s** per accepted item (`pl-inv2` 60.4; bar 82). Regression run **11 of 12**: E14 blocked by LOOP-4 at step
29 (hidden 7/10, no regression), every other item green; `pl-inv2-reg-r1` was 11 of 12 with E17 blocked, E17 is green here.
GREEN-1 fired twice (r2 E08, r3 E15), both on a green "confirm" repeat, both correct.

**Against the bars.** (1) met: no accepted run carries a hidden regression. (2) met: 19 of 24. (3) met: 11 of 12, no accepted
run with a regression. (4) met: 78 s, under 82, but 18 s above `pl-inv2`; the mini-map adds one block to the first prompt
and the accepted runs took more steps on average (E09 r2 17 steps, E13 r2 26), which three runs cannot separate from the sample.

**Read in full.**
- **E19 3 of 3** (7, 10 and 12 steps): the mini-map's own item; the "check other test files" note does not occur. With
  the two screening rounds, E19 is 7 of 9 since the mini-map against 0 of 3 before.
- **E15 1 of 3**, the class of D-089 unchanged: r1 widened `parse_ref` at step 2, sliced the callers in `sheet.py`, then
  identical no-op edits on the tokenizer; r2 widened it at step 3, named the cause after the first test run and read
  `refs.py` four times byte-identically. **The accepted r3 is the comparison:** it widened `parse_ref` the same way at step
  6 and sliced the callers, but at step 14 it read `tests/test_e06_refs.py`, restored the two-value return at step 15 and
  moved the flags into the parser at step 16; the failing runs never opened that file.
- **E16 1 of 3, both misses right by the hidden tests** (9/9 and 8/9) with one proof red each (r1 "a range's endpoints
  shift independently", r3 "every relative part shifts by the offset"): the model read the proof and `sheet.py`, could not
  see the defect, and ran the same tests four times until LOOP-5. The proof-detail class with the verdict in view
  (D-088's E19 misses, PROVE-1's territory); GREEN-1 does not apply while a proof is red.
- **E13 r3**: LOOP-4 at step 6, an edit and then two edits each restoring an earlier file state before the tokenizer work
  was done, the undo-redo shape of `pl-inv2-r3`.
- **E14 (regression run)**: visible tests green at step 13, the proof "ROUND(1234, -2) = 1200" red, then thirteen edits
  on `functions.py` without a test run (the LOOP-2 notice ignored each time, D-029) and two circles; the model could not
  construct the quantum for a negative digit count. Model-side; in `pl-inv2-reg-r1` the same item passed at step 14.

**Decided.** The arm `--hooks prove,minimap` is **measured on the probe set with all four bars met** and is the level to
compare against from now (`pl-map3`). The remaining classes, each with its item: the proof detail with the verdict in view
(E16 × 2, E14, E19 in D-088), the widened contract (E15 × 2, D-089), the early undo-redo circle (E13), and edits without a
test run between them (E14: 13, E15 and the `pl-contract` runs: 5 to 8; the LOOP-2 notice is ignored). Next: the owner's call.

## D-089: CONTRACT-1 at the write, E15 × 3 — 2026-10-08 · **the line is in every widening edit's result (3/3) and is read; the model adapts the callers instead of keeping the contract; 0/3 accepted; stays dark**

**Method.** Owner's method, the failing item alone. `bench.run --items E15 --hooks prove,minimap,contract` × 3
(`pl-contract-e15-r1..r3`, the defaults: regression proofs, GREEN-1, budget 20 + 2 per goal). Criterion fixed in D-089
before the build. The arm confirmed in each run's `summary.json` (`hooks`, `regression_proofs: true`), the mini-map in
every step-1 prompt, the contract line in the stored result of every edit that widened `parse_ref` and in the prompt of
the step after it. Every run read from its raw record (`steps.output` and `prompt`).

**Result.**

| run | `parse_ref` widened at | the line | reaction | end | hidden | regr. |
|---|---|---|---|---|---|---|
| `pl-contract-e15-r1` | step 2 | in the result | step 5: "parse_ref now returns a 4-tuple but sheet/sheet.py calls it expecting (col, row). I need to fix all callers in sheet.py"; step 6 patches `sheet.py` (`parse_ref(ref)[:2]`) | blocked, LOOP-4 at 16 (two circles on `tokens.py`, 7 edits without a test run) | 8/10 | 33 |
| `pl-contract-e15-r2` | step 2 | in the result | step 7: "Now that parse_ref returns a 4-tuple, these will break. I need to fix all call sites in sheet.py"; steps 7 and 8 patch `sheet.py` | blocked, LOOP-5 at 17 (seven identical no-op edits on `tokens.py` after the only test run at 9) | 8/10 | 1 |
| `pl-contract-e15-r3` | step 11 | in the result | none: the next five steps are identical no-op edits on `tokens.py` | blocked, LOOP-5 at 16 | 7/10 | 23 |

**Against D-089's bars.** (1) **met**, the instrument works: in all three runs the line is in the widening edit's stored
result and in the next prompt; `edit_lines` 1 per run. (2) **not met:** all three runs end by a guard with E06's
`parse_ref` regression red. (3) **not met:** 0 of 3 accepted (`pl-inv2`: 1 of 3). The after-accept veto never fired:
no run reached acceptance (`vetoes` 0).

**Read in full.** The line is read: in r1 and r2 the model's next note restates it and it acts within three steps. But it
acts in the direction the line's content suggests, **a list of callers to adapt**: it slices the 4-tuple at every call
site in `sheet.py` and never visits `sheet/parser.py` or `tests/test_e06_refs.py`, both named. Nothing in the line says
that a test the model cannot change asserts the two-value shape; the regression proof says that at test time, and r2 saw
it at step 9 and still returned to the tokenizer. The step-2 design choice itself (widen `parse_ref` rather than keep it
and add a sibling, the choice of 20 of 28 earlier runs) is unchanged by the line in 3 of 3. All three endings are on
the tokenizer, not on `refs.py` as in `pl-inv2`: edit circles and identical no-op edits with 5 to 8 edits between test
runs, the LOOP-2 notice ignored each time (D-029's class). Whether patching the callers early is what led into the
tokenizer circle cannot be said from three runs; `pl-inv2-r3` circled on the tokenizer too, without the line.

**Decided.** D-089 **measured, not adopted; the hook stays dark.** The mechanism is correct as an instrument and closes
D-068's limits entry (return arity from the body); its effect on this model is to hand it a caller list it patches. The
E15 class is restated from the record: *the model widens a public contract and adapts the callers*; what it never sees
before the edit is that the two-value shape is a stated rule of E06 with a test behind it. The next step is the owner's
call (HANDOVER).

## D-088: MAP-9 the mini-map, E19 × 3 (twice) and E08 × 3 without the inventory — 2026-10-08 · **the search class is gone; E19 0/3 → 4/6; bar 3 not met on the default arm; INV-1 stays**

**Method.** Owner's method, the failing item alone. `bench.run --items E19 --hooks prove,minimap` × 3, first by accident
without regression proofs (`pl-map-e19-r1..r3`: the CLI's store-true flag overrode the adopted default, found in the digests,
fixed, EXPERIMENTS below), then on the default arm (`pl-map2-e19-r1..r3`); then `--items E08 --hooks prove,minimap
--cfg list_roots=[]` × 3 (`pl-map2-e08-r1..r3`). Criterion fixed in D-088. The mini-map confirmed in every step-1 prompt.

**Result.**

| run | step 1 | end | hidden | what the raw record shows |
|---|---|---|---|---|
| `pl-map-e19-r1..r3` (no regression proofs) | write, write, write | 3 accepted | 10/10 × 3 | 6, 7 and 17 steps; r3 fixed a self-reference bug and a syntax error on its own |
| `pl-map2-e19-r1` | read own test, then edit at step 2 | blocked, LOOP-4 at 17 | 5/10 | the proof g6 ("ties by row, then column (A1 before B1 before A2)") red; the digest showed the rule, expected and actual lists and the location at steps 10 and 15, identically; the model flipped the heap key twice without changing the output: an edit circle with the verdict in view |
| `pl-map2-e19-r2` | edit | blocked, LOOP-5 at 7 | 7/10 | the proof g1 red: `dependents` through a range (`SUM(A1:A2)`), a stated detail missed; reads, then identical test runs |
| `pl-map2-e19-r3` | read own test, proofs twice, then edit at step 4 | accepted | 10/10 | 8 steps |
| `pl-map2-e08-r1` (no inventory) | read `tests/test_e07_sheet.py` (named by the map), tests, then its own test × 4 | blocked, LOOP-5 at 7 | 2/6 | the note "check if there are other test files that might …" is back without the inventory |
| `pl-map2-e08-r2`, `-r3` | write | accepted | 6/6 × 2 | r3 three identical no-op writes before a green run |

**Against D-088's bars.** (1) met: no E19 run ends on repeated reads with a "check other test files" note; the note that
ended E19 three times in `pl-inv2` does not occur in any of the six runs. (2) met: both read-branch runs edited within
three steps of the read (steps 2 and 4), where `pl-inv2`'s read branch never edited. (3) **not met on the default arm:**
1 of 3 accepted (3 of 3 on the first arm; 4 of 6 overall, against 0 of 3 before). The two default-arm misses are stated
details of the proofs (ties by row, dependents through a range), the project's main class, and a guard ending; not the
question the mini-map answers. **E08 without the inventory: 2 of 3**, and the read-branch run asked for "other test
files" again: the inventory's question ("which test files exist") is not the mini-map's ("who uses this name"), so
**INV-1 stays** beside MAP-9 as the criterion said; the overlap is recorded, not resolved.

**Read in full.** The mini-map removed the one class it was built for and moved E19 from 0/3 to 4/6; what remains on E19
is the proof-detail class with the verdict fully visible. The first E19 screening is a second instance of "the offline
check bypassed the CLI": the flag's argparse default overrode the adopted `BenchOptions` default; now the CLI takes its
defaults from `BenchOptions`, records the effective value, and a test pins it.

**Decided.** MAP-9 is in the measurement arm from now (owner, 2026-10-08, Q1 a: `--hooks prove,minimap` on every probe-set and
regression run); INV-1 stays.
Next on E19's remaining class: nothing new to build; it is PROVE-1's own territory. Next build: the contract check with
return arity for E15 (D-068's limits list), screened on E15 alone.

## D-080: PROVE-1b, earlier items' proofs as regression proofs, probe set × 3 + regression screening — 2026-10-08 · **all four bars met; 17/24, no accepted run with a regression**

**Method.** `bench.run --set probe --hooks prove --regression-proofs --cfg green_repeat_done=true`, 3 runs
(`pl-inv2-r1..r3`), plus `--set regression` once (`pl-inv2-reg-r1`); the code of D-082 (full check output, `supersedes`),
D-083 (the test digest with locations), D-084 (the test inventory), D-086 (GREEN-1 on, owner's call); criterion fixed in
D-080. Before the first run: the flag and the inventory line confirmed in E08's step-1 prompt offline, bytecode cleared.
Readout: every non-accepted run's raw record (`steps.output`, `steps.prompt`), then `spikes.p0.view_report pl-inv2`.

**Result.**

| bar | result |
|---|---|
| 1 no accepted run with a hidden regression | **met**: 0 of 17 accepted probe runs and 0 of 11 accepted regression runs carry one (BUDGET-1 had E13 r2 with two, E12 with seven) |
| 2 fully right ≥ 17/24 | **17/24** (baseline 9, PROVE-1 13, +VIEW-1 14, +LOOP-5 16, BUDGET-1 17): the level of BUDGET-1 with the regression class gone |
| 3 the regression run's 3/3 items stay green | **met**: E01–E05, E07, E10 fully right; E12, E14, E18, E20 also; E17 (a one-run item, accepted in the three earlier screenings) blocked, read below |
| 4 median seconds per accepted item ≤ 82 | **60.4 s** probe set (BUDGET-1: 74.3), 21.2 s regression set |

| Item | BUDGET-1 (D-077) | PROVE-1b |
|---|---|---|
| E06, E09 | ✓✓✓ | ✓✓✓ |
| E08 | ✓✗✓ | ✓✓✓ (r1 ended by GREEN-1: a green "confirm" repeat taken as done) |
| E11 | ✗✓✓ | ✓✓✓ |
| E13 | ✓✗✓ | ✓✗✗ (r2: a quoting error in its own tokenizer line, the digest named `tokens.py:47`, the model read the line four times and did not see it; r3: an undo-and-redo edit pair, LOOP-4 at step 3 before any test) |
| E15 | ✓✓✗ (r3 accepted with 23 regressions) | ✓✗✗ (both: the `parse_ref` contract trap, hidden 10/10 with one E06 regression, **caught by the regression proofs** and named in the model's notes, then identical reads until LOOP-5; blocked, never accepted broken) |
| E16 | ✓✗✓ | ✓✓✓ |
| E19 | ✗✓✗ | ✗✗✗ (all: reads of shown files, "check if there are any other test files that might reference these methods", LOOP-5 at step 5) |

**Read in full.**
- **The regression class is gone**, which is what the mechanism was built for: E15's broken earlier rule went red in the
  regression proofs in both failing runs, the model's notes quote the proof's sentence, and the item was blocked instead of
  accepted broken. No false red anywhere: the regression proofs exited 0 in every run where nothing was broken (38 to 105
  goals), including E13's start state where E01's superseded rule is left out (D-082).
- **GREEN-1 fired once, correctly** (r1 E08, step 4: fully green at step 3, "re-run to confirm before finishing", taken as done,
  6/6); without it that run would have been LOOP-5's next ending of a right item. Once more in the regression run.
- **E19 is one class, three times:** the model wants to find which other tests reference the new methods; nothing references
  them yet, no action searches, and it re-reads shown files until the guard ends it. The designed answer is the mini-map
  (MAP-9): the symbols the item touches and who uses them, before step 1. Approved to build dark and screen on E19 alone.
- **E17 (regression run):** four identical `write_file` calls with content the file already had, each answered "nothing
  changed", while the note says "update evaluate.py's `_call`": the identical-edit class (E15 in `pl-inv-r1`), on an item
  accepted in the three earlier screenings. Model-side, counted.
- **E13 r3** opens a guard question: an undo of step 1 and a redo of it are two circles by LOOP-4's definition, and the run ended at
  step 3 with no test run. Recorded as open, not changed.
- Time fell (74 → 60 s) because the digest replaced long dumps and E08/E19's grooves end in 30 s.

**Decided.** D-080's criterion is met. Adoption of `--regression-proofs` and GREEN-1 as defaults is the owner's call
(recorded in D-080 / D-086 when made). Next: MAP-9 built dark, screened on E19 × 3, then E08 × 3 with the mini-map and
without the inventory (one mechanism per question); then the contract check with return arity for E15's class.

## D-084: INV-1 test inventory, E08 isolated × 3 (+ probe set × 1 on D-083 alone) — 2026-10-07 · **screening passed; the probe set is next**

**Method.** Owner's method: the failing item alone. `bench.run --items E08 --hooks prove --regression-proofs` × 3, first on the
D-083 code as part of `pl-regress3-r1` (probe set, 4/8), then with the inventory (`pl-inv2-e08-r1..r3`; the first take
`pl-inv-e08-r1..r3` is void, see below). Criterion fixed in D-084. Readout: the raw record per run (`steps.output`, `steps.prompt`).

**Result.**

| run | step 1 | branch | end | hidden |
|---|---|---|---|---|
| `pl-regress3-r1` E08 (before INV-1) | read own test | "check what other tests exist" → `run_tests` × 4 identical | LOOP-5, step 5 | 2/6 |
| `pl-regress3-r1` E19 (before INV-1) | read own test | "check for any other test files" → `run_tests` × 3 identical | LOOP-5, step 5 | 0/10 |
| `pl-inv2-e08-r1` | write `sheet.py` | uninformative | accepted, 3 steps | 6/6 |
| `pl-inv2-e08-r2` | read `tests/test_e07_sheet.py` (named by the inventory), twice | first edit at step 3 | accepted, 5 steps | 6/6 |
| `pl-inv2-e08-r3` | write `sheet.py` | uninformative | accepted, 3 steps | 6/6 |

**Read in full.**
- Bars 1 and 3 of D-084 hold (no LOOP-5; 3 of 3 accepted, 6/6, no regression). Bar 2 holds for the one run that took the
  read branch: the model's "check the existing sheet tests" now has a named target and it reads it.
- **The first take was void:** all three prompts lacked the inventory line. `breakcheck.py` had swapped `if names:` for
  `if False:` (same length) and restored the file within the same second; Python kept the stale bytecode. Found by reading
  the step-1 prompts before concluding anything. It was also 3 of 3 accepted (run 1 escaped two identical `run_tests` by
  reading the shown test file), so the isolated runs alone cannot separate the inventory from the sample at temperature 0.3.
- `pl-regress3-r1` on the digest alone: 4/8 (E06, E09, E11, E16); E08 and E19 the inventory class; E13 an edit circle
  (toggling one dictionary entry, two identical-text edits, LOOP-4 at step 7, no test run); E15 the `parse_ref` contract
  trap (33 regressions, LOOP-4). Recorded, not a PROVE-1b measurement: the code changed again after it.

**Decided.** INV-1 stays on (`list_roots=["tests"]` in the bench; the product's default is empty until the planner sets
it). PROVE-1b's measurement runs on this code as `pl-inv-r1..r3` plus the regression run, criterion D-080 unchanged.

## D-083: PROVE-1b second attempt, probe set × 2 — 2026-10-07 · **no measurement: the model never saw the proof verdicts; fixed (digest)**

**Method.** `bench.run --set probe --hooks prove --regression-proofs` on the D-082 code, two runs (`pl-regress2-r1`, `-r2`);
criterion D-080. Stopped before run 3 and the regression run after the owner demanded evidence for "the model failed".

**Result.** r1 4/8 (E06, E11, E13, E16), r2 5/8 (E08, E13, E15, E16, E19); no accepted run with a hidden regression; the
regression proofs exited 0 wherever nothing was broken (no false reds, 38 to 105 goals) and 1 in E15 r1 with three real ones.

| r1 item | End | Hidden | What the raw record shows |
|---|---|---|---|
| E08 | blocked, step 5 | 2/6 | four byte-identical `run_tests` (48 tokens each), note: "check all existing tests to understand what must stay green"; the prompt lists one of eight test files, offers no listing, and the result it got back is below |
| E09 | blocked, step 13 | 9/11 | five `run_tests` after the last edit, the notes reason about proof g2 but never name a visible failure line |
| E15 | blocked, step 21 | 9/10, 3 regr. | `parse_ref` changed, three callers broke (E06, E08, E09); regression proofs red from the first test run, the model read the same test file three times |
| E19 | blocked, step 12 | 5/10 | `read_part` groove on `sheet.py`; 5 of 6 proofs red |
| r2 E09 | blocked, step 20 | 10/11 | note at steps 9 to 20: "The proof tests show exit 1 but the output is cut off", then reads to guess |

**Read in full.**
- **What the model saw of a test result:** 750 + 750 characters of one text (acceptance + proofs + regression output); E08 r1
  step 2 saw its own test erroring, "… [715715 chars cut] …", and the regression tail "Ran 38 tests … OK". No proof verdict.
- **How often, across the whole series** (every product-loop test run with red proofs):

  | family | red test runs | all red proof names visible | none visible |
  |---|---|---|---|
  | pl-prove | 50 | 7 | 23 |
  | pl-view5 | 42 | 10 | 10 |
  | pl-budget | 47 | 4 | 10 |
  | pl-regress2 | 30 | 0 | 23 |

- The 717 KB: E08's acceptance output is 284 KB of RecursionError tracebacks (the cycle tests before cycle detection, 4,927
  stack lines), the proofs 426 KB. Model-visible size was unchanged by D-082 step 1; the stores were not (E08 jsonl 2.97 MB).
- Temperature is 0.3 (`run.py`); identical prompts give identical answers, and LOOP-5 ends them.

**Decided.** D-083: a digest built by code replaces the clipped dump; the history keeps test results whole; the store gets the
digest. Both runs stay in `runs/p0/` as records; PROVE-1b is measured again as `pl-regress3` under D-080's unchanged criterion.
Open and not built: a test inventory under "Current files". Lesson recorded as the owner's rule: the step list is not the record.

## D-082: PROVE-1b first run, probe set × 1 — 2026-10-07 · **invalid: two harness defects, both fixed; no measurement**

**Method.** `bench.run --set probe --hooks prove --regression-proofs` (defaults of D-079), one run (`pl-regress-r1`);
criterion in D-080. The second and third runs and the regression run were not started: the first run was read in full
before continuing. Readout: `spikes.p0.view_report pl-regress`, the per-step summary from `E*.jsonl`.

**Result.** 0 of 8 accepted; hidden tests green in 6 of 8; the regression proofs' own exit code 0 in every
`run_tests` of E08 and E11.

| Item | End | Hidden | Own goals | Cause from the trace |
|---|---|---|---|---|
| E08 | blocked | 6/6 | 4/4 | harness (1): 6 `done` vetoes with everything green, then the stall guard |
| E11 | budget | 8/8 | 6/6 | harness (1): 12 vetoes, everything green |
| E15 | budget | 10/10 | 4/4 | harness (1) + (2) |
| E19 | blocked | 10/10 | 6/6 | harness (1) + (2) |
| E13 | to_plan | 10/10 | not checked | harness (2): after adding `&`, E01's "any other character raises" went red; the model read the proof and handed back |
| E06 | blocked | 9/9 | 6/7 | model: `test_g6_resolver` unproven (the known E06 class), then a read stall |
| E09 | blocked | 10/11 | none | model: acceptance never green, then a read stall |
| E16 | blocked | 0/9 | none | model: acceptance never green, then a read stall |

**Read in full.**
- **(1) The veto parsed clipped output.** `run_in_sandbox` cut every output to 6,000 characters in the middle; the
  `prove` hook parsed that text for one status line per regression goal. The printout grows with the item (E06
  4,066 chars and fine; E08 6,670; E11 9,976; E13 11,557; E15 14,791; E16 15,717; E19 20,058): every status line in
  the cut read as a broken earlier rule. Verified directly: the parser finds 38 of 38 statuses in E08's real output
  and 33 of 38 in the clipped text recorded at step 4, missing exactly the five the veto named.
- **(2) A superseded rule.** On the untouched start states (rebuilt offline), E01's `test_g4_other_characters_raise`
  is red for E15, E16 and E19: E13 made `&` the concatenation operator. E13 itself must break it.
- The three model failures are the known classes (E06's resolver; E09 and E16 never reach a green acceptance and
  end in a read stall); they say nothing new about PROVE-1b.

**Decided.** D-082: output is clipped at the reader, never in the data path (test with 80 green regression goals,
break check `D-082-full-output`); `supersedes` in `items.toml`, applied by the installer and proven green on every
start state by `bench.check` (break check `D-082-supersedes`). PROVE-1b is measured again under D-080's unchanged
criterion; `pl-regress-r1` stays in `runs/p0/` as the record of the defect, not as a result.

## D-077: BUDGET-1, the budget follows the goals, probe set × 3 + regression screening — 2026-10-07 · **all four bars met; 17/24**

**Method.** `bench.run --set probe --hooks prove --budget-per-goal 2` (base 20 + 2 per proof goal: E06/E13 34, E16 40,
E19/E11 32, E15/E08 28), 3 runs (`pl-budget-r1..r3`), plus `--set regression` once; defaults of D-076 (whole view,
LOOP-5 at 3). Criterion fixed in D-077. Readout: `spikes.p0.view_report pl-budget`.

**Result.**

| bar | result |
|---|---|
| 1 no run right but out of steps | **met**: zero budget endings in 24 runs (every non-accepted run was ended by a guard) |
| 2 fully right ≥ 16/24 | **17/24** (baseline 9, PROVE-1 13, +VIEW-1 14, +LOOP-5 16) |
| 3 regression 3/3 items green | **met**: E01–E05, E07, E10 all fully right; E12 and E14 (one-run items) failed |
| 4 median s per accepted ≤ 82 | **74.3 s** (+36 % over the baseline's 54.8) |

| Item | +VIEW-1+LOOP-5 (D-075) | BUDGET-1 |
|---|---|---|
| E06 | ✓✓✓ | ✓✓✓ |
| E08 | ✓✓✓ | ✓✗✓ (r2: LOOP-5 at step 9, seven identical `run_tests`) |
| E09 | ✓✓✗ | ✓✓✓ |
| E11 | ✗✓✓ | ✗✓✓ (r1: LOOP-5 at 13) |
| E13 | ✗✗✗ | ✓✗✓ (r2: accepted 10/10 with 2 E07 regressions, 24 steps) |
| E15 | ✓✓✗ | ✓✓✗ (r3: LOOP-4, 23 regressions, the `parse_ref` trap) |
| E16 | ✗✗✓ | ✓✗✓ (r2: LOOP-5 at 11) |
| E19 | ✓✓✓ | ✗✓✗ (r1: LOOP-5 at step 5, three identical reads, 0 edits; r3: LOOP-4 with 9/10) |

**Read in full.**
- **The out-of-steps class is gone:** E13, twice at the budget with everything green under D-075, is accepted in r1
  and r3 (18 and 20 steps on a budget of 34) and in r2 at step 24. E18 (regression) accepted 6/6.
- **Every non-accepted run is a guard ending, six of them:** LOOP-5 ended four grooves (E19 r1 at step 5 after three
  identical reads and no edit, E08 r2 at 9 after seven identical `run_tests`, E16 r2 at 11, E11 r1 at 13) and LOOP-4
  ended two circle runs (E15 r3 with 23 regressions; E19 r3 with 9/10, the self-reference goal). Grooves start
  early and the guard ends them in half a minute instead of three; the item then has no second attempt in the
  benchmark, which it would have in the product (a blocked item goes back to planning, D-029). A measured retry of
  a blocked run is a candidate (RETRY-1), not built.
- **Accepted with earlier items broken, the regression class:** E13 r2 (hidden 10/10, E07's `test_propagation` and
  `test_text_in_arithmetic` red) and E12 (regression run: blocked with 7 regressions in E09). The current item's
  proofs are green and the visible tests of earlier items pass, but a stated rule of an earlier item is broken.
  The earlier items' proof files exist and would have caught both; installing them as regression proofs
  (PROVE-1b) is the cheapest candidate for this class, fair by construction (they come from the requests).
- E14 (regression run): LOOP-4 with hidden 10/10 and the proof `test_g5_arity` red (`ABS()` gives `#DIV/0!` instead
  of `#VALUE!`), the model circling on it: a proof naming a stated detail the model could not fix in 11 steps.
- Time rises with the budget on the items that use it (E19 r2: 325 s, 8 `read_part` calls, accepted 10/10).

**Reading.** The budget rule does what it was built for and nothing broke; 17/24 is the new best. What remains
is split: grooves ended early by the guard (a retry question), earlier items' stated rules broken under a green
current item (regression proofs), and the known E15 contract trap (the contract hook, dark). Adoption: the owner's.

## D-075: VIEW-1 (corrected) + LOOP-5 on, probe set × 3 + regression screening — 2026-10-07 · **best result so far; bars 2–4 met; bar 1 met on grooves, its step-count proxy was wrong**

**Method.** `bench.run --set probe --hooks prove --cfg file_view=whole --cfg stall_repeats=3`, 3 runs (`pl-view5-r1..r3`),
plus `--set regression` once (`pl-view5-reg-r1`); the criterion of PLAN.md §10.6 VIEW-1 step 4, fixed in D-075.
(A first attempt ended in 36 `error` runs of 0.2 s: the API server was down after the reboot; discarded, and
`bench.run` now refuses to start without a reachable server.) Readout: `spikes.p0.view_report pl-view5`.

**Result.**

| Item | baseline | PROVE-1 | + VIEW-1 | + VIEW-1 + LOOP-5 |
|---|---|---|---|---|
| E06 | ✗✗✗ | ✓✓✓ | ✓✓✓ | ✓✓✓ |
| E08 | ✗✓✓ | ✓✓✓ | ✗✓✗ | ✓✓✓ |
| E09 | ✗✓✓ | ✓✓✓ | ✗✗✗ | ✓✓✗ |
| E11 | ✗✓✗ | ✓✓✗ | ✓✓✓ | ✗✓✓ |
| E13 | ✗✗✗ | ✓✗✗ | ✓✓✓ | ✗✗✗ (budget 10/10, budget 10/10, LOOP-5 at step 12) |
| E15 | ✗✓✓ | ✗✗✗ | ✓✗✗ | ✓✓✗ (LOOP-5 at step 13) |
| E16 | ✗✗✓ | ✗✗✗ | ✓✓✓ | ✗✗✓ (accepted 6/9 with proofs 8/8; budget) |
| E19 | ✗✗✓ | ✓✗✗ | ✗✗· | **✓✓✓** |

| bar | result |
|---|---|
| 1 grooves end early | no run repeats a step more than 3 times (max 3): **met**; LOOP-5 ended two grooves (E13 r3 at step 12, E15 r3 at step 13); the proxy "non-accepted runs < 10 steps on median" **failed** (median 20) |
| 2 no loss, ≥ 14/24 | **16/24** (baseline 9, PROVE-1 13, VIEW-1 14) |
| 3 regression, no 3/3 item fails | **met**: E01–E05, E07, E10 all fully right; E18 (a one-run item) ended at budget with hidden 9/9 and every proof green at step 20 |
| 4 time ≤ 82 s | **67.9 s** per accepted item (+24 %); regression +16 % |

**Read in full.**
- **The grooves are ended by the guard, as designed:** E13 r3 (three identical `run_tests`) and E15 r3 (three identical
  no-op `replace`) end at steps 12–13 instead of 20; both were genuinely stuck (E15: 23 regressions, the `parse_ref`
  trap). The step-count proxy was wrong because the other non-accepted runs are not loops.
- **A new class: right but out of steps.** E13 r1 and r2 and E18 (regression) end at the budget with every hidden test
  green; E18's last step is a green `run_tests` with all six proofs ok. The proofs keep the model working until the
  details are right (which they were), and the fixed budget of 20 steps then ends the run before `done`. In the
  baseline these items ended earlier with a wrong `done`. The budget, not the model, is now the binding limit on E13.
- **Honest failures, no loop:** E16 r2 (a regex bug the model could not fix, proofs red to the end), E09 r3 (proofs
  `test_g2_ast_and_parser`, `test_g6_empty_calls` red), E11 r1 (LOOP-4, two circles, proofs red).
- **Proof coverage gap:** E16 r1 accepted with all 8 proofs green and hidden 6/9: the proofs check copied formulas by
  value where the hidden tests check more; the proof writer (Claude, D-064) under-covered the request. E09 r2 of the
  previous run (`test_errors`) is the same kind. A proof file is only as good as its reading of the request.
- E19 fully right 3/3 for the first time; `read_part` by method name used 4 and 6 times in r2/r3 and never failed.

**Reading.** The read loop is solved as a class (VIEW-1) and the groove is ended by the guard (LOOP-5); together with
PROVE-1 the probe set goes from 9 to 16 of 24 fully right with the regression set's 3/3 items untouched and time
within the cap. The next limit is the fixed step budget on items whose proofs demand more work (E13, E18), and the
quality of the planner-written proofs. Decision on adopting the three as defaults: the owner's (D-076).

## D-072: VIEW-1 measured, probe set × 3 (corrected view) — 2026-10-07 · **the clipped-answer loop is gone; a second loop class remains; two view gaps found**

**Method.** `bench.run --set probe --hooks prove --cfg file_view=whole`, 3 runs (`pl-view-r1..r3`), the criterion of
PLAN.md §10.6 VIEW-1. The regression screening run was not done (the owner's evening); E19 r3 ended `error` at step 13
(LM Studio 400, the model had been unloaded mid-run): an infrastructure error, unmeasured. Readout:
`uv run python -m spikes.p0.view_report pl-view`.

**Result.**

| Item | baseline | PROVE-1 (D-069) | PROVE-1 + VIEW-1 |
|---|---|---|---|
| E06 | ✗✗✗ | ✓✓✓ | ✓✓✓ |
| E08 | ✗✓✓ | ✓✓✓ | ✗✓✗ (budget: 20 reads of `__init__.py`; budget: 14 reads of `ast.py`) |
| E09 | ✗✓✓ | ✓✓✓ | ✗✗✗ (budget 9/11; accepted 10/11, `test_errors`; budget 8/11) |
| E11 | ✗✓✗ | ✓✓✗ | ✓✓✓ |
| E13 | ✗✗✗ | ✓✗✗ | **✓✓✓** |
| E15 | ✗✓✓ | ✗✗✗ | ✓✗✗ (blocked, 23 regressions; budget, 11 reads of `tokens.py`) |
| E16 | ✗✗✓ | ✗✗✗ | **✓✓✓** |
| E19 | ✗✗✓ | ✓✗✗ | ✗✗· (budget twice; r3 unmeasured) |

Fully right **14/24** (criterion 2 met; 13 under PROVE-1, 9 baseline). Budget or blocked **8/24** and files read up to
20 times (criterion 1 failed). Median seconds per accepted item 65.1 (+19 %, criterion 4 met). Regression: not run.

**Read in full.**
- **The clipped-answer loop is gone.** E13 and E16, the loopers of D-069 (proof file read 7–16 times), are fully right
  3/3; no run read a proof file more than twice; the pinned proof file appears whole under "Current files" from step 1.
- **The groove, a second loop class.** E08 r1 read the one-line `sheet/__init__.py` 20 times with zero edits; the answer
  was the whole content every time, and the note was word for word the same ("Let me check what's exported from the
  package init"). E08 r3: `ast.py` 14 times, one note. E15 r3: `tokens.py` 11 times, two distinct notes in ten steps.
  E19 r1: one note eight times. The model re-emits the same action regardless of the answer: a fixed point of prompt →
  action, not a content problem. The harness must end it; that is LOOP-5's exact-repeat class (D-067, built dark).
- **Two gaps in the view, both its own rule broken:** `read_part` by name knew only top-level names, so E19 asked for the
  method `recalc_order` eleven times (r1 and r2) and was told it does not exist; a file the model grew past the cap
  mid-run (E19's `sheet.py`: 12,926 and 16,664 chars, the reference has 7,911) was clipped under "Current files" by the
  inherited base behaviour. Corrected the same day (commit after this entry): methods by bare name or `Class.method`,
  names listed as `Class(method, …)`; over-cap files listed with size and names, never clipped.
- E09 r1/r3: proofs `test_g2_ast_and_parser`, `test_g6_empty_calls`, `test_g7_range_outside_a_call` red to the end, no
  loop: stated details the model did not meet, PROVE-1 refusing nothing because `done` was never called. E09 r2:
  accepted with every proof green and one hidden test red (`test_errors`): a stated detail the proofs do not cover.
- E15 r2: LOOP-4 (two circles) with 23 regressions: the E15 trap (`parse_ref`'s shape), the contract check's class.

**Reading.** VIEW-1 did what it was built for; what remains is a different class, the groove, plus the model writing
files past the cap (E19: a 375-line `sheet.py`), which the file-size gate is for in real projects. Next: the corrected
view with LOOP-5 on, under a criterion that counts a groove ended at step 3 as the guard working, not as a budget
ending, plus the regression screening run. The owner decides (D-072 addendum).

## D-072: VIEW-1, first measured run aborted after one probe run — 2026-10-06 · **two defects read in full, corrected, re-run pending**

**Method.** `bench.run --set probe --hooks prove --cfg file_view=whole` (the whole-file view of VIEW-1 step 2), the
criterion of PLAN.md §10.6 VIEW-1. Run 1 completed (`runs/p0/pl-viewbad-r1`); run 2 was stopped at E09 because run 1
showed a defect in the view itself, and measuring a known-defective variant for 30 more minutes proves nothing.

**Run 1:** E06 ✓ (10 steps), E09 ✓, E11 ✓, E19 ✓ (49.9 s, 0 reads); E08 blocked (LOOP-4 circles, 5/6), E13 budget
(7/10), E15 budget (10/10 hidden, 0 regressions), E16 budget (4/9, 31 regressions, `sheet/sheet.py` read seven times).

**Read in full.**
- **The pin works:** by step 8 of E16 the proof file read at step 2 sits whole under "Current files" and its read
  shows as one line in the history. **The defect:** that one-line stand-in replaced the *latest* read's answer too.
  The model asks for `sheet/sheet.py`, the result it sees is "shown whole under Current files", a pointer instead
  of content, and it asks again: READ-2's failure (D-056) rebuilt by the view that was meant to end it. Seven
  reads of `sheet.py`, each answered with a pointer, each time after an edit changed the file (4,050 → 6,879 chars).
- **Names were guessed:** E13 opened with three reads of files that do not exist (`tests_proof/test_p001.py`,
  `tests/test_p001.py`, `tests`), E08 with one; the goal list said "a test under tests_proof/" without naming the
  file. PRIN-10: the model must know what exists.
- E15: all four proofs green at the end and hidden 10/10, the run spent its budget on edits around the E06 visible
  test; E08: two circles, the LOOP-4 class, not a read loop.

**Corrections (same day, commit after this entry), in the design's terms, not patches:** `collapse(step, latest)`
never collapses the latest step, so a read's own answer is always the content; hooks gain `show_roots()` (folders
shown under "Current files", not writable), and the `prove` hook shows `tests_proof/` from step 1 with the goal
list saying so. Both covered by tests; the no-hook prompt is unchanged (snapshot). The measured run is repeated
from scratch with the same criterion.

**Trap hit:** stopping the job by killing the python process's parent killed the Claude Code session itself (the
background loop's parent was the session). Kill only processes whose name was checked (`ps -o comm=`), never a parent.

## D-064/D-069: PROVE-1, probe set × 3 and one regression screening run — 2026-10-06 · **criterion 1 and 3 met, criterion 2 failed on E02**

**Method.** The `prove` hook (D-066) with Claude-written proofs for all 20 items (D-064's fairness rule, `bench.check`
sound), 27B fast-16k, budget 20, against the 3-run baseline (`pl-base`, `pl-hard-r1..r3`). Criterion fixed in
PLAN.md before the runs: (1) fully-right probe runs +3 of 24 (baseline 9), (2) no 3/3 regression item fails in one
screening run, (3) median seconds per accepted item at most +50 %.

```bash
for r in 1 2 3; do uv run python -m bench.run --model p0 --label pl-prove-r$r --set probe --hooks prove; done
uv run python -m bench.run --model p0 --label pl-prove-reg-r1 --set regression --hooks prove
uv run python -m spikes.p0.prove_report pl-prove; uv run python -m spikes.p0.prove_report pl-prove-reg --set regression --runs 1
```

**Result.**

| Item | baseline | PROVE-1 | goals proven at the end |
|---|---|---|---|
| E06 | ✗✗✗ | **✓✓✓** | 7/7 every run |
| E08 | ✗✓✓ | ✓✓✓ | 4/4 |
| E09 | ✗✓✓ | ✓✓✓ | 8/8 |
| E11 | ✗✓✗ | ✓✓✗ | 6/6, 6/6, r3 blocked (LOOP-4) with `test_g3_left_associative` failing |
| E13 | ✗✗✗ | ✓✗✗ | 7/7; r2 budget with 3 concat goals failing; r3 budget, 0 edits |
| E15 | ✗✓✓ | ✗✗✗ | r1 and r3: all 4 proofs pass and hidden 10/10, but the E06 visible test fails (`parse_ref`'s return shape changed: the E15 trap) and the run reads test files until the budget |
| E16 | ✗✗✓ | ✗✗✗ | r1 0 edits, r2 1 edit, r3 7 edits; every run reads `tests_proof/test_E16.py` 7–16 times |
| E19 | ✗✗✓ | ✓✗✗ | r2 and r3: `test_g5_self_reference_is_a_cycle` failing, `sheet/sheet.py` read 10–12 times |

Probe set: **13/24 fully right vs 9/24** (criterion 1 met, +4). Median seconds per accepted item **57.1 vs 54.8 (+4 %)**
(criterion 3 met). Regression screening: **11/12**; E02 ran to its budget with the hidden tests 7/7 and the visible
test red: median seconds per accepted item 29.1 vs 19.9 (+47 %, under the cap). **Criterion 2 failed** (E02 passed
3/3 in `pl-base` and 15/15 across all earlier runs).

**Read in full.**
- **Not one `done` veto in 32 runs.** No failed run ever called `done`. PROVE-1's effect came from the two other
  channels: the goal list before step 1 and the proof failures with their sentences in every `run_tests` output.
  E06, the item the 27B never got fully right before, passed 3/3 with its `resolve` goal named.
- **The budget endings are read loops, not proof problems.** E16 (3 runs) and E13 r3 read the proof file 7–16 times:
  the file is 2,600–3,300 characters, the history clips a read at 1,500, so the model asks again, the clipped-copy
  loop of D-056/D-060, now triggered by a file that is not under "Current files". E19 r2/r3 read `sheet/sheet.py`
  (7,900 chars) 10–12 times for the same reason. E15 r1/r3 had every proof green and hidden 10/10 but the E06 visible
  test red (`parse_ref` now returns a different shape) and read the two test files 7 times instead of fixing it.
- **E02's failure is a stated detail the model could not fix, not a proof blocking a right solution.** `-2^2` must
  parse as `BinOp("^", Neg(2), 2)`; the model produced `Neg(BinOp(...))`; the proof `test_g4_unary` and the visible
  test both failed at all six `run_tests`; 20 steps, no fix. The baseline's three E02 runs got it right in 4 steps.
  One run cannot say whether the proof's presence changed the trajectory or this was the first E02 miss in 16 runs.
- Time cost on the regression set (+47 %) comes from the proofs running on every `run_tests` (one more sandbox call)
  and from E02's budget; on the probe set it is +4 %.

**Count correction (same day):** 11 of the 24 probe runs ended by budget (10) or blocked (1), not 8.

**Reading.** The mechanism works where it was aimed: stated details get checked (E06 3/3, E11 2/3, E13 1/3, E19 1/3,
all first-time full passes on those runs). What stops the rest is the harness's known read loop, now with a new
trigger, the proof file itself. Two fixes before the next measurement, both already in reach: the proof folder under
"Current files" (so a read of it is pointless) and LOOP-5's exact-repeat guard (D-067, dark) switched on. Criterion 2
is failed as written; the decision on how to proceed is the owner's (D-069).

## Benchmark finding: E16's request example contradicts the reference — 2026-10-06 (found writing the PROVE-1 proofs)

The request says `SUM($A1:B2)` copied one column left becomes `SUM(#REF!)`. In the reference it becomes
`SUM($A1:A2)`: `$A1` is column-absolute and `B2` shifts to `A2`, both in bounds. The hidden tests pass on the
reference, so they do not check that example; a model that follows the sentence literally is misled on a
detail nobody checks. **Owner (Q3 a): the item stays as is**, so every run stays comparable; the proof for the
range rule uses an unambiguous example (`SUM(A1:B2)` copied one column left) instead. If the item is ever
revised, this sentence goes first.

## Baseline top-up: E13, E15, E16 × 3 on the 27B — 2026-10-06 (owner's go; the part of yesterday's READ-3 plan that stands)

**Method.** `bench.run --model p0 --label pl-hard-r2|r3 --items E13,E15,E16`, no hooks, fast-16k; next to `pl-hard-r1`.
About 385 s per run.

**Result.**

| | E13 | E15 | E16 |
|---|---|---|---|
| r1 | blocked, 1/10, 2 circles | budget, 9/10, 3 regressions | budget, 5/9 |
| r2 | accepted, 8/10, 16 steps | accepted, 10/10, 12 steps | **budget, 0/9** |
| r3 | accepted, 8/10, 17 steps | accepted, 10/10, 17 steps | accepted, 9/9, 14 steps |

**Read in full.**
- E16 r2 made **no edit in 20 steps**: read the visible test (step 1), ran the tests seven times in a row with
  the identical result (`ErrorLit` missing from `sheet.ast`), then asked for eleven files that do not exist
  (`tests/test_e15_errors.py` …), and read `test_e09_functions.py` twice. 0/9 because the hidden test cannot
  import `ErrorLit` either. A stall shape LOOP-5 must cover: identical `run_tests` results back to back, and
  reads of non-existent files; neither LOOP-1 nor LOOP-2 fires without an edit.
- E13 r2 and r3 miss the same two hidden tests: `test_concat_precedence_above_comparison` and
  `test_text_equal_exact_case_sensitive`. Both are sentences of the request ("`&` binds TIGHTER than
  comparisons", "compare the text exactly and case-sensitively"). PROVE-1's class, again.
- E15 passed twice after r1's budget ending; E16 went 5/9 → 0/9 → 9/9. On these items one run says little:
  the 3-run baseline is the floor any variant is measured against (D-058 called E12–E20 provisional; now
  E13/E15/E16 are not).

**E11 and E19 × 3** (same day, `--items E11,E19`, ~90 s per run): E11 accepted 3/3 with hidden 7/8, 8/8, 7/8, the miss
always `test_left_associative`; E19 accepted 3/3 (3, 7, 3 steps) with 9/10, 9/10, 10/10, the miss always
`test_recalc_order_self_reference`. The same stated sentence missed in 2 of 3 runs on each item, with the
visible tests green and `done` accepted in under 75 s: the cleanest PROVE-1 targets in the set. The probe set's
baseline is now 3 runs for every item (E06/E08/E09 in `pl-base`, the rest in `pl-hard-r1..r3`).

## D-062: thinking-on probe, Qwen3.5-9B, one step of E01 and E06 — 2026-10-06 (owner's request)

**Question.** With thinking on, a 32k context, and a 16k-token cap per step, does the first step still
produce an action, how much does the model think, and does LM Studio keep the reasoning out of the
schema-constrained action? (D-044 e parked thinking until "raw completions + schema" was verified.)

**Method.** The official `qwen3.5-9b` (Q8), loaded with the `wide-32k` flags, budget 1, no hooks.

```bash
~/.lmstudio/bin/lms load qwen3.5-9b -c 32768 --parallel 1 --gpu max --no-speculative-draft-mtp --identifier p9 -y
uv run python -m bench.run --model p9 --label pl-think9b-probe --items E01,E06 --budget 1 --thinking --context 32768 --max-output 16384
```

`runs/p0/pl-think9b-probe/E0*.jsonl` carries `reasoning_chars` per step (added for this probe).

**Result.**

| | E01 | E06 |
|---|---|---|
| prompt tokens | 953 | 3053 |
| reasoning | 837 chars (~230 tokens) | 842 chars (~230 tokens) |
| completion tokens | 331 | 996 |
| seconds | 4.4 | 12.8 |
| action | `write_file sheet/errors.py`, valid | `write_file sheet/refs.py` (65 lines), valid |
| hit the 16k cap | no | no |

**Read in full.** Thinking was on: the reasoning came back in `reasoning_content`, the action was valid
JSON under the schema (odd trailing newlines before the closing braces, nothing more). Both reasoning
blocks restate the task's bullets as a to-do list and end with "let me write the file"; neither examines
a stated detail. E06's first write already misses three stated details and carries a crash: lowercase
letters are rejected (the task says case-insensitive), columns up to 16384 are allowed instead of 1 to 3
letters, and the column arithmetic joins integers into a string, so every `parse_ref` call raises
TypeError. The model wrote a 65-line file without reading anything first. Hidden scores (0/7, 0/9)
mean nothing at budget 1.

**Reading.** The length of thinking is model-dependent: P0's first-step measurement (25,000 chars,
118 s, a different model, docs/P0.md) does not transfer to this 9B, which thinks ~230 tokens and
produces an action. D-044 e's open point is answered for LM Studio's chat endpoint: thinking plus a
JSON schema works, and the reasoning stays out of the action (MOD-5). What the thinking contains is
the handover's main lesson again: a restatement, not a check of the stated details. D-027 (thinking
off by default) stands; the longer probe follows below.

### Longer probe: full runs of E01 and E06, thinking on vs off, 1:1 — 2026-10-06 (owner's request)

**Method.** Same model and load, budget 20, the same 32k context and 16k cap in both arms; the only
difference is `--thinking`. One run per arm (a comparison, not a verdict: run-to-run noise is ~6 points).
An exception to D-027's "never queue thinking-on runs", on the owner's request, bounded by cap and budget.

```bash
uv run python -m bench.run --model p9 --label pl-9b-nothink-r1 --items E01,E06 --budget 20 --context 32768 --max-output 16384
uv run python -m bench.run --model p9 --label pl-9b-think-r1 --items E01,E06 --budget 20 --thinking --context 32768 --max-output 16384
```

**Result.**

| | E01 off | E01 on | E06 off | E06 on |
|---|---|---|---|---|
| end | accepted, 11 steps | accepted, 8 steps | budget, 20 steps | budget, 20 steps |
| hidden tests | 6/7 | 6/7 | 2/9 | 0/9 |
| regressions (E02–E05) | 0 | 0 | 14 | 0 |
| wall time | 62.8 s | 76.1 s | 125.8 s | 728.0 s |
| completion tokens | 4,593 | 6,080 | 9,194 | 57,465 |
| reasoning chars | 0 | 16,474 | 0 | 181,930 |
| cutoffs at the 16k cap | 0 | 0 | 0 | 2 (steps 13 and 17: 203 s and 207 s, no action) |

The 27B (`pl-base-r1..r3`, thinking off, fast-16k) on the same items: E01 accepted in 4 steps, 7/7, 10–11 s,
~700 completion tokens, every run; E06 accepted in 8–9 steps, 6–8/9, 36–44 s; 0 cutoffs in 40 item runs.

**Read in full.**
- E01, both arms: the same hidden test fails for the same reason, `.5` raises "invalid character"; both
  tokenizers start a number only on a digit, although the task lists `.5` and the on arm quotes it in a
  comment above the faulty line. The on arm's code is tighter (61 lines, no dead branches); the off arm
  carries a dead `if not has_dot: pass`, wrote a parser and an evaluator nobody asked for, and ran the
  tests four times in a row before `done`.
- E06 off: one edit broke every caller. Replacing the parser's import block to add `Ref` dropped
  `from .tokens import tokenize`; all 14 regressions are that NameError. Then twelve identical `replace`
  calls against text that no longer existed, three reads, no test run: the LOOP-5 stall. Its `refs.py` had
  the column math right (hence 2/9) but raised ValueError instead of SheetSyntaxError.
- E06 on: nothing broken, nothing finished. A clean 12-line REF branch in the tokenizer, `Ref` in the AST;
  parser and evaluator untouched (0 changed lines), so no reference ever parses and the resolver was never
  built. `parse_ref` is off by one everywhere (`Z1` → 26; `A0`, `AAAA1` accepted; `ref_name(0, 41)` → `42`).
  A duplicate `Ref` dataclass in `refs.py`, unused imports. The two cutoff steps were both about the base-26
  off-by-one: step 17's reasoning says "Let me reconsider" 47 times, "Actually," 47 times, "Let me try" 41
  times, and never tests a candidate formula against the examples the task states (`"Z1" <-> (25, 0)`,
  `"AA10" <-> (26, 9)`). The two cutoffs took 410 of 728 s (56%) and produced nothing.

**Reading.** On E01 thinking saved 3 steps for +21% time and +32% tokens, the same result and the same
miss. On E06 it changed the failure's shape, not its presence: off wrecked callers and stalled; on preserved
the codebase and got lost in arithmetic, at 5.8× the time and 6.3× the tokens. Both arms, both items missed
stated details nobody checked, the handover's lesson. Against the 27B the 9B is not near on either axis:
6× the time on E01 for a worse result, and E06 not solved in either arm where the 27B is accepted 3/3.
**LOOP-5 input:** STEP-1 ends a run only on two *consecutive* cutoffs; two separated ones burned seven
minutes here. A per-run cutoff cap is a candidate guard.

## D-037 (b): one-liners keep identifiers — 2026-10-04

**Question.** When older steps collapse to one line, does the line keep what the model needs later?

**Method.** Offline, no GPU, on the real step logs of all P0 runs (`runs/p0/*/E*.jsonl`). For every step
result, the *needed* identifiers are those the model actually used in a later step of the same run (in
its notes or action args). Each way of cutting the result is scored by how many needed identifiers it
keeps. Later use is the yardstick, so the score is not circular with the extractor.

```bash
uv run python -m spikes.eval_oneliner
```

**Result** (446 step results whose identifiers were used later):

| Cut | Needed identifiers kept | Without pure numbers | Mean length |
|---|---|---|---|
| First line, 100 chars (old `run.py`) | 414/1529 (27%) | 326/1030 (32%) | 29 chars |
| First sentence (old FEED-7 plan) | 414/1529 (27%) | 326/1030 (32%) | 28 chars |
| **`one_liner`** (first sentence + dropped identifiers, ≤ 200 chars) | **1214/1529 (79%)** | **778/1030 (76%)** | 91 chars |

**Decision.** `one_liner` is used for collapsed run history now and for FEED-7 in P4. It roughly triples
what survives at about three times the length, still one line.

## D-037 (c): SIM-1 — generated text is never a source

**Rule.** `worked_out_in` may point only to original chat blocks (user or model) and EV records. Tool
blocks (run summaries), focus records, summaries, and file/symbol/commit targets are refused.

**Measurement.** Enforcement is proven by `tests/test_store.py::test_sim1_generated_text_is_never_a_source`.
Every refusal is counted as the metric `sim1_refused`. Real counts arrive in P4, when models propose
decisions with provenance.

## D-037 (a): frame line on plan items — 2026-10-04 · **not adopted (no gain)**

**Method.** E01–E10 on the main model (Qwen3.8-27B UD-Q3_K_XL, `fast-16k`), 3 runs without and 3 with
frames, interleaved (without, with, without, ...). Frames in `bench/spreadsheet/frames.toml` only repeat
the item's own request as "Type: … Watch: …". An item passes in a run when it is accepted and all its
hidden tests pass.

```bash
uv run python -m spikes.p0.run --model p0 --label ab-frame-r1 --tier p0 --frames   # and ab-noframe-r1 without
uv run python -m spikes.p0.ab_report ab-noframe ab-frame E01,E02,E03,E04,E05,E06,E07,E08,E09,E10
```

| Metric | Without frame | With frame |
|---|---|---|
| pass@1 | 83% | 80% |
| pass@3 (any run) | 90% | 90% |
| pass^3 (all runs) | 70% | 70% |
| hidden tests, all runs | 200/210 | 201/210 |

Per item, the only items that ever failed were E06 (✗✗✗ in both variants), E07 (✓✓✗ in both), and E09
(✓✓✗ without, ✗✓✗ with).

**Decision.** No measurable effect, so by PLAN-5's own rule the frame line is not adopted. The `frame`
field stays in the store (removing a column needs a migration for nothing), but nothing should rely on it.

**Side finding.** E06 failed in all six runs for the same reason: the model gives `evaluate` the right
signature but doesn't pass `resolve` into its recursive calls, which the visible test can't see. A
deterministic weakness, which makes E06 the natural test case for REVIEW-1 (C) and NOTE-1.

## D-038 (C): REVIEW-1, a review step before acceptance — 2026-10-04 · **not adopted (D-042)**

**Method.** `spikes/p0/loop.py --review`: at the first `done` whose acceptance passes, one model call
gets the task, the diff of `sheet/` against the start state, the current files, and the
`locarness/review.py` checklist, and answers in `review.SCHEMA` (thinking off). Code decides: a
`critical` finding or a `fix` verdict sends the run back with the findings; the next passing `done` is
accepted without a second review. An unusable answer counts as accept and is counted. The review is a
step against the budget. Main model, `fast-16k`, E06 only (the key case: in all six frame-A/B runs the
model didn't pass `resolve` into the recursive `evaluate` calls). Baseline without review:
`ab-noframe-r1..r3` (E06 ✗✗✗, 40.6–52.4 s).

**Keep criterion, fixed before the runs (owner, Q3 a):** keep if E06 passes in ≥ 2 of 3 runs or pass@1
rises by ≥ 10 points, and no item that passed 3/3 drops, and the extra time per item stays under +30%.

```bash
uv run python -m spikes.p0.run --model p0 --label c-smoke4k-r1 --items E06 --review                     # 4096 tokens (default)
uv run python -m spikes.p0.run --model p0 --label c-smoke-r1 --items E06 --review --review-tokens 2048  # first smoke
```

| Run | Review tokens (prompt / out) | Review answer | Sent back | E06 hidden | Item | Review |
|---|---|---|---|---|---|---|
| c-smoke-r1 | 4477 / 2048 | cut off (`finish=length`), counted as accept | no | 7/9 ✗ | 60.5 s | 25.5 s |
| c-smoke-r2 | 4750 / 2048 | cut off, counted as accept | no | 7/9 ✗ | 73.5 s | 25.8 s |
| c-smoke-r3 | 4619 / 1436 | `accept`, 3 medium | no | 5/9 ✗ | 64.8 s | 18.1 s |
| c-smoke4k-r1 | 4808 / 1789 | `accept`, 4 medium | no | 7/9 ✗ | 73.5 s | 23.0 s |
| c-smoke4k-r2 | 4648 / 2044 | `accept`, 1 high, 4 medium | no | 6/9 ✗ | 69.8 s | 27.6 s |
| c-smoke4k-r3 | 4603 / 2246 | `fix`, 1 critical, 5 high, 2 medium | yes | 7/9 ✗ | 82.8 s | 28.4 s |

**What the reviews said.** In all six runs the final code still called `evaluate(node.operand)`,
`evaluate(node.left)`, `evaluate(node.right)` without `resolve`. No review named it. The four valid
reviews all listed the evaluator rule in `rules_checked` and found nothing, e.g. (c-smoke4k-r1)
`"breaking_input": "No test for resolve returning None or a value; logic looks correct"`: the model
read the `Ref` branch and never followed the recursion. The findings it did report were edge cases of
the regexes (leading zeros in `A01`, Unicode letters, `A1\n` matching `$`). The one send-back
(c-smoke4k-r3) was a false alarm: its only `critical` finding reasons itself out of the problem and
ends with "Correct.", and code sent the run back on the severity alone; 3 more steps, E06 still failed.

**Cost.** One review is 18–28 s; an E01–E10 item takes 25.2 s on average in the baseline (median
17 s, 30 runs), so a single review call is +70–100% per item. The +30% bar would need a review under
~7.5 s, which a ~2k-token structured answer at ~100 tok/s can't reach.

**Decision (D-042).** Not adopted: the review caught 0 of 6 on the key case, its one send-back was a
false alarm, and the time part of the criterion is out of reach for any single review call. The full
A/B (`ab-review-r1..r3`, ~25–30 min) was skipped because it could only end in "drop". `--review` and
`locarness/review.py` stay for re-runs; nothing in the run loop relies on them.

**Side findings.** The review answer needs ~1.8–2.2k output tokens, so 2048 cut off 2 of 3 answers;
the default is 4096 now. A model reviewing its own change repeats its own blind spot: the checklist
asked exactly the right question ("which input would break it?") and the answer was "none found". A
future version would have code *run* each `breaking_input` as a test (PRIN-11) instead of trusting the
model's claim that nothing breaks.

## D-038 (D): Sonnet ceiling run — 2026-10-04 · **done (D-043)**

**Method.** `spikes/ceiling.py` builds one workspace per item outside the repo: the same start state
and visible tests as the local model, and `TASK.md` with the loop's own task text (`task_text()`). One
Sonnet subagent solved E01–E10 in order. Its brief: change only `sheet/`, execute nothing but the test
command (the same Docker sandbox as the loop's `run_tests`), never open the repo (it holds the hidden
tests and the reference), no step limit. It wasn't told that hidden tests exist. Scoring is done by
code: accepted = visible tests pass **and** nothing outside `sheet/` differs from a fresh start state;
then `Project.score` runs the hidden tests. The summary has the loop's shape, so `ab_report` compares.

```bash
uv run python -m spikes.ceiling prepare --tier p0 --out <dir>
uv run python -m spikes.ceiling test <dir>/E06                 # the only command the agent may run
uv run python -m spikes.ceiling score --label ceiling-sonnet-r1 --tier p0 --out <dir>
uv run python -m spikes.p0.ab_report ab-noframe ceiling-sonnet E01,E02,E03,E04,E05,E06,E07,E08,E09,E10
```

| Metric | Local model, `ab-noframe` (k=3) | Sonnet, `ceiling-sonnet` (k=1) |
|---|---|---|
| pass@1 (item fully right) | 83% | 100% |
| pass^k | 70% | 100% |
| hidden tests | 200/210 | 70/70 |
| items that ever failed | E06 ✗✗✗, E07 ✓✓✗, E09 ✓✓✗ | none |
| invalid steps / regressions | 0 / 0 | — / 0 |
| time for E01–E10 | 245–265 s | ~19 min (1144 s) |
| tokens for E01–E10 | 201k–232k per run (~94% prompt; 16k window, every step re-prompted, D-012) | 138k, as reported by Claude Code for the subagent (what it counts is not verified; not comparable 1:1) |
| test runs | `run_tests`/`done` inside a 20-step budget | 10, one per item, each passed first time |

On E06 Sonnet passes `resolve` into all three recursive `evaluate` calls, exactly what the local model
missed in every run. So the information was in the task; the gap is the model, not the visible test.

**Audit** (code over the subagent's transcript, not its report): 93 tool calls; all 42 reads and 29
writes stayed in the workspace root, every write under a `sheet/`, nothing opened in the repo. **One
rule break:** besides the 10 test runs it ran 11 read-only `ls` / `find . -type f` listings inside its
workspaces; harmless for the result, but not allowed by the brief. Its own report said "the only
commands executed were the mandated test-runner invocations", which was not true.

**Limits.** k=1 against k=3; no step limit for Sonnet; that it never read the hidden tests rests on the
brief plus the transcript audit, not on isolation. Local tokens are free and the window never exceeds
16k; Sonnet's are paid. Thinking was off for the local model throughout.

**Result.** The ceiling on E01–E10 is 100%; the local model's whole gap is three items (E06, E07, E09),
and all of those failures were *accepted*: the visible tests passed, only the hidden tests caught them.
No further Sonnet runs: at 100% there is little to learn from pass^3.

## D-045 (b): NAIVE-1 ablation, the P0 loop's parts — 2026-10-05 · **done (D-046)**

**Method.** Main model, `fast-16k`, thinking off, E01–E10, 20 steps per item, 3 runs per arm, interleaved
(naive, guards off, naive, …). Baseline: `ab-noframe-r1..r3` from 2026-10-04 (guards on, fresh prompt
with the current files every step). Two arms:
- **naive** (`--naive`): a plain agent loop. The history is appended as chat turns; whole oldest turns
  are dropped above 12288 estimated prompt tokens (3.64 chars/token, measured); `max_tokens` 4096; no
  files section (the model must `read_file`; those results stay unclipped), no guards. Same actions,
  schema, and rules.
- **guards off** (`--no-guards`): the baseline loop with LOOP-1/2 switched off.

**Claim rule, fixed before the runs** (commit `f36e460`): an arm helps or costs quality only if its pass@1
differs from 83% by ≥ 10 points in that direction, or it shows more budget, invalid, or regression
endings; otherwise "no effect shown at 3 runs × 10 items".

```bash
uv run python -m spikes.p0.run --model p0 --label abl-naive-r1 --tier p0 --naive
uv run python -m spikes.p0.run --model p0 --label abl-noguards-r1 --tier p0 --no-guards
uv run python -m spikes.p0.ab_report ab-noframe abl-naive E01,E02,E03,E04,E05,E06,E07,E08,E09,E10
```

| Metric | Baseline (`ab-noframe`) | Naive (`abl-naive`) | Guards off (`abl-noguards`) |
|---|---|---|---|
| pass@1 | 83% | 77% | 77% |
| pass^3 | 70% | 50% | 60% |
| hidden tests, all runs | 200/210 | 185/210 | 197/210 |
| endings | 30 accepted | 25 accepted, **5 budget** | 30 accepted |
| regressions / invalid steps | 0 / 0 | **1** / 0 | 0 / 0 |
| mean steps per item | 5.4 | 11.8 | 5.2 |
| mean seconds per item | 25.2 | 21.5 | 24.1 |
| history turns dropped (max) | — | 0 | — |

| Item | Baseline | Naive | Guards off |
|---|---|---|---|
| E01–E05 | ✓✓✓ each | ✓✓✓ each | ✓✓✓ each |
| E06 | ✗✗✗ | ✓✗✓ | ✗✗✗ |
| E07 | ✓✓✗ | ✗✓✓ | ✗✓✓ |
| E08 | ✓✓✓ | ✓✗✓ | ✓✓✓ |
| E09 | ✓✓✗ | ✗✗✗ | ✗✓✗ |
| E10 | ✓✓✓ | ✗✓✓ | ✓✓✗ |

**Reading by the fixed rule.**
- **Naive: the structure helps, through the step budget, not per-item quality.** pass@1 is 6 points lower
  (under the bar), but the rule's second trigger fires: 5 of 30 naive items ran out of budget against
  0 of 60 in the other arms, and naive had the only regression (E08, r2). Without the files section the
  model spends steps reading (11.8 per item against 5.4), and the 20-step budget bites. Naive was a bit
  faster per item because its prompts are smaller. The 12k limit was never reached, so at this size
  "naive" means full history; truncation only matters in long sessions (D-033).
- **Guards off: no effect shown.** Same endings and steps. The guards do fire (notices on E06 and E09 in
  every baseline run), but turning them off changed nothing measurable. Because this arm differs from
  the baseline only in the guards, its −6 points is also a direct look at run-to-run noise, including
  drift between 2026-10-04 and 2026-10-05 (machine restarted in between).

**E06 points the other way.** Naive passed it in 2 of 3 runs; the structured loop is 0 of 9 (baseline and
the two review smokes). The edit logs suggest why: the structured loop patches a small snippet into
`evaluate.py` (`old` 105–161 chars) and leaves the recursive calls alone; both passing naive runs read
the file and replaced a 586-char block, the whole function including the recursion; the failing naive
run never edited `evaluate.py`. Hypothesis (2 vs 3 runs, not a result): the files section plus "prefer
`replace` for small changes" pushes the model to minimal patches, and E06's bug lives exactly outside the
patch.

## D-059: READ-3, one screening run — 2026-10-05 · **failed; not adopted (D-060)**

**Method.** One run, owner's choice ("only one 15-minute run"): `bench.run --label pl-read3-r1 --items
E01,…,E10,E13,E15,E16`. **Screening criterion, fixed in PLAN.md before the run:** E01–E10 at least 7 of 10 fully right
and no budget or blocked ending; E13/E15/E16 at most 1 budget or blocked ending.

| Part | Result | Criterion |
|---|---|---|
| E01–E10 | 9/10 fully right (E09 10/11 with 2 regressions after rewriting 4 files whole); no budget ending | ✓ |
| E13 | budget at step 20, 9/10; its tests went green **on step 20** (only 2 reads, no loop) | |
| E15 | budget, 7/10, **36 regressions**; a stall (the item's own test file read 3 times in a row with full content) | |
| E16 | accepted, 9/9 (baseline: budget, 5/9) | |
| E13/E15/E16 budget or blocked endings | **2** (allowed: 1) | ✗ |

**Reading.** The loop on clipped copies is gone (E13 read twice, the baseline 9 times in a row) and E01–E10 showed no
harm, but the rule says one run with 2 budget endings fails. E13 missed by one step; E15's failure is the stall loop
(LOOP-5's problem). One run is weak evidence both ways; the rule fixed before the run decides, so READ-3 is dropped.
It may return together with LOOP-5 as a new experiment with 3 runs and its own criterion.

## D-055 (a): ROLE-1, the system prompt's opening line — 2026-10-05 · **no effect shown (D-057)**

**Method.** `bench.run --items E01,E06 --role R0|R1|R2|R3`, 5 rounds with the variants interleaved (`pl-roleR*-r*`),
product loop (baseline plus D-054's fixes). Only the opening differs (`bench/roles.toml`; R0 is today's prompt byte for
byte). **Claim rule, fixed before the runs:** an effect only if E06 passes in ≥ 3 of 5 while R0 passes in ≤ 1, and E01
stays ≥ 4 of 5.

```bash
uv run python -m bench.run --model p0 --label pl-roleR2-r1 --items E01,E06 --role R2
```

| Variant | E01 fully right | E06 fully right | E06: resolver right | E06 mean time |
|---|---|---|---|---|
| R0 "careful software engineer" (today) | 4/5 | 1/5 | 2/5 | 47 s |
| R1 "professional senior software engineer" | 5/5 | 1/5 | 1/5 | 45 s |
| R2 R1 + three habits (compatibility, read first, every change) | 4/5 | **0/5** | 3/5 | 62 s |
| R3 no role | 5/5 | 2/5 | 3/5 | 49 s |

**Result: no effect shown at 5 runs.** No variant reaches E06 3/5. Read in full: both E01 misses (R0 r2, R2 r5) are the
same stated detail (`.5` must be one NUMBER token). R2 got the resolver right in 3 of 5 runs, and in exactly those 3 runs
missed another stated rule the same way (the tokenizer accepts `A0`, which the request lists as invalid), so its
"make every change the task asks for" habit didn't carry; it also took a third longer. The role line, a persona, or no
persona at all makes no measurable difference here; what fails are stated details.

## D-053: READ-2, part 2 (E01–E10 × 3, no harm?) — 2026-10-05 · **failed; READ-2 not adopted (D-056)**

**Method.** `bench.run --tier p0`, 3 runs (`pl-read2b-r*`), against `pl-base`. Criterion 2 (D-053): pass@1 at most
6 points below 83%, no 3/3 item drops. The loop also carried D-054's fixes (no-op edits, step label).

| Metric | `pl-base` | `pl-read2b` |
|---|---|---|
| pass@1 / pass@3 / pass^3 | 83% / 90% / 70% | **70%** / 100% / 50% |
| hidden tests | 201/210 | 194/210 |
| endings | 30 accepted | 26 accepted, **4 budget** |
| 3/3 items that dropped | — | **E02** (✗✓✓), **E10** (✓✗✗) |

**Read in full: the pointer itself caused new read loops.** E08 r1 read files 18 times, every answer a pointer; E10 r2
18 times; E09 r1 7 times; E08 r3 mixed. In the baseline the model read a file once, got its content, and moved on;
answered with a pointer, it gets no content and asks again. This model treats a read's result as its view of the
file, not the Current files section. READ-2 helped where the clipped copy was the problem (E13) and hurt on the
easy items: criterion 2 fails on pass@1, on two drops, and on four budget endings. Methodology note: ROLE-1's code
was edited while runs 2 and 3 started; its default path is byte-identical (tests/test_roles.py), so they measured
the same loop.

**Next variant (READ-3, planned).** Answer a read with the full, unclipped content (what the model asks for) and
shrink only *older* read results in the history to a one-line note, so the prompt stays small.

## D-053: READ-2, part 1 (E13, E15, E16 × 3) — 2026-10-05 · **criterion 1 failed; kept by the owner's override (D-054)**

**Method.** `bench.run --items E13,E15,E16`, 3 runs (`pl-read2-r*`), against the one baseline run `pl-hard-r1`.
Criterion 1 (fixed in D-053 before the runs): no run with 3 or more identical reads in a row.

| | E13 | E15 | E16 |
|---|---|---|---|
| baseline `pl-hard-r1` | blocked, 1/10 | budget, 9/10 (3 regressions) | budget, 5/9 |
| READ-2 r1 | accepted, 10/10 | **blocked** after 6 steps, 3/10 | accepted, 9/9 |
| READ-2 r2 | accepted, 10/10 | budget, 8/10 | budget, 1/9 |
| READ-2 r3 | budget, 10/10 | budget, 10/10 | accepted, 9/9 |
| longest identical-read run (baseline → r1/r2/r3) | 9 → 1/1/1 | 6 → 0/**10**/**5** | 2 → 1/1/**4** |

**Criterion 1 failed** (3 runs). **Read in full, the remaining loops are a different kind:** E15 r2 re-read the short,
*unclipped* `tests/test_e06_refs.py` 10 times with the same note each time ("parse_ref returns a 4-tuple but test_e06
expects a 2-tuple"): the model is stuck on its own contract break, not misled by clipping. E15 r3 and E16 r3 kept
reading files after getting the pointer, again with identical notes. No read of a clipped copy loops any more
(the cause READ-2 targets): E13's 9 → 1. The criterion measured the symptom, and two causes share it.

**Two more harness bugs found reading E15 r1** (blocked after 6 steps): (1) the model sent two `replace` calls with
`old` identical to `new` (141 chars); nothing changed, LOOP-1 counted each as "going in circles", and LOOP-4
blocked the run half-edited (23 regressions). A no-op edit should be answered as such, not counted as a circle.
(2) The circle notice names the wrong step ("after step 4" for step 3's state): `_after_edit` adds 1 to the step
count although the current step is already recorded (older than today's changes; moved verbatim). Both fixed (D-054).

**Decision (D-054, owner).** READ-2 is kept although criterion 1 failed: the traces show its target, loops on a clipped copy,
gone, and the hidden results improved (E13 10/10 in 3 of 3). It counts as adopted only after part 2 (E01–E10, no harm).
The remaining stall loop (the same read, an identical note) gets its own guard later, with its own criterion.

## D-044 (d): E11–E20 on the product loop, one run — 2026-10-05

**Method.** `bench.run --label pl-hard-r1 --items E11,…,E20`, no hooks, one run (D-044 d asked only whether these
items separate). Every failure read in full (`trace pl-hard-r1`, hidden-test output, the model's own notes).

| Item | Result | Cause, read in full | Weakness class |
|---|---|---|---|
| E11 | accepted, 7/8 | Comparisons not left-associative, as the task states (`1<2<3` raises). | stated detail missed |
| E12, E14, E17, E18, E20 | ✓ | — | — |
| E13 | **blocked**, 1/10 | Read `parser.py` 9 times in a row, then circled; LOOP-4 ended it. | **harness: read loop** |
| E15 | **budget**, 9/10, **3 regressions** | Changed `parse_ref` to return a 4-tuple (absolute flags), breaking E06's `(col, row)` contract and `precedents`; then read `sheet.py` 7 times. | contract change breaks callers; read loop |
| E16 | **budget**, 5/9 | Read `tokens.py` 4 times among many reads; never got to a passing state. | read loop |
| E19 | accepted, 9/10 | A self-referencing cell stays in `recalc_order()`; E08 defines it as a cycle, and E19 says cycles are left out (a fair, long-range rule). | long-range rule |

**5/10 fully right** (E01–E10: 8.3/10 on average), so these items separate where E01–E05 no longer do.

**The read loop is caused by the harness.** During E13's loop the full `parser.py` was in the prompt under
"Current files" every time (no clipping, nothing left out). But the step history shows each `read_file` result
clipped to 1500 characters with "… [2278 chars cut] …", and the model's notes say it wants the rest: "Read the
parser to see its **full** current state" (step 12), "Read the **full** parser…" (step 13). Each re-read is clipped
the same way. The same loop appeared in the spike (TEST-1 E09 r2), whose history clips the same way.

## D-052: product-loop baseline, E01–E10 — 2026-10-05

**Method.** `bench.run` without hooks, 3 runs (`pl-base-r1..r3`), the product loop's own settings (STEP-1 4096,
LOOP-4, ACCEPT-0, OUT-1). Every later product-loop experiment compares against this, not the spike.

```bash
uv run python -m bench.run --model p0 --label pl-base-r1 --tier p0
uv run python -m spikes.p0.ab_report ab-noframe pl-base E01,E02,E03,E04,E05,E06,E07,E08,E09,E10
uv run python -m spikes.p0.trace pl-base
```

| Metric | Spike (`ab-noframe`) | Product loop (`pl-base`) |
|---|---|---|
| pass@1 / pass@3 / pass^3 | 83% / 90% / 70% | 83% / 90% / 70% |
| hidden tests | 200/210 | 201/210 |
| endings | 30 accepted | 30 accepted |
| regressions / invalid steps | 0 / 0 | 1 / 0 |
| mean time / steps per item | 25.2 s / 5.4 | 26.8 s / 5.7 |
| E06 / E07 / E08 / E09 | ✗✗✗ / ✓✓✗ / ✓✓✓ / ✓✓✗ | ✗✗✗ / ✓✓✓ / ✗✓✓ / ✗✓✓ |

**Why it failed, read in full:**

| Run | Item | Cause |
|---|---|---|
| r1, r3 | E06 | The resolver isn't passed into the recursive `evaluate` calls (the known bug). |
| r2 | E06 | Passes the resolver; fails another hidden test (8/9). |
| r1 | E08 | Rewrote `sheet.py` whole (one `write_file`) and added a value cache: E07's "recalculates on get" now returns a stale value (a regression) and a broken cycle stays `#CYCLE!`. The visible tests can't see either. |
| r1 | E09 | Missed two stated details: `SUM()` with no arguments raises instead of evaluating, and a range outside a function returns a list instead of `#VALUE!`. |

**Reading.** The product loop performs like the spike on these items (the same item-level numbers; the
differences are within the ±6-point noise measured in D-046). None of its extra guards fired (no circles,
no blocks, no refusals), so on E01–E10 they cost nothing. E08 r1 is the mirror image of E06: there a minimal
patch misses call sites, here a whole-file rewrite breaks earlier behaviour that no visible test covers.

## D-052: TEST-1 on the product loop, E06 smoke — 2026-10-05

**Method.** `bench.run` (product loop, its own settings), E06, 3 runs without hooks (`pl-base-smoke-r*`) and 3
with `--hooks test_first` (`pl-t1-smoke-r*`), interleaved. Read in full with `trace`; diagnostics with
`test1_report pl-t1-smoke --baseline pl-base-smoke`.

| Run | No hooks | TEST-1 |
|---|---|---|
| r1 | accepted, 5/9 hidden | **to_plan**, 9/9 hidden, 76 s |
| r2 | accepted, 6/9 | accepted, 7/9, 109 s |
| r3 | accepted, 7/9 | **blocked** (LOOP-4), 9/9 hidden, 139 s |

**Why, read in full.** All three TEST-1 runs pass `resolve` into the recursion (the E06 bug, fixed 3/3 as in
the spike); none of the three no-hook runs does. Yet only r2 was accepted, with a different bug (`ref_name`
rejects columns above ~700, though 3 letters reach 18,277; a fair hidden test). r1 and r3 ended with correct
code because of a **wrong frozen model test**: r1's expects `parse_ref('Zz1')` to raise although the task says
columns are case-insensitive; the model named exactly that conflict and handed the item back with `to_plan`
(the spike, lacking `to_plan`, ran out of budget in the same situation). r3's expects `AZ` = 51 (it is 701); the
model kept changing correct code to satisfy it until LOOP-4 ended the run. `test1_report`: every run wrote
wrong tests (1, 1, 2 of 16, 19, 23), and their fair tests catch 8 of the 9 failed no-hook workspaces.

**Instrument fixes found here** (break-verify / HONEST-1): `test1_report` ran the spike's test command, which
runs nothing without a package `__init__`, and printed "0 tests" as if measured; it now uses the product
command and reports UNMEASURED when nothing ran. `trace` didn't recognise the product loop's
"model tests `…`: exit 1" verdict and showed only "exit 0"; fixed with a test.

**Reading.** The port works: the hook enforces its phases, and the mechanism fixes E06's bug every time. Its
cost is again the wrong frozen test, now visible earlier as `to_plan` or `blocked` instead of a budget ending.
That is the target of the planned variant (the model may delete a test it judges wrong, with a logged reason).

## D-044 (a): TEST-1, rule tests first, run by code — 2026-10-05 · **not the default; opt-in (D-049)**

**Method.** `spikes/p0/loop.py --test-first`: phase "tests" lets the model write only into `tests_model/`;
`tests_ready` checks by code that its tests compile, run, and fail on the start state; then phase
"implement" freezes them and `done` needs `tests/` and `tests_model/` green. Main model, `fast-16k`,
E01–E10, 20 steps, 3 runs, against `ab-noframe`. Diagnostics: `spikes/p0/test1_report.py` judges each
model test against the reference (fails there = wrong: demands more than the task states) and against
the failed baseline workspaces (a catch counts only by a test that passes on the reference).

**Keep criterion, fixed before the runs** (commit `26d12f0`): E06 ≥ 2 of 3 or pass@1 +10 points; no
3/3 item drops; budget endings ≤ 1 of 30; extra time per item under +50%.

```bash
uv run python -m spikes.p0.run --model p0 --label t1-r1 --tier p0 --test-first
uv run python -m spikes.p0.ab_report ab-noframe t1 E01,E02,E03,E04,E05,E06,E07,E08,E09,E10
uv run python -m spikes.p0.test1_report t1
```

| Metric | Baseline | TEST-1 |
|---|---|---|
| pass@1 | 83% | 90% |
| pass@3 / pass^3 | 90% / 70% | 100% / 80% |
| hidden tests | 200/210 | 199/210 |
| E06 / E07 / E09 | ✗✗✗ / ✓✓✗ / ✓✓✗ | ✓✓✓ / ✓✓✓ / ✗✗✓ |
| E01 | ✓✓✓ | ✓✓✗ |
| endings | 30 accepted | 27 accepted, 3 budget |
| mean time / steps per item | 25.2 s / 5.4 | 63.0 s / 10.0 |

| Condition | Result |
|---|---|
| E06 ≥ 2/3 or pass@1 +10 | ✓ (E06 3/3) |
| no 3/3 item drops | ✗ (E01 ✓✓✗) |
| budget endings ≤ 1/30 | ✗ (3/30) |
| time under +50% | ✗ (+150%) |

**Reading.** The strongest effect measured so far: E06 passed in every run (normal loop 0/9, naive 2/3,
review 0/6). The model's tests caught all 9 buggy baseline E06 workspaces, 2 of 3 failed E07 and all 3
failed E09 ones with tests that pass on the reference, so they did not share the model's blind spot.
It lost on cost: all 3 budget endings coincide with wrong frozen tests (E01 r3, E09 r1, r2: 2 tests
each that fail on the reference, e.g. an invented `calc(resolve=)` parameter on the E06 smoke); wrong
tests appeared in 7 of 30 items. Writing tests doubles the steps and lengthens the prompt.

**Why it failed, read in full** (`uv run python -m spikes.p0.trace t1`, READ-1):

| Run | Item | Cause, from the step trace |
|---|---|---|
| t1-r3 | E01 | From step 5 on `tests/` passes and `tests_model/` fails: the model chased its 2 wrong frozen tests for 15 steps. |
| t1-r1 | E09 | Made its own tests pass at step 17 and broke `tests/` doing it, then went in circles in `sheet.py` (LOOP-1 three times). |
| t1-r2 | E09 | Never ran a test: re-read its own test file 6 times and `parser.py` 5 times. No guard covers repeated reads, and those files were already shown in the prompt. |

Two harness findings from the same reading: in TEST-1 mode LOOP-1 falsely says "the files are exactly as they were after step 0" after the model writes its test file, because the guard hashes only `sheet/` (the hook port must hash every writable folder); and repeated identical `read_file` calls are an unguarded loop.

**Two instrument fixes found on the smoke** (break-verify, D-048 f): a wrong test failing on buggy code
had counted as a catch, and unittest counts a module that can't import as 1 test (now the methods are
counted). `py_compile` needed a writable `__pycache__` the sandbox doesn't allow (now `compile()`).

**Decision (D-049).** Not the default; opt-in per plan item, ported as the first moment hook. A cheaper
variant (the model may delete a test it judges wrong, with the reason logged; ≤ ~5 tests) targets the
budget endings' cause and gets its own criterion before any run.

## D-040 (b): guard audit against PRIN-12 — 2026-10-04

Each guard checked against the four rules: fires at the **moment** · has a **clearing** condition ·
**loud** when it cannot work · **no word-for-word repeats**.

| Guard | Moment | Clearing condition | Loud when off | Repeats |
|---|---|---|---|---|
| OUT-1 prompt fit | before every model call | the prompt fits after trimming | refuses with "prompt does not fit" | — |
| STEP-1 cutoff | when a step ends at the token limit | a valid action | ends the run as `error` | same text, at most twice |
| LOOP-1 circle | right after the edit | the files leave the earlier state | — | names the step it returned to |
| LOOP-2 untested edits | right after the edit | a test run resets the count | — | moving count ("3 times", "4 times") |
| LOOP-4 escalation | second circle | the run ends `blocked` | — | once |
| ACCEPT-0 | run start | a sharper acceptance command | refusal + EV; **was silent when switched off → fixed** | once |
| GATE-1 | at `done` | the gate passes | each gate is an EV | per failure, names the gate |
| SIM-1 | when a link is written | link to an original instead | refuses + metric | per attempt |
| ANC-10 review flag | after a commit | `clear_review` | **was silent without git → fixed** | once per commit |
| Outside edits (D-024) | before each step | known once reported | **was silent without git → fixed** | once per new file set |
| D-035 dirty tree | run start | commit your changes | refusal | once |
| LOOKUP-1 search | every search | — | warns on an incomplete index | — |
| Model check | run start | `lc model up` | refusal names the command | once |

**Finding.** Rules 1, 2, and 4 held for every guard. Rule 3 failed in one place: without git (and with
ACCEPT-0 switched off), the outside-edit detection, the stale-decision check, and ACCEPT-0 simply did
not run, and nothing said so. **Fix:** the run summary (SUM-1) now has a `Checks off:` line, and
`report["checks_off"]` lists them; covered by `tests/test_run.py::test_prin12_summary_names_the_checks_that_did_not_run`.
