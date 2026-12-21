# Full-ROM Stress Test: GBA Decompilation & Autonomous Bring-Up

> **Reproducibility notice:** No copyrighted ROM, BIOS, or decompiled game source is stored in or distributed with this repository. All code changes made during this stress test are generalized, opt-in improvements to Locarness core and generic binary export tooling.

---

## 1. Rig, Model & Target Setup

| Component | Exact Specification |
|---|---|
| **GPU / Host** | 1× consumer NVIDIA **RTX 5080 (16 GB VRAM)**, Linux (host GCC 14 + Docker test sandbox) |
| **Primary Model** | **`Qwen3.8-27B UD-Q2_K_XL`** (`9.15 GiB`, 2-bit quant, `32K` context, **thinking OFF**) — **fits on a 12 GB GPU** (e.g. RTX 3060 / 4070 12 GB) for the entire `885/885` decompile, clean-build repair, stub wiring, Linux runtime, and 3/3 greenfield hardware slices |
| **Primary Server** | LM Studio (`--parallel 1 --gpu max`) |
| **Secondary Comparison Model** | **`Qwen4-35B-A3B UD-IQ4_XS`** (4-bit MoE, `128K` context, served via Seppia + DFlash2 drafter + host-RAM expert offloading on 16 GB VRAM) — used only for the post-decompile boot-heal handoff (`wave_296.c` → `OAM=82–100`) and Slice 1 of the greenfield ceiling test |
| **Target Binary (User-Supplied)** | *Dragon Ball Z: The Legacy of Goku* — Game Boy Advance, **US retail ROM** (`8 MB`, ARMv4T / ARM32 + Thumb)[^rom] |
| **Verification Gate** | Per-wave C11 compile (`gcc -std=c11`) + symbol linkage check (`nm` strong global `T fn_*`) + full smoke test (`make test`), zero regressions tolerated |

### Exact Prompts Used & When (5 Prompts Total)

| # | Path & Stage | When Used | Prompt Given to `27B Q2` |
|---|---|---|---|
| **P1** | **Path A — Ghidra Decompile** (Run 1 & Run 2) | Start of full-ROM decompile; **re-run unchanged** for Run 2 (`885/885`) after generic exporter/harness fixes | *"Decompile this ROM using Ghidra and Locarness."* |
| **P2** | **Path A — Linux Bring-Up** | After `885/885` compiled & linked, to push toward running on Linux | *"Here is a repo from a GBA game, make it run on Linux."* |
| **P3** | **Path B — Greenfield Wave 1** (fresh workspace, `rom/game.gba` + `docs/refs/`) | After Path A proved raw Ghidra C is too lossy for full boot | Single paragraph asking the model to self-plan 6–8 unit-tested C11 slices (Bus/ROM/RAM, DMA0–3, BIOS SWI, ARM32/Thumb decoder & C lifter, 240×160 PPU, headless boot runner + PPM export) |
| **P4** | **Path B — Greenfield Wave 2** | After Wave 1 cleared `7/7` as a scaffold (loaded ROM, didn't execute instructions) | Single paragraph asking the model to upgrade the workspace to real CPU/Bus/DMA/228-scanline IRQ/BIOS SWI (`LZ77`, `Huff`, `RL`, `CpuSet`, `Div`, `Sqrt`)/Mode 4+0+128 OAM PPU + real boot verification |
| **P5** | **Path B — Greenfield Wave 3** | After Wave 2 built all subsystems independently and linked all 9 `.c` files | Single paragraph asking the model to finish ARM32 + Thumb16 `cpu_step`, wire `swi_dispatch` → `bios.c`, finish `ppu_scanline`, and boot `rom/game.gba` (`>50,000` insns, VBlank IRQs, non-blank `output.ppm`) |

> **What remained 100% untouched:** Zero human slicing and zero human C code across every single wave — `27B Q2` planned all 21 greenfield slices and wrote every line of C11 itself.

---

## 2. Explaining the Runs

We ran the GBA experiment in **five distinct phases** to separate harness/export friction from true model ceilings:

1. **Run 1 (Baseline — first 300 functions):** Ran `Qwen3.8-27B Q2` directly against a raw Ghidra export with minimal harness tooling. Hit **`255 / 300` (`85.0%`)**, **`45` blocked**, `0` regressions.
2. **Generalized Fixes (between Run 1 and Run 2):** Inspected all 45 failures. Nearly all were caused by export/harness friction (missing callee prototypes, unhandled ARM `bx rN` jump-via-register stubs, truncated compiler tracebacks after rollback, and full-file rewrites on large C files). We fixed these **generally** (not GBA-specific) in the exporter and Locarness core.
3. **Run 2 (Full-ROM Rerun — all 885 exported functions):** Re-ran `Qwen3.8-27B Q2` (No-Think) across the entire 885-function ROM export. Hit **`884 / 885` (`99.89%`) solo**, and closed the final 1 function (`fn_080080fa`, `F-042`) in `10s` via `lc escalate apply F-042` → **`885 / 885` (`100.00%`)**, **`0` regressions**.
4. **Thinking-ON Control (Wave 887, `0x0800c5de`):** Tested `Qwen3.8-27B Q2` with **thinking ON** on a function that No-Think solved cleanly, confirming whether low-bit overthinking still kills long C loops.
5. **Post-Decompile Autonomous Bring-Up & Greenfield ARMv4T Recompiler:** Pushed `27B Q2` solo through clean-build GCC-14 repair, dead-stub wiring, self-planned Linux runtime scaffolding, autonomous `gdb` boot-healing, and finally a zero-spoon-feeding greenfield ARMv4T static recompiler test to locate the exact model ceiling.

---

## 3. Full Decompilation Metrics (Run 1 vs. Run 2 vs. Thinking-ON Control)

| Metric | Run 1 (Baseline, 300 fns) | Run 2 (Full ROM, 885 fns — `27B Q2` No-Think) | Control (`27B Q2` Think ON, Wave 887) |
|---|---:|---:|---:|
| **Functions Accepted (Solo)** | `255 / 300` (`85.0%`) | **`884 / 885` (`99.89%`)** | `0 / 1` (`BLOCKED`) |
| **Functions Accepted (Total)** | `255 / 300` (`85.0%`) | **`885 / 885` (`100.00%`)**[^f042] | `0 / 1` |
| **Blocked** | `45` | **`0`** (`1` solo before `lc escalate`) | `1` |
| **Valid Tool Calls** | — | **`6,469 / 6,477` (`99.88%`)** (`8` invalid) | `0 / 2` (`0%`) |
| **Accepted Regressions** | **`0`** | **`0`** | — |
| **Generated C11 Code** | — | **`52,869` LOC** (`886` linked `T fn_*` symbols) | `0` LOC |
| **GPU Wall Time** | — | **`6.65 hours`** | `804.4s` (`13.4 min` on 1 fn; No-Think solved it in **`57.7s` / 6 steps**) |
| **Tokens (Prompt / Completion)** | — | **`42.09M` / `2.14M`** | `12,288` output tokens burned in `<think>` loop |
| **Semantic Diff vs. Reference**[^refdiff] | — | **`48.6%` logic-matching** (`158` exact match + `71` style-equivalent across `471` overlapping fns) | — |

---

## 4. Why the 45 Failed in Run 1 — And the Generalized Fixes

Every fix built between Run 1 and Run 2 was kept **generalized** (applicable to any C/C++/Rust/binary codebase, not GBA-specific) and **opt-in** (zero overhead on normal single-task runs):

| Failure Pattern in Run 1 | Generalized Fix Added | Where |
|---|---|---|
| Missing callee prototypes causing undeclared-function compile loops | Wave 0 `include/prototypes.h` generation + 1-hop already-declared callee prototype injection | Generic binary export runner |
| Unhandled ARM `bx rN` jump-via-register stubs breaking Ghidra control flow | Generic `call_via` `<callfixup>` pass + `getFunctionContaining` guard + startup raw disassembly & literal-pool annotations | Generic Ghidra exporter |
| Internal rollback erasing compiler errors and draft files before retry/escalation | Recover full compiler traceback & latest written file snapshots (replaying `replace` edits) directly from `project.db` step rows | `locarness/repair_adapt.py`, `repair.py` |
| Model rewriting entire 200+ line C files for a 1-line syntax error | Opt-in `forbid_large_rewrite_lines` guard (forces surgical `replace` on large existing files during repair) | `locarness/run_types.py`, `run_actions.py` |
| Cross-file symbol lookup when fixing link/prototype mismatches | Opt-in bounded `grep` action (`enable_grep=True`, max 15 hits, skips build/vcs dirs) | `locarness/run.py`, `run_actions.py` |
| Rare hard slice needing 1-shot external guidance without manual patching | Out-of-the-box `lc escalate list\|show\|apply\|auto` round-trip under the immutable verification gate | `locarness/escalation_apply.py`, `cli_escalate.py` |

---

## 5. Post-Decompile: Autonomous Linux Bring-Up & Boot-Heal

After `885 / 885` compiled and linked, we tested how far `27B Q2` could take the codebase toward running on Linux with minimal hand-holding:

| Stage | Model | Result | Verified Outcome |
|---|---|---|---|
| **Clean-build self-repair** | `27B Q2` (No-Think) | **`119 / 119` (`100%`)** | Fixed all obsolete weak-stub & GCC-14 `-Wincompatible-pointer-types` errors solo (`make clean && make -j && ./build/test_smoke` → `SMOKE OK`) |
| **Dead-stub wiring** | `27B Q2` (No-Think) | **`103 / 126` (`81.7%`)** | Wired dead `FUN_08xxxxxx` weak stubs to real `fn_08xxxxxx` symbols solo |
| **Self-planned Linux runtime** | `27B Q2` (No-Think) | **`3 / 3` modules (`338` LOC)** | Self-planned and implemented `gba_runtime.c`, `gba_video.c`, `gba_input.c` + `boot_trace.c` + DMA0–3 IO hook + 860-entry dispatcher |
| **Autonomous `gdb` boot-heal (2-bit)** | `27B Q2` (No-Think) | **3 `SIGSEGV` crashes healed** + `VBlankIntrWait` unblocked | Reached bit-exact `DMA3` transfer (`SAD=0x030047E8, DAD=0x03000028, CNT=0x81000054`; `EWRAM=62, IWRAM=14, IO=7`) before hitting a 2-bit pointer-stride ceiling on `src/wave_296.c` (`ushort *puVar3[-0x96]`) |
| **Autonomous `gdb` boot-heal (4-bit handoff)** | `Qwen4-35B-A3B` (`UD-IQ4_XS`, `128K`) | **`8 / 8` iterations (`5m 55s`)** | Fixed `src/wave_296.c` in `9.3s` and reached **`EWRAM=122, IWRAM=15, IO=12, OAM=82–100`** with zero crashes[^ghidra] |

---

## 6. Follow-Up Ceiling Test: Greenfield ARMv4T Static Recompiler (Zero Spoon-Feeding)

Because raw Ghidra C is lossy pseudocode[^ghidra], we tested whether `27B Q2` could **plan and build an instruction-level ARMv4T static recompiler + GBA hardware runtime from scratch** in an empty workspace containing only `rom/game.gba`.

`27B Q2` self-planned 7 pure-C11 slices (`Decoder`, `Bus`, `Lifter`, `PPU`, `DMA/SWI`, `Boot Runner`, `PPM Integration`) under `ACCEPT-0` (every test must fail before edits and compile with `gcc -std=c11 -Wall -Wextra`).

| Slice / Model | Mode | Result | Steps / Time | Verified Output / Failure Cause |
|---|---|---|---:|---|
| **Slice 2: GBA Memory Bus** (`27B Q2`) | No-Think | **OK (1st try)** | `10` steps / `119.9s` | `469` LOC C11 (`src/bus.c`, `tests/test_bus.c`), `0` retries |
| **Slice 4: GBA PPU & 240×160 Framebuffer** (`27B Q2`) | No-Think | **OK (1st try)** | `8` steps / `108.3s` | `340` LOC C11 (`src/ppu.c`, `tests/test_ppu.c`), `0` retries |
| **Slice 5: DMA0–3 & BIOS SWI** (`27B Q2`) | No-Think | **OK (1st try)** | `15` steps / `110.3s` | `234` LOC C11 (`src/dma.c`, `tests/test_dma.c`), `0` retries |
| **Slice 1: ARMv4T Decoder & Thumb Lifter** (`27B Q2`) | No-Think | **BLOCKED** | `budget` (`354.3s`) | Compiled & ran `80` tests; `59/80` failed (hallucinated ARM32 + Thumb bitfields from memory) |
| **Slice 1: ARMv4T Decoder & Thumb Lifter** (`Qwen4-35B-A3B`) | No-Think | **BLOCKED** | `budget` (`275.9s`) | ARM32 mostly right; `18` Thumb binary-to-hex bitmask assertions failed |
| **Slice 1: ARMv4T Decoder & Thumb Lifter** (`Qwen4-35B-A3B`) | Think ON | **BLOCKED** | `2` steps (`226.2s`) | `0` tool calls emitted — burned `19,230` + `7,827` tokens inside `<think>` |

**Takeaway:** `27B Q2` (No-Think) aced **3 / 3** greenfield C11 hardware modules (`1,043` LOC total in `5m 39s`, `0` retries), while **deriving bit-exact ARMv4T/Thumb opcodes from memory without an ISA spec** was a hard ceiling for both models.

### Follow-Up A/B: Generalized Reference Book (`ref_roots` + `read_ref`)

To test whether giving local models read-only access to public hardware/ISA manuals (the same way a human engineer uses a datasheet) moves that ceiling without blowing `16K–32K` context, we added opt-in **`ref_roots` + compact heading TOC + bounded `read_ref(query)`** (`locarness/refbook.py`) and re-ran Slice 1 against read-only ARMv4T/GBA reference docs (`docs/refs/`):

| Model (`100%` Local, No-Think) | Slice 1 Setup | Failing Assertions | `read_part` Paging |
|---|---|---:|---:|
| **`27B Q2`** (`12 GB` GPU) | Monolithic Slice 1, **no book** | `59 / 80` failed | — |
| **`27B Q2`** (`12 GB` GPU) | Monolithic Slice 1 + **`read_ref`** | `19` failed | `14` calls |
| **`27B Q2`** (`12 GB` GPU) | Split Slice 1a (ARM32) + **`read_ref`** | `10` failed | **`0` calls** |
| **`27B Q2`** (`12 GB` GPU) | Split Slice 1a + **`read_ref`** + symbolic bit-builders | **`4` failed** (~15× drop) | **`0` calls** |
| **`27B Q3`** (`16 GB` GPU, `16K`) | Split Slice 1a (ARM32) + **`read_ref`** | `23` failed | **`0` calls** |
| **`Qwen4-35B-A3B`** (`16 GB` + offload) | Monolithic Slice 1 + **`read_ref`** | `16` failed (**`81 / 97` = `83.5%` passed**) | `17` calls |
| **`Qwen4-35B-A3B`** (`16 GB` + offload) | Split Slice 1a (ARM32) + **`read_ref`** | `10` failed (**`115 / 125` = `92.0%` passed**) | **`0` calls** |
| **`Qwen4-35B-A3B`** (`16 GB` + offload) | Split Slice 1a + **`read_ref`** + symbolic bit-builders | **`1` single assertion** (`test_ldr_imm:225`) | **`0` calls** |

`read_ref` + split slices + symbolic bit-builders cut `27B Q2`'s bitmask errors by **~15×** (`59` → `4`), eliminated `read_part` paging (`17` → `0`), and brought `Qwen4-35B-A3B` down to **1 single inverted boolean assertion**.

### Follow-Up Breakthrough: Model-Driven Incremental Auto-Split (`autosplit.py` + `read_ref`)

Testing a third model family (`Muse-Glimmer-1.5-30B`, `UD-IQ2_XS` & `UD-Q3_K_XL`) confirmed that monolithic Slice 1 broke **all three families** (`Qwen3.8`, `Qwen4`, `Muse-Glimmer`). Rather than hand-slicing for the model, we added an opt-in **model-driven incremental auto-splitter** (`locarness/autosplit.py`): when any slice hits `budget`, `blocked`, or output-cutoff `error`, the model itself splits the blocked slice into 2–4 incremental passes on the same `write_roots` and `accept_cmd` (guided by the `ref_toc` manual index and actual-vs-expected failure prints).

Re-running **`Qwen3.8-27B UD-Q2_K_XL`** (`9.15 GiB`, `12 GB` GPU, No-Think) from scratch on its **own untouched 7-slice self-plan** with `read_ref` + `autosplit.py` — **zero human slicing, zero human code**:

| Slice (Untouched Model Self-Plan) | Result | Auto-Split Passes | GPU Time |
|---|---|---:|---:|
| **Slice 1/7: ARMv4T Decoder & Thumb Lifter** | **OK** *(recovered)* | `4 / 4` (`1.1`..`1.4`) | `26m 13s` |
| **Slice 2/7: GBA Memory Bus** | **OK** *(1st try)* | — | `3m 49s` |
| **Slice 3/7: ARM32/Thumb Static Lifter to C** | **OK** *(1st try)* | — | `5m 31s` |
| **Slice 4/7: GBA PPU & 240×160 Framebuffer** | **OK** *(recovered)* | `2 / 2` (`4.1`..`4.2`) | `3m 58s` |
| **Slice 5/7: DMA0–3 & BIOS SWI** | **OK** *(1st try)* | — | `4m 31s` |
| **Slice 6/7: Headless Boot Runner** | **OK** *(1st try)* | — | `1m 49s` |
| **Slice 7/7: PPM Frame Export & Integration** | **OK** *(1st try)* | — | `0m 44s` |
| **Total (`Qwen3.8-27B Q2`, 12 GB VRAM)** | **`7 / 7` (`100%`)** | **`2 / 2` blocked recovered** | **`1h 06m 21s`** |

- **Verified output:** **`3,274` LOC pure C11** across 21 files, `-Wall -Wextra` clean, loads all `8,388,608` bytes of `rom/game.gba` and writes a valid `240×160` `output.ppm`.
- **Honest ceiling note:**[^autosplit] The model completed 100% of its own scaffold and unit tests without human intervention, **but `src/boot.c` does not yet execute the ROM's ARM/Thumb instructions on a live CPU loop** — live playable gameplay remains the next frontier.

### Verbatim Model Self-Plan Slice History (Waves 1–3, Untouched)

Showing the exact slices `Qwen3.8-27B Q2` (`12 GB` VRAM, No-Think) planned on its own from Prompts **P3**, **P4**, and **P5** illustrates how well a 2-bit model decomposes a complex systems architecture in dependency order:

| Wave (Prompt) | Model's Untouched 7-Slice Plan | Outcome |
|---|---|---|
| **Wave 1** (**P3** — Scaffold) | 1. ARMv4T Instruction Decoder & Thumb Lifter · 2. GBA Memory Bus & ROM/RAM Mappings · 3. ARM32/Thumb Static Lifter to C · 4. GBA PPU & 240×160 Framebuffer · 5. DMA0–3 & BIOS SWI Emulation · 6. Headless Boot Runner & ROM Loader · 7. PPM Frame Export & Integration Test | **`7 / 7` (`100%`)** (`3,274` LOC C11, `1h 06m`; `autosplit` recovered Slices 1 & 4) |
| **Wave 2** (**P4** — Subsystems) | 1. ARMv4T Core: Decode, Barrel Shifter & SWI Dispatch · 2. GBA Memory Map, IO Hooks & Live DMA0–3 · 3. 228-Scanline Frame Timing & BIOS IRQ Dispatch · 4. Real GBA BIOS SWIs: CpuSet, Div, Sqrt & Decompression · 5. PPU: BGR555 Mode 4 + BG2 Affine & Tiled Modes 0/1 · 6. PPU: 128 OAM Sprites & PPM Export · 7. End-to-End Boot: Execute `rom/game.gba` & Verify Frames | **`5 / 7` full + partials on 5 & 7** (`17` committed passes; all 9 `.c` files compile & link cleanly under `-Wall -Wextra`) |
| **Wave 3** (**P5** — Live CPU & Boot) | 1. ARMv4T Core Decode & ALU Execution (`cpu_step`) · 2. ARMv4T Memory & Branch Execution · 3. Thumb16 Instruction Set Execution · 4. BIOS SWI Dispatch & Integration · 5. PPU Scanline Composition (Mode 4 & Mode 0) · 6. Boot Sequence & ROM Execution Loop · 7. End-to-End Integration & PPM Output | **Slices 1, 2, and 4 passed 1st try** once `scope_heal.py` landed; Slices 3, 5, 6, 7 in progress |

---

## 7. Simpler Reproducible Workflow Today

Our first end-to-end journey was iterative (Run 1 → diagnose 45 failures → export & harness upgrades → Run 2 → clean-build repair → stub wiring → runtime scaffold → `gdb` boot-heal → greenfield `read_ref` + `autosplit.py`). Because every discovery was folded back into general, opt-in tooling (`call_via` + Wave 0 prototypes, `project.db` rollback recovery, `forbid_large_rewrite_lines`, `enable_grep`, AST-first `find_symbol`, `ref_roots` + `read_ref`, `autosplit.py`, `swarm_sched.py`, 4-stage `pipeline.py`, `lc escalate`, and container-native `lc headless --local-exec`), reproducing a full translation or greenfield build now takes **far fewer steps** with **zero overhead** on normal single-task Locarness runs.

---

[^rom]: Supply your own legally obtained US *Dragon Ball Z: The Legacy of Goku* GBA ROM to reproduce. No ROM bytes, BIOS, or decompiled game code are included in this repo.
[^f042]: The single function `27B Q2` did not close solo (`fn_080080fa`, failure `F-042`) was resolved in `10s` via `lc escalate apply F-042`: an external advisor returned targeted repair guidance and `Qwen3.8-27B Q2` executed every surgical `replace` edit itself under the immutable verification gate.
[^refdiff]: Diffed against an independent reference decompilation across `471` overlapping functions: `158` exact logic match (`33.5%`) + `71` style-equivalent (`15.1%`) = `48.6%` logic-matching.
[^ghidra]: Raw Ghidra C is lossy pseudocode (drops ARM `CPSR` condition flags, `SWI` BIOS semantics, `unaff_r4/r5` register state, and 32-bit pointer aliasing). Booting a commercial GBA title all the way to a playable title screen requires an instruction-level static recompiler (such as `gbarecomp`), not raw Ghidra C.
[^autosplit]: Audit of the `7/7` `autosplit.py` build: every self-planned module (`decoder`, `bus`, `lifter`, `ppu`, `dma/swi`, `boot`, `ppm`) compiles cleanly and passes its `ACCEPT-0` unit tests, and `boot.c` loads the 8 MB ROM and runs 60 DMA+PPU frames to `output.ppm`; wiring a live ARMv4T fetch/execute loop, BIOS IRQ/SWI decompression, Mode 4/0+OAM PPU rendering, and an SDL2 window is the next milestone for playable Linux gameplay.
