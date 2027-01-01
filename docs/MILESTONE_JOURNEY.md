# Locarness Milestone Journey: Every "Ceiling" That Turned Out to Be a Door

> **Core thesis:** Across months of testing a **9.15 GB 2-bit local model (`Qwen3.8-27B UD-Q2_K_XL`, 12 GB VRAM fit, No-Think)** on real benchmarks and a full 8 MB GBA ROM, almost every time we thought we had hit an absolute model ceiling, inspecting `project.db` showed it was actually a **harness gap** — and one small, general-purpose change in Locarness opened a new door.

---

## The Journey at a Glance

| # | The "Ceiling" We Thought We Hit | What `project.db` Actually Showed | The General Locarness Door That Opened | Verified Jump |
|---|---|---|---|---|
| **1** | **Local 2-bit models can't code reliably** (`8/24` on 3×8 probe suite, `463` regressions across 13 models) | Long chat history caused drift; thinking loops burned tokens; models rewrote whole files and broke earlier tests | Stateless fresh prompt + `PROVE-1` gates + `VIEW-1` + `LOOP-5` + AST mini-map | **`8/24` → `23/24` (`95.8%`)** on `27B Q2` · **`24/24` (`100%`)** on `27B Q3` & `Qwen4` · **`0` regressions** across 312 runs (`4.6×` faster) |
| **2** | **Full-ROM decompilation stalls at 85%** (`255/300` on an 8 MB GBA ROM, `45` blocked) | Missing callee prototypes, unhandled `bx rN` stubs, rollback erasing compiler errors before retry, 200-line rewrites for 1-line typos | Wave 0 prototypes + `project.db` rollback traceback recovery + `forbid_large_rewrite_lines` + bounded `grep` + `lc escalate` | **`255/300` → `884/885` (`99.89%`) solo → `885/885` (`100%`)** (`6,469/6,477` valid calls = `99.88%`, `0` regressions, `52,869` LOC C11, `6.65h`) |
| **3** | **2-bit models can't debug real crashes on Linux** | GCC-14 strictness + dead weak stubs + runtime `SIGSEGV` crashes | Clean-build self-repair + autonomous `gdb` crash-heal loop | **`119/119` (`100%`)** GCC-14 clean-build · **`103/126`** stubs wired · **3 `SIGSEGV` crashes healed solo** → bit-exact `DMA3` transfer *(4-bit `Qwen4` took over at `wave_296.c` → `8/8`, `OAM=82–100`)* |
| **4** | **Models hallucinate hardware bit-encodings from memory** (`59/80` failed on `27B Q2`; `18` Thumb fails on `Qwen4`) | Models were forced to recall 19 Thumb16 + ARMv4T bit-encoding tables from memory without a manual | **Reference Book (`refbook.py` / `read_ref`)** — read-only public manuals (same as a human reading a datasheet) + symbolic bit-shift test inputs | Bitmask fails dropped **~15×** (`59` → `4` on `27B Q2`, **`1`** single assertion on `Qwen4`), `read_part` paging dropped `17` → `0` |
| **5** | **Monolithic slices break all 3 model families** (`Qwen3.8`, `Qwen4`, and `Muse-Glimmer` all hit budget/token cutoffs trying to write a full module in one shot) | Even with `read_ref`, writing a full 300–500 LOC subsystem + tests in a single pass overflowed step/output budgets | **Incremental Diffusion-Style Implementation (`autosplit.py`, opt-out, depth 2)** — build *skeleton → detail → polish* in 2–4 model-proposed passes on the same `write_roots` & tests, with anti-scope-creep guard | Untouched 7-slice greenfield plan jumped to **`7/7` (`100%`)** (`3,274` LOC C11, `1h 06m`, zero human slicing/code: recovered Decoder `4/4`, PPU `2/2`); Wave 2 BIOS SWIs (`CpuSet`, `Div/Sqrt`, `LZ77`, `Huff`, `RL`) cleared **`4/4`** |
| **6** | **Wave 2 & Wave 3 subsystems keep hitting `LOOP-5` blocks** (looked like CPU/PPU complexity ceiling) | Auditing all **`66` failed runs** in `project.db` proved **`23/23` (`100%`)** of `LOOP-5` blocks were **read-loops on locked/missing files** (`tests/test_cpu_decode.c`, `src/cpu.h` omitted from `write_roots`) or missing `gcc` link files (`src/bus.c`) | **`scope_heal.py`** (core): auto-pairs sibling `.c`/`.h`, includes `accept_cmd` test files, dynamically widens `write_roots` on retry, and **`heal_link_cmd`** auto-adds missing C/C++ link sources on `undefined reference` | Wave 2 cleared **17 passes** (`Bus`, `DMA`, `228-scanline IRQ`, `LZ77`/`Huff`/`RL` BIOS, `Mode 0/4`, `128 OAM Sprites`); Wave 3 **Slices 1, 2, and 4 all passed on the 1st try** once `scope_heal` landed (`0` retries needed) |
| **7** | **Hard to evaluate outside our local Docker setup** | External harness leaderboards require container-native headless execution with custom `/v1` endpoints and explicit token limits | **`lc headless --local-exec`** (`cli_headless.py`) with opt-out depth-2 `autosplit` + `scope_heal` wired directly in | Shipped **`v0.2.1`** publicly — satisfies **6/6** external leaderboard requirements, zero telemetry |
| **8** | **9B dense models stall at 48% on multi-file tasks** (`Qwen3.5-9B Q8_0`: `1/8 FULL`, `35/73 = 47.9%`, `67` regressions) | Forensic step audits of `store.db` showed the harness itself clipped `34/36` auto-test digests & raise-site locals, omitted post-edit hunks, let mid-JSON cutoffs drop steps, and allowed 8k-token No-Think `"note"` rambles | Unclipped auto-test digests + `--locals` + hunk echo + `clean_feedback` + `descriptive_tools` + `step_turns=continue_all` + `note_max_length=350` + 2-step No-Think cooldown + `#36` Slicing Archetypes | `9B Q8` jumped **`35/73 (47.9%) → 56/73 (76.7%)`** (`5/8 FULL`, **`0` regressions**, **`0` invalid steps**) |
| **9** | **Recovery loops waste 40% of GPU time & wipe near-complete work** (42-run ROI audit across ~13h of 9B runs) | Binary `restore_workspace` wiped `31/31 + 6/8` progress on `E09`; intermediate `compileall` autosplit (`53.9m/win`, `64.4%` fake-accepted), `self_rescue` (`5.3%` win), and post-accept `edge_audit` (`0%` win) burned 306m; NOOP resend storms burned 90m | **`#37` Best-Checkpoint & Cross-Restart Ratchet** (`ratchet.py`), **`NOOP-CIRCUIT=3`**, opt-in `--edge-audit`, `--no-self-rescue`, and simplified 3-stage recovery (*Attempt 1 → Repair Try 1–2 → Clean-Slate Attempt 2*) | **`9B Q8` all-time record: `7/8 ACC`, `5/8 FULL`, `65/73 (89.0%)` hidden, `0` reg, `0` inv** (`E09` first-ever `11/11 FULL`, `E19` `10/10` in `21.7s`) |
| **10** | **Small-model guardrails slow down 27B models** (`27B Q2` hit `8/8 FULL` in `99` steps on `v9-simple`, but took `27.5m` vs `12.3m` baseline) | Step-by-step latency decomposition proved `v9-simple` cut 27B steps `-13%` (`114.3 → 99`, `E15` `33 → 15` via AST-hint pivot), *but* two 9B knobs (`--auto-think` on Attempt 1 + `files_first=false`) added `12m` of unneeded Think-ON calls and disabled KV-cache reuse, while `note_max_length=350` clipped 27B inline traces | **Capability-Tier Tuning (`#39`):** keep the Universal Signal Core (`clean_feedback`, `descriptive_tools`, AST hints, `#37` Ratchet, 3-stage recovery), but set `files_first=true`, `--auto-think` OFF on Attempt 1, and `note_max_length=700` for `27B+` | **`27B Q2`: `8/8 FULL` (`73/73 = 100%`), `0` reg, `0` inv, `93` final steps** — cut `E06–E16` wall time **-55% (`26.1m → 11.7m`, `1.6×–3.0×` faster on every task)** |

---

## Three Unexpected Discoveries Along the Way

### Why It Works: Breaking Quantization Error Compounding
Quantization research shows that low-bit weights (`Q2`–`Q4`) rarely destroy high-level understanding in one shot; instead, they trigger **autoregressive error cascading** — a small rounding slip early in a long chat or `<think>` chain gets fed back as ground truth and snowballs across steps. Locarness's verified receipts directly reflect this:

- **Cutting the chain (Stateless + No-Think):** Resetting every step to ground truth (real files + real test output) lifted `Qwen3.8-27B Q2_K_XL` (`9.3 GB`) from **`8/24` (`33.3%`) → `23/24` (`95.8%`)** with **`0` regressions** and **`9.3×` fewer output tokens** ([BENCHMARKS.md](BENCHMARKS.md)), and turned Wave 887 from **`0/1` (`804.4s` in `<think>`) → solved in `57.7s` / `6` steps** ([GBA_RECOMPILE_BENCHMARK.md](GBA_RECOMPILE_BENCHMARK.md)).
- **Applying external knowledge instead of memorizing it (`read_ref` + symbolic bit-shift inputs):** Giving `27B Q2` read-only reference manuals and symbolic expressions instead of raw hex constants cut ARMv4T/Thumb16 failures **~15× (`59/80` → `4` failed)** — and brought `Qwen4-35B-A3B` down to **1 single assertion** ([GBA_RECOMPILE_BENCHMARK.md](GBA_RECOMPILE_BENCHMARK.md)). This generalizes to any spec-heavy domain (protocols, parsers, hardware, binary formats).
- **Keeping each edit short (`autosplit.py`):** Incremental 2–4 pass splitting prevented long-output drift and lifted `27B Q2` to **`7/7` (`100%`)** on its untouched greenfield plan (`3,274` LOC C11).

1. **Even a 2-bit model obeys strict rules tightly — when the harness enforces them.**
   - Under `ACCEPT-0` and `PROVE-1`, `Qwen3.8-27B Q2` maintained **`99.88%` valid tool calls** (`6,469/6,477`) and **`0` regressions** across 885 functions, refused to silently weaken tests, and spotted its own bugs the moment assertions printed `actual vs expected`.
2. **Turning Thinking OFF beats Thinking ON on low-bit local models.**
   - Controlled A/B on Wave 887: `27B Q2` with **Thinking ON** burned `12,288` tokens in `<think>` for `804.4s` and emitted **`0/2` valid tool calls (`BLOCKED`)**; **No-Think** solved the exact same function in **`57.7s` / `6` steps**. Same pattern repeated on `Qwen4-35B-A3B` and `Muse-Glimmer-1.5-30B`.
3. **Every failure collapses into the *Triage Trinity*:**
   - **Too Big** (`budget` / token-cutoff `error` with active edits) → **`autosplit.py`** (enabled by default, depth 2, zero overhead on passing runs).
   - **Missing Knowledge** (missing spec/datasheet/magic constant) → **`read_ref`** (Reference Book).
   - **Missing Prework / Scope Lock** (`LOOP-5` read-loop or `write_roots`/linker rejection on an outside project file) → **`scope_heal.py`** (auto-normalize + dynamic `write_roots` widening + `heal_link_cmd`).

---

## Honest Current Frontier (Where We Are Right Now — `v0.3.1`)

- **Done & verified (`v0.3.1`):**
  - **9B dense microscope (`Qwen3.5-9B Q8_0`):** Lifted from `35/73 (47.9%, 67 reg)` → **`65/73 (89.0%), 7/8 ACC, 5/8 FULL, 0 reg, 0 inv`** under the simplified 3-stage pipeline + `#37` Best-Checkpoint & Cross-Restart Ratchet + `NOOP-CIRCUIT=3`.
  - **27B 2-bit tier (`Qwen3.8-27B Q2_K_XL`):** **`8/8 FULL (73/73 = 100%), 0 reg, 0 inv, 93 final steps`** (`11.7m` across `E06–E16`), proving the Universal Signal Core cuts steps on 27B while Capability-Tier knobs (`files_first=true`, Attempt-1 No-Think, `note_max_length=700`) preserve full KV-cache speed.
  - **GBA stress test:** Full 885-fn decompile (`100%`), `7/7` (`100%`) unassisted greenfield scaffold, Wave 2 hardware/BIOS/PPU subsystems (`17` passes), Wave 3 ARM32 wiring.
- **Next up (`v0.4.0`):** Validate `v0.3.1` on larger real-repo **SWE-bench Verified / Terminal-Bench** runs with `27B` / `35B-A3B`, then ship **#40 Capability-Tier Presets (`small | medium | large`) & self-documenting config UX**.

---

## Diagnostic Reframing & Failure Attribution Ratio

A recurring lesson across every phase of this project is that **failures should not be attributed to model weights until the execution environment has been audited**:

| Observation | Initial Interpretation | Better Interpretation |
| :--- | :--- | :--- |
| Model fails compilation | Model cannot code | Investigate tools, prototypes, and diagnostics |
| Model repeatedly fails a large task | Model lacks capability | Investigate task decomposition (`autosplit`) |
| Model implements components incorrectly | Model lacks knowledge | Investigate reference availability (`read_ref`) |
| Model passes unit tests but fails integration | Model lacks reasoning | Investigate test coverage, `write_roots`, and contracts |
| Model repeatedly fails despite improved conditions | Possible capability ceiling | Investigate genuine model limitations |

### Retrospective Failure Attribution Ratio (Same `Qwen3.8-27B Q2` Weights)

Classifying each initially blocked GBA milestone by primary root cause (*Harness limitation*, *Missing information*, *Task decomposition*, *Implementation/integration*, *Model capability*, *Inconclusive*) shows how many blocked tasks became successful purely through environmental fixes — **with zero weight changes**:

| Phase | Initially Blocked | Primary Root Cause Class | Recovered Without Weight Changes |
| :--- | :---: | :--- | :---: |
| **Path A — 885-fn Decompile (Run 1 → Run 2)** | `45` (in first 300) | Harness limitation + export diagnostics (`44/45`) · Model/escalation (`1/45`, `F-042`) | **`44 / 45` (`97.8%`)** |
| **Path B — Wave 1 (`gba-autosplit-test`)** | `2 / 7` (Slices 1, 4) | Missing information (`read_ref`) + Task decomposition (`autosplit`) | **`2 / 2` (`100%`)** |
| **Path B — `gba-clean-v024` Wave 1** | Stopped at `1 / 6` (`2.3.1`, `6.1.1`) | Harness limitation (`read_ref` loop, `replace` indent, `autosplit` `final_gate`) | **`5 / 5` remaining modules (`100%`)** |
| **Path B — `gba-clean-v024` Slice `6.2.2`** | `1` (`verify_real_boot.py`) | Implementation/integration (narrow Slice 2 test + `write_roots` boundary) | *Under test in Wave 2* |
| **Path A — `src/wave_296.c` pointer stride** | `1` (`boot-heal`) | **Model capability** (2-bit ceiling; solved by `Qwen4-35B-A3B Q4` in `9.3s`) | **`0 / 1`** (genuine ceiling) |
