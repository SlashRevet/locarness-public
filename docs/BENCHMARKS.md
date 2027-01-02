# Locarness Benchmarks & Receipts

All numbers below are pure Docker-scored runs with **zero hidden-test peeking**. Compact, auditable receipts (`summary.json`, SWE-bench `predictions_*.jsonl`, per-task metadata, and official `swebench==4.0.4` grading reports) are committed under [`benchmarks/results/`](../benchmarks/results/).

---

## 1. Real-World Pilot: SWE-bench Verified (30 Stratified Tasks)

> **Methodology note:** This 30-task pilot used a **lightweight Locarness-style adapter** inside each SWE-bench Docker container (No-Think + 0-LLM top-level minimap + on-demand Python AST `outline_file`/`read_part` + auto `py_compile` + `LOOP-2` test-after-edit gate + 1 bounded `F-001` repair pass) — **not** the full `locarness` SQLite harness with repo-wide `init_ast_anchors`, pre-written `tests_proof/` (`prove`), `write_roots` lock, or grammar-constrained decoding. Because `+1` resolved (`10/28` vs `9/28`) on a single-pass `N=28` sample is within sampling noise, the main validated signal of this pilot is **accuracy parity/slight edge at 5.76× faster wall time and 11.6× fewer completion tokens**; a larger per-repo wave running the full Locarness harness is planned to measure accuracy lift with statistical power.

Deterministic (`seed=42`) stratified 30-task subset across all 12 repositories in `princeton-nlp/SWE-bench_Verified` (`django` 12, `sympy` 4, `sphinx` 3, `matplotlib` 2, `scikit-learn` 2, plus 1 each from `astropy`, `flask`, `pylint`, `pytest`, `requests`, `seaborn`, `xarray`). Graded by the official **`swebench==4.0.4`** Docker evaluator (`0` infra errors; both arms hit the same 2 rootless-overlayfs `matplotlib` image extraction errors, leaving **28 identical runnable tasks**).

- **Model & Server:** `Qwen4-35B-A3B UD-Q4_K_XL` (`llama-server`, `-ngl 99 -c 32768 -np 1 -fa on -ctk q8_0 -ctv q8_0`, 2× RTX 3090 48 GB VRAM)
- **Receipts:** [`benchmarks/results/swebench_verified_30/`](../benchmarks/results/swebench_verified_30/)

| Arm | Officially Resolved | Non-Empty Patches | Wall Time | Prompt Tokens | Completion Tokens |
|---|---:|---:|---:|---:|---:|
| **Locarness (No-Think + AST)** | **10 / 28 (35.7%)** *(33.3% of 30)* | **14** | **16.4 min** | **2,689,621** | **45,621** |
| **Plain (Think ON)** | **9 / 28 (32.1%)** *(30.0% of 30)* | **11** | **94.4 min** | **3,352,765** | **528,521** |
| **Delta (Locarness vs Plain)** | **+1 solved (+3.6%)** | **+3** | **5.76× faster** | **−19.8%** | **11.6× fewer** |

- **Resolved by both (6):** `django__django-14238`, `django__django-14373`, `django__django-15104`, `pallets__flask-5014`, `pydata__xarray-4629`, `scikit-learn__scikit-learn-14053`
- **Resolved ONLY by Locarness (4 — Plain produced `0 B` on all four):** `django__django-11964` *(Plain burned 62,954 thinking tokens / 9.7m → `0 B`; Locarness solved in 34.7s / 2,014 tokens)*, `sphinx-doc__sphinx-10466`, `sympy__sympy-12481`, `sympy__sympy-16766`
- **Resolved ONLY by Plain (3):** `django__django-10914`, `django__django-11099`, `django__django-11951`

---

## 2. 3-Way Control Test: Plain (Think ON) vs Plain (No-Think) vs Locarness (`Qwen3.8-27B Q2_K_XL`)

To isolate whether Locarness's gain on 2-bit models comes merely from disabling thinking or from the harness itself, we ran all three arms on the exact same **9.3 GB `Qwen3.8-27B Q2_K_XL`** model at 16K context:

| Arm (`Qwen3.8-27B Q2_K_XL`, 16K ctx) | Tasks Fully Right | Hidden Tests Passed | Regressions | Output Tokens | Wall Time |
|---|---:|---:|---:|---:|---:|
| **Plain (Think ON)** | 8 / 24 (33.3%) | 80 / 219 (36.5%) | 0 | 861,997 | 167.4m |
| **Plain (No-Think)** | 9 / 24 (37.5%) | 179 / 219 (81.7%) | **36** | 202,306 | **29.6m** |
| **Locarness (No-Think)** | **23 / 24 (95.8%)** | **218 / 219 (99.5%)** | **0** | **92,459** | 36.6m |

- **Finding 1 (Quantization overthinking):** Turning thinking OFF on a 2-bit model jumps individual hidden-test pass rate from **36.5% → 81.7%** and cuts runtime **5.6×** (consistent with Meta AI/FAIR's *"Quantized Reasoning Models Think They Need to Think Longer, but They Do Not"*).
- **Finding 2 (The harness closes the last 18%):** Plain (No-Think) stops the instant visible tests turn green — missing 1–2 edge cases on almost every task (`9/24` fully right, `36` regressions). Locarness pushes the exact same No-Think 2-bit model to **`218/219` (99.5%)** hidden tests, **`23/24` (95.8%)** tasks fully right, **`0` regressions**, and **2.2× fewer output tokens** than Plain (No-Think) (**9.3× fewer** than Plain Think ON).

---

## 3. Multi-File Coding Probe Suite (8 Tasks × 3 Rounds = 24 Runs / Arm)

Every item is scored post-run inside Docker against private hidden tests (`tests_hidden/`) and the full prior-task regression suite. An item counts as **PASS** only when Locarness accepts it, **100% of hidden tests pass**, and **0 regressions** are introduced.

- **Receipts:** [`benchmarks/results/probe/`](../benchmarks/results/probe/)

| Model (Quant / Engine / Tier) | Locarness (No-Think) | Plain (Think ON) | Delta (Loc − Plain) | Accepted Reg (Loc vs Plain) | Time (Loc vs Plain) |
|---|---|---|---:|---|---|
| **Qwen4-35B-A3B `UD-Q4_K_XL`** *(2×3090 `llama.cpp`, `v2`)* | **23 / 24 (95.8%)** | 21 / 24 (87.5%) | **+8.3%** | **0** vs 0 | **26.2m** vs 38.5m |
| **Qwen4-35B-A3B `UD-IQ4_XS`** *(Seppia, `v2`)* | **22 / 24 (91.7%)** | 23 / 24 (95.8%) | −4.1% | **0** vs 0 | **9.8m** vs 14.4m |
| **Qwen4-35B-A3B `UD-IQ4_XS`** *(2×3090 `llama.cpp`, `v2`)* | **22 / 24 (91.7%)** | — | — | **0** vs — | **22.2m** vs — |
| **Qwen4-35B-A3B `UD-Q3_K_XL`** *(LM Studio, 24 GB)* | **24 / 24 (100%)** | 20 / 24 (83.3%) | **+16.7%** | **0** vs 0 | **88.2m** vs 216.7m |
| **Qwen4-35B-A3B `UD-Q2_K_XL`** *(2×3090 `llama.cpp`, `v2`, 2-bit)* | **22 / 24 (91.7%)** | 17 / 24 (70.8%)* | **+20.9%** | **0** vs 0 | **23.4m** vs 168.3m* |
| **Qwen4-35B-A3B `UD-Q2_K_XL`** *(LM Studio, `v1`, 2-bit)* | **22 / 24 (91.7%)** | 17 / 24 (70.8%) | **+20.9%** | **0** vs 0 | **71.9m** vs 168.3m |
| **Qwen3.8-27B `Q3_K_XL`** *(LM Studio, 16 GB)* | **24 / 24 (100%)** | 8 / 24 (33.3%) | **+66.7%** | **0** vs **20** | **88.7m** vs 137.9m |
| **Qwen3.8-27B `Q2_K_XL`** *(2×3090 `llama.cpp`, `v2`, 2-bit)* | **23 / 24 (95.8%)** | 8 / 24 (33.3%)* | **+62.5%** | **0** vs 0 | **52.5m** vs 167.4m* |
| **Qwen3.8-27B `Q2_K_XL`** *(LM Studio, `v1`, 12 GB, 2-bit)* | **23 / 24 (95.8%)** | 8 / 24 (33.3%) | **+62.5%** | **0** vs 0 | **36.1m** vs 167.4m |
| **Qwen3.5-9B `UD-Q4_K_XL`** *(LM Studio, 8 GB)* | **7 / 24 (29.2%)** | 1 / 24 (4.2%) | **+25.0%** | **0** vs **171** | 78.8m vs 67.8m |
| **Qwen3-Coder-30B-A3B `Q2_K_XL`** *(LM Studio, `v2`, 2-bit)* | 1 / 24 (4.2%) | 2 / 24 (8.3%) | −4.1% | **0** vs **34** | ~85m vs ~32m |
| **Qwen2.5-Coder-14B `Q4_K_M`** *(LM Studio, pre-adapt `json`)* | 0 / 24 (0.0%) | 2 / 24 (8.3%) | −8.3% | **0** vs **88** | 45.2m vs 96.0m |
| **Qwen2.5-Coder-7B `Q4_K_M`** *(LM Studio, pre-adapt `json`)* | 0 / 24 (0.0%) | 0 / 24 (0.0%) | 0.0% | **0** vs **150** | 28.8m vs 28.1m |

*\*`Q2_K_XL` Plain baselines measured on LM Studio (`v1` and `v2` share the same Plain baseline).*
**Across all 312 completed Locarness probe runs: `0` accepted regressions total vs `463` regressions on Plain.**

---

## 2.1 Small-Model Parameter Floor & Proof-Hook Ablation (2026-12-25)

Follow-up single-round (`8`-task probe set: `E06, E08, E09, E11, E13, E15, E16, E19`) experiments testing smaller models (`9B` / `12B`) and an unplanned **`hooks` ablation** (`hooks=[]` vs `hooks=['prove','minimap']`) on `Qwen3.8-27B`:

| Model & Quant | Hardware & Mode | Hooks | Full Hidden Pass | Hidden Assertions | Regressions | Notes |
|---|---|---|---:|---:|---:|---|
| **Qwen3.5-9B `Q8_0`** *(RTX 5080, 32K, No-Think)* | Baseline (`_dedup_read` fix only) | `[]` | 1 / 8 (12.5%) | — | **0** | `26m 14s`, `0` invalid steps |
| **Qwen3.5-9B `Q8_0`** *(RTX 5080, 32K, No-Think)* | **`+ undefined_names()` + `edits_before_test=2`** | `[]` | 1 / 8 full (4 / 8 vis) | 41 / 73 (56.2%) | **0** | `15m 43s`, `0` invalid, `0` blocked |
| **Qwen3.5-9B `Q8_0`** *(RTX 5080, 32K, No-Think, 3×8)* | **Full-power stack (`Run 2/4/5`, `parallel=2`)** | **`['prove', 'minimap']`** | **6 / 24 (25.0%)** | **122 / 219 (55.7%)** | **0*** | **`2/8` every round; `0` invalid across all 24; `E06` `3/3` PASS** |
| **Qwen3.5-9B `Q8_0`** *(RTX 5080, 32K, No-Think)* | **`+ #19 micro_cot=ON` (`Run 3`, negative A/B)** | `['prove', 'minimap']` | 1 / 8 (12.5%) | 29 / 73 (39.7%) | **0*** | Inline CoT hurt `9B` (`64.4% → 39.7%`, `2.2×` slower); reverted to opt-in |
| **Qwen3.5-9B `BF16`** *(A100, 63/64 matrix, pre-fix)* | Locarness No-Think (`32K` / `64K`) | `[]` | 3 / 8 (`32K`), 3 / 7 (`64K`) | — | **0** | `64K` gave zero gain over `32K`; `Think-ON` dropped to `1/8` |
| **Gemma-4-12B-QAT** *(RTX 5080, 32K)* | Default `think_second` / pure No-Think | `[]` | 3 / 8 / 2 / 8 | — | **0** | 5 default failures hit 8K thinking cutoff on escalation |
| **Qwen3.8-27B `UD-Q4_K_XL`** *(A100, 32K, No-Think)* | Partial run (`E06..E13`, stopped early) | **`[]` (OFF)** | 1 / 5 (20.0%) | 37 / 44 (84.1%) | **0** | All 5 passed visible tests (`accepted`) but missed 1–2 hidden edge cases |
| **Qwen3.8-27B `BF16`** *(A100, 32K, No-Think)* | Partial run (`E06..E11`, stopped early) | **`[]` (OFF)** | 3 / 4 (75.0%) | 33 / 34 (97.1%) | **0** | `E09` scored `10/11` hidden; all 4 `accepted` |
| **Qwen3.8-27B `Q2_K_XL`** *(prior 3×8 reference)* | Full Locarness (`16K`, No-Think) | **`['prove', 'minimap']`** | **23 / 24 (95.8%)** | **216 / 219 (98.6%)** | **0** | **2-bit + `prove/minimap` beat `Q4` without hooks (`84.1%`) and matched `BF16` without hooks (`97.1%`)** |

*Transparency note:* The `Think-ON` A100 cells for `Qwen3.8-27B BF16` (`0/7`) and `UD-Q4_K_XL` (`0/8`) hit `900s` HTTP socket timeouts (`steps=1`) due to two `llama-server` processes sharing one A100 at `4–6 tok/s` and are excluded from reasoning comparisons. Following this finding, `bench.run` (`--hooks prove,minimap`) and `lc headless` (`find_symbol`, `minimap`, `auto_split`, `docs/refs`, rollback, `wave_escalation`) were switched to **full-power default-on (opt-out)**.

---

## 2.2 Small-Model Friction Microscope (`Qwen3.5-9B Q8_0`, Core-4 `E06/E08/E11/E13`, Pure No-Think `R0`, 2026-12-26/27)

Using `Qwen3.5-9B Q8_0` (local RTX 5080, LM Studio, `32K` ctx, **pure No-Think default `R0`**, `1` worker, `--restarts 1 --escalation same_all --repair --cfg enable_find_symbol=false`) as a friction microscope on the 4 solvable probe tasks (`E06, E08, E11, E13` = `33` hidden tests), iterative general-purpose harness fixes lifted 3-run average performance from **`54.5%` → `84.8%` (`93.9%` / `4/4` accepted peak)** with **`0` regressions across all 9 accepted tasks**:

| Run | Commit | E06 (9) | E08 (6) | E11 (8) | E13 (10) | Accepted | Full PASS (100% + 0 reg) | Hidden | Accepted Reg | Time |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Baseline (`core4-r1`)** | `4a047c0` | 2/9 | **6/6** | **8/8** | 2/10 | 2 / 4 | 2 / 4 | 18 / 33 (54.5%) | 0 (15 total) | 42.6m |
| **Card A5 (`core4-r6`)** | `8d7e8b8` | **9/9** (0) | **6/6** (0) | **8/8** (0) | 8/10 (4) | 3 / 4 | **3 / 4** | **31 / 33 (93.9%)** | 0 (4 total) | 24.1m |
| **Card A5-Val (`core4-r7`)** | `8d7e8b8` | 7/9 (0) | 2/6 (7) | **8/8** (0) | 5/10 (4) | 2 / 4 | 1 / 4 | 22 / 33 (66.7%) | 0 (11 total) | 26.0m |
| **Card A8 (`core4-r10`)** | `f8c43d9` | 8/9 (0) | 5/6 (0) | 7/8 (0) | 8/10 (1) | 3 / 4 | 0 / 4 | 28 / 33 (84.8%) | **0** (1 total) | 28.9m |
| **Card A8-Val (`core4-r11`)** | **`f8c43d9`** | 7/9 (0) | **6/6** (0) | **8/8** (0) | **10/10** (0) | **4 / 4 (100%)** | **3 / 4** | **31 / 33 (93.9%)** | **0** (0 total) | 39.7m |
| **Card A9-Full (`core4-r12`)** | **`c6a74ab`** | 6/9 (0) | **6/6** (0) | **8/8** (0) | 5/10 (27) | 2 / 4 | **2 / 4** | 25 / 33 (75.8%) | **0** (27 total) | 35.6m |
| **Crash-Locals (`core4-r13`)** | **`85e4a62`** | **9/9** (0) | **6/6** (0) | **8/8** (0) | 8/10 (7) | 3 / 4 | **3 / 4** | **31 / 33 (93.9%)** | **0** (7 total) | 35.1m |
| **Post-Fix (`core4-r14b–r17`)** | `7b40a85→a9896ca` | 6–9/9 | **6/6** (4/4) | 7–8/8 | 0–9/10 | 2–3 / 4 | 2 / 4 | 22–28 / 33 | **0** on accepted | 24.8–37.4m |
| **8-Run Summary (`r10–r17`)** | **`f8c43d9→a9896ca`** | — | — | — | — | **23 / 32 (71.9%)** | — | **peak 31 / 33 (93.9%)** | **0 / 23 accepted** | — |

**Key general-purpose harness upgrades validated in this cycle (`v0.2.7` → `01188ba`):**
1. **Deterministic Dead-Ends Ledger + `same_all` escalation** (`9fe5f76`) and **workspace rollback on failed `edge_audit` repair** (`8d7e8b8`).
2. **Scoped Repair before Wipe (`2c9edf7`)** + **Crash-Locals Self-Rescue** (`f10e85c`, `61d51b2`, `908f4ea`, `107a9ed`, `85e4a62`, `7b40a85`: runtime `TracebackException(capture_locals=True)` probe + D-106 failure-first ordering — achieved live No-Think rescues on `E13` and `E16`).
3. **Externalized Pluggable Hints & AST Guardrails (`locarness/hints.py`):** `EDIT-VARARG-SIG` (`08afd59`), `EDIT-DROPPED-CODE` (`f8c43d9`), module-level `NameError` refusal (`b45ce91`), `EDIT-ANCHORED-REGEX` (`4570886`), `EDIT-RETURN-ARITY` (`72d9537`), and `.locarness/hints.toml` / `--hints` (`a9896ca`).
4. **Workspace-Aware Grounded `autosplit` & Parity:** Rejects hallucinated/prose/deferred `required_symbols` (`9be0c51`, `72339fd`, `53203ff`), passes file & symbol outline into `propose_sub_slices` (`0afe235`), restores clean workspace before `autosplit`, and adds `--split-first`, `--pre-walk` / `--pre-walk-thinking` (`01188ba`), plus `lc headless` `--restarts 1` + `--repair` parity (`72d9537`).
5. **AST-validated `edge_audit` + `_noop` state cache** (`2670847`, `c6a74ab`).

---

## 2.3 Hard-4 Probe Tasks (`E09, E15, E16, E19`, `Qwen3.5-9B Q8_0`, Pure No-Think `R0`, 2026-12-27)

Single-round pure No-Think `R0` run (`pl-9b-q8-hard4-r1`, commit `a9896ca`, RTX 5080, `32K` ctx, `--restarts 1 --escalation same_all --repair --cfg enable_find_symbol=false`) across the 4 hardest multi-file probe tasks (`40` hidden tests):

| Item | Status | Hidden | Regressions | Attempts | Wall Time | Tokens (Prompt / Comp) | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| **`E09`** (Functions + Ranges) | `blocked` | **8 / 11 (72.7%)** | **0** | 2 | 19.1m | `2.07M` / `64.5k` | `42/42` reg proofs green; stuck on range empty/text `#VALUE!` |
| **`E15`** (Absolute Refs `$A$1`) | `budget` | 4 / 10 (40.0%) | 31 | 2 | 10.1m | `1.75M` / `36.8k` | Caught deferred-symbol `autosplit` bug (`53203ff`) & `EDIT-RETURN-ARITY` (`72d9537`) |
| **`E16`** (Formula Copy/Shift) | **`accepted`** | **8 / 9 (88.9%)** | **0** | 2 | 26.8m | `3.36M` / `107.9k` | **Rescued live by Crash-Locals Self-Rescue (`P-006`, 3 steps)**; `10/10` proofs + `81/81` reg proofs |
| **`E19`** (Dependents / Recalc Order) | **`accepted`** | **10 / 10 (100%)** | **0** | 1 | **6.5m** | `1.13M` / `23.0k` | **FULL PASS on Attempt 1** via `autosplit` (`P-002` + `P-003`) |
| **TOTAL (`pl-9b-q8-hard4-r1`)** | **`2 / 4` acc (`1 / 4` FULL)** | **30 / 40 (75.0%)** | **0 on acc** (`31` tot) | — | **62.6m** | **`8.30M` / `232.2k`** | Pure No-Think `9B` on Hard-4 with zero accepted regressions |

---

## 2.4 9B Think-ON Prompt Matrix & Cutoff Fallback (`E09, E15`, `Qwen3.5-9B Q8_0`, 2026-12-28)

Follow-up controlled Think-ON study (`--thinking --max-output 8192 --restarts 0`, `+ autosplit` on `E09`) across the Backlog #19 Think-ON prompt roles on the two remaining No-Think ceiling tasks (`E09`, `E15`):

| Arm / Commit | `E09` (11) | `E15` (10) | Cutoffs | Total Time | Notes |
|---|---|---|---:|---:|---|
| **Arm C (`R0`, `029a2a9`)** | `error` `1/11` (0 reg) | **`accepted` `9/10` (0 reg)** | 4 | 15.3m | `E15` flipped from `0/24` No-Think → 1-shot `9/10` accepted in `5.3m` |
| **Arm D (`T_POS`, `029a2a9`)** | `blocked` `1/11` (0 reg) | `budget` **`10/10` (0 reg)** | 2 | 22.9m | 7× tighter max `<think>` on `E15` (`35.8k → 5.1k`), first-ever `10/10` |
| **Arm E (`T_NEG`, `029a2a9`)** | `blocked` `0/11` (0 reg) | `budget` **`9/10` (0 reg)** | 1 | **13.8m** | 4.3× shorter avg `<think>` on `E15` (`657c`), fastest arm |
| **Arm F (`T_ACT`, `029a2a9`)** | `budget` `2/11` (0 reg) | `budget` `8/10` (23 reg) | **0** | 22.5m | Zero cutoffs, but rushed `E15` edits into 23 regressions |
| **`T_POS` + Cutoff Fallback (`7eee405`)** | `blocked` **`6/11` (0 reg)** | **`accepted` `10/10` (1 reg)** | 2* | **14.3m** | **+23.8% hidden (`11/21 → 16/21`) & 38% faster**; 1-step No-Think fallback snapped both tasks out of 35k–41k `<think>` spirals in 1–4s |

*Proven per-task ceiling across all 8 probe tasks on `Qwen3.5-9B Q8_0`: **`70 / 73` (`95.9%`) hidden**, **`7 / 8` tasks accepted**, **`5 / 8` FULL PASS (`0` reg)** (`E06 9/9`, `E08 6/6`, `E11 8/8`, `E13 10/10`, `E09 9/11`, `E15 10/10`, `E16 8/9`, `E19 10/10`).*

### 2.4.1 Text-Only 1-Shot Control (`Qwen3.5-9B Q8_0`, Zero Tools / Zero Harness, `E06, E08, E11, E09, E15`)

Giving `Qwen3.5-9B Q8_0` every `sheet/*.py` file + the visible test upfront in a single plain-text chat (zero tools, zero JSON, zero harness) confirms the harness is doing the heavy lifting:

| Mode (`E06, E08, E11, E09, E15` = `44` hidden) | Visible Pass | Hidden Passed | Regressions |
|---|---:|---:|---:|
| **Text-Only 1-Shot (No-Think)** | `0 / 5` (0%) | `12 / 44` (27.3%) | `56` |
| **Text-Only 1-Shot (Think-ON)** | `0 / 5` (0%) | `9 / 44` (20.5%) | `24` |
| **Locarness `v0.2.8+` (proven)** | **`5 / 5` (100%)** | **`42 / 44` (95.5%)** | **`0`** |

---

## 2.5 `v0.2.8+` (`7fa63b0`) Verification on `Qwen3.8-27B Q2_K_XL` (12 GB VRAM Target, `9.15 GiB`, 2026-12-28)

Confirming zero overhead / zero regression from all 9B friction-microscope upgrades (`v0.2.8` + `029a2a9` + `7eee405` + `fc2a691` + `35e5516` + `7fa63b0`) on our headline 12 GB 2-bit model (`--role T_POS --restarts 0 --repair --auto-think`, `32K` ctx):

| Round | Full PASS | Hidden Tests | Regressions | Invalid Steps | Wall Time | Tokens (Prompt / Comp) | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| **Round 1 (`pl-27b-q2-all8-7fa63b0-r1`)** | **`8 / 8` (100%)** | **`73 / 73` (100.0%)** | **`0`** | **`0`** | **`12.7m`** | **`1.35M` / `41.5k`** | **100% 1-shot (`runs=1` on all 8)** |
| **Round 2 (`pl-27b-q2-all8-7fa63b0-r2`)** | **`8 / 8` (100%)** | **`73 / 73` (100.0%)** | **`0`** | **`0`** | **`9.4m`** | **`0.91M` / `26.0k`** | **100% 1-shot (`1.18m/task`!)** |
| **Round 3 (`pl-27b-q2-all8-7fa63b0-r3`)** | **`8 / 8` (100%)** | **`73 / 73` (100.0%)** | **`0`** | **`0`** | **`14.9m`** | **`1.40M` / `49.3k`** | **`8/8` FULL PASS (`0` reg)** |
| **3×8 TOTAL (`7fa63b0`)** | **`24 / 24` (100.0%)** | **`219 / 219` (100.0%)** | **`0`** | **`0`** | **`37.0m`** | **`3.66M` / `116.8k`** | **Perfect `24/24` & `219/219` on 2-bit `9.15 GiB` model (up from `23/24` / `218/219` in v1)** |

### 2.5.1 KV-Cache Quantization Ladder (`Qwen3.8-27B Q2_K_XL`, `32K` ctx, `llama.cpp 2.33.0`)

Testing how far KV-cache quantization can push VRAM down on 2-bit `Qwen3.8-27B Q2_K_XL` at full `32K` context (`--role T_POS --restarts 0 --repair --auto-think`, commit `7fa63b0`):

| KV-Cache Quant | VRAM (`nvidia-smi`) | Full PASS | Hidden Tests | Regressions | Invalid | Wall Time | Tokens (P / C) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`f16`** (baseline `3×8` avg) | `13,703 MiB` (`13.4 GiB`) | **`8 / 8`** (`24/24`) | **`73 / 73`** | **`0`** | **`0`** | `12.3m` | `1.22M` / `38.9k` |
| **`Q8_0`** (`-ctk q8_0 -ctv q8_0`) | **`11,945 MiB`** (`11.7 GiB`, −1.76 GB) | **`8 / 8` (100%)** | **`73 / 73`** | **`0`** | **`0`** | `16.2m` | `1.12M` / `28.2k` |
| **`Q4_0`** (`-ctk q4_0 -ctv q4_0`) | **`11,209 MiB`** (`10.9 GiB`, −2.50 GB) | **`8 / 8` (100%)** | **`73 / 73`** | **`0`** | **`0`** | `19.0m` | `1.48M` / `37.2k` |

**Combined streak across `f16` + `Q8_0` + `Q4_0` KV cache: `40 / 40` FULL PASS (`365 / 365` = 100.0% hidden tests, `0` regressions, `0` invalid steps) — fitting a 27B coding model at full 32K context inside `10.95 GiB` VRAM!**

### 2.5.2 SWE-bench Verified (`seed=42`, all 28 locally cached Docker images, official `swebench==4.0.4`, 2026-12-28)

Head-to-head on the exact same `seed=42` SWE-bench Verified sample using real `lc headless --local-exec` (`0edc63e`: `show_roots=[]` large-repo guard, `--repair`, `autosplit`, `--restarts 1`, `--auto-think`, `32K` ctx, `budget=20`, `f16` KV cache, `accept="true"` — **without** live repo test feedback during generation):

| Model + Harness | Quant / Size | Submitted | Non-empty Patches | **Official Resolved** | Pass Rate (of 28 runnable) | Infra Errors | Wall Time |
|---|---|---:|---:|---:|---:|---:|---:|
| `Qwen4-35B-A3B UD-Q4_K_XL` (plain 1-shot) | 4-bit (~22 GiB) | 30 (28 runnable) | 11 | **9 / 28** | **32.1%** | 0 | — |
| `Qwen4-35B-A3B UD-Q4_K_XL` (old locarness) | 4-bit (~22 GiB) | 30 (28 runnable) | 14 | **10 / 28** | **35.7%** | 0 | `16.4m` |
| **`Qwen3.8-27B UD-Q2_K_XL` (`lc headless 0edc63e`)** | **2-bit (`9.15 GiB`)** | **28** | **27 (96.4%)** | **`15 / 28`** | **`53.6%`** | **0** | **`31.3m`** |
| **`Qwen4-35B-A3B STQ-3.000bpw` (`Basalt v0.12.0` + `lc headless`)** | **3-bit (`15.3 GiB` VRAM)** | **28** | **28 (100%)** | **`16 / 28`** | **`57.1%`** | **0** | **`15.0m`** |

- **`27B Q2` resolved (15):** `astropy__astropy-8872`, `django__django-10914`, `django__django-11099`, `django__django-11951`, `django__django-14238`, `django__django-14373`, `django__django-15104`, `pallets__flask-5014`, `pydata__xarray-4629`, `scikit-learn__scikit-learn-14053`, `sphinx-doc__sphinx-10466`, `sympy__sympy-12481`, `sympy__sympy-16766`, `sympy__sympy-23950`, `sympy__sympy-24661`.
- **`35B STQ-3 Basalt` resolved (16):** 13 shared with `27B Q2` **+ 3 additional** (`django__django-13028`, `scikit-learn__scikit-learn-25232`, `sphinx-doc__sphinx-9258`); SymPy **4/4**, scikit-learn **2/2**, Django **7/12**, Sphinx **2/3**, Flask **1/1**. Combined union across both 16 GB consumer-GPU models: **`18 / 28` (`64.3%`)**.
- **Key takeaway:** On the **exact same `Qwen4-35B-A3B` base model**, `Locarness v0.2.9` (`lc headless` large-repo guard + `find_symbol` + `grep` + `--auto-think`) lifted SWE-bench Verified from **`9/28` (`32.1%`) plain → `10/28` (`35.7%`) old locarness → `16/28` (`57.1%`) in `15.0m`** (+25.0 pp over plain, +21.4 pp over old locarness) even at **3-bit** instead of 4-bit — and all **without** live container test execution during patch generation (`accept="true"`).

### 2.5.3 High-Speed Blackwell Engine Comparison (`Qwen4-35B-A3B` 3-bit on `Seppia v0.8.6` vs. `Basalt v0.12.0`, 2026-12-29)

Same 8-task Probe suite (`E06–E19`) and identical Locarness settings (`--hooks prove,minimap --no-profiles --role T_POS --restarts 0 --repair --auto-think --context 32000 --max-output 4096`) on RTX 5080 (16 GB VRAM), testing native Blackwell engines with DFlash 2 speculative decoding and JSON schema grammar enforcement:

| Engine + Model | Quant / VRAM | Full PASS | Hidden | Reg | Inv | Steps | LLM Time | Wall Time | Eff. tok/s *(incl. prefill)* | Tokens (P / C) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`Seppia v0.8.6` + `Qwen4-35B-A3B`** | `UD-Q3_K_XL` **Dynamic v3.5** (`15.6 GiB`) | **`8 / 8` (100%)** | **`73 / 73`** | **`0`** | **`0`** | **`76`** | **`2.18m`** (`130.5s`) | **`4.89m`** (`293.6s`) | `157.1` *(peak `222.7`)* | **`0.65M` / `20.5k`** |
| **`Basalt v0.12.0` + `Qwen4-35B-A3B`** | `STQ-3.000bpw-16GB` (`15.3 GiB`, 100% VRAM) | **`8 / 8` (100%)** | **`73 / 73`** | **`0`** | **`0`** | `110` | **`2.53m`** (`152.0s`) | `7.75m` (`465.3s`) | **`179.2`** *(peak **`300.3`**)* | `0.97M` / `27.2k` |
| `llama-server 2.33` + `Qwen3.8-27B` | `UD-Q2_K_XL` `f16` (`13.4 GiB`, fastest `r2`) | **`8 / 8` (100%)** | **`73 / 73`** | **`0`** | **`0`** | `105` | `8.28m` (`497.0s`) | `9.43m` (`565.9s`) | `52.3` *(peak `68.9`)* | `0.91M` / `26.0k` |

- **New all-time wall-clock record (`4.89m`):** `Seppia v0.8.6` + Unsloth Dynamic v3.5 `UD-Q3_K_XL` cleared all 8 tasks (`73/73`) in **76 total steps** (`2.18m` total LLM time; Docker `unittest` overhead exceeded LLM inference time!).
- **Fastest throughput (`179.2 eff tok/s`, peak `300.3`):** `Basalt v0.12.0` + `STQ-3.000bpw-16GB` (100% experts resident in 16 GB VRAM, `--kv int8 --ple-io ram`) ran **3.4× faster** than `llama-server` and **14% faster per token** than Seppia (`E08` finished in `9.2s` wall!).

---

## 2.6 Terminal-Bench 2.1 (`NovitaAI/tb21-code-debug`, `Basalt v0.12.0` + `Qwen4-35B-A3B STQ-3`, 2026-12-29)

Stress-testing the new opt-in **Item #11 Extension Loader** + **Item #27 Parameterized Command Templates** (`commands.toml`) + **Items #28–#33** (`rewrite_split`, `[PAT-XX]` auto-anchored refbook, `RegressionRatchet`, `fast_then_think` Done-Gate, `Hook.hide_actions()` Schema Diet, `fileview.py` `result_clip=8000` parity, and contract-safe Pre-Walk) on Dockerized real-world systems/CLI/coding tasks from Terminal-Bench 2.1 (`NovitaAI/tb21-code-debug`, Harbor harness, `0` hidden-test peeking):

- **Model & Engine:** `Qwen4-35B-A3B-STQ-3.000bpw-16GB.basalt` on `Basalt v0.12.0` (RTX 5080 16 GB, `15.25 GiB` VRAM at `64K` ctx with `int8` KV cache, 100% resident).

| Run | Scope | Harness Milestone | Official Pass Rate | Exceptions | Wall Time | Key Verified Result (`project.db`) |
|---|---|---|---:|---:|---:|---|
| `terminus-2` control | 1 task (aborted) | Stock Harbor agent (`32K` ctx) | `0 / 1` | `1` | — | Crashed on Task 1 (`write-compressor`): `prompt (33115 tokens) > 32768`; proved stateless loop advantage |
| **v1 (`tb21-code10`)** | 10 dev tasks | Baseline Item #11/#27 bridge (`32K`, `budget=45`) | `2 / 10` (20.0%) | `0` | `33m 47s` | Passed `kv-store-grpc`, `pypi-server` |
| **v2 (`tb21-code10-v2`)** | 10 dev tasks | + venv PATH probe, `ast.parse` guard, `budget=65` | `4 / 10` (40.0%) | `0` | `37m 33s` | Flipped `torch-tensor-parallelism`, `merge-diff-arc-agi-task` |
| **v4 (`tb21-code10-64k-v4`)** | 10 dev tasks | + `64K` ctx / `12K` out, `180s` timeout, `D-095` fix | **`5 / 10` (50.0%)** | `0` | `43m 15s` | Flipped `torch-pipeline-parallelism` (`0` regressions on prior 4) |
| **v6–v10 (hard-task lab)** | 2–6 hard tasks | + Item #28 (`rewrite_split`), Item #29 (`[PAT-XX]` + Ratchet + Stage Reviewer), `_BoundedThinkModel` | `0 / 2–6` *(hardest)* | `0` | `11m–37m` | `schemelike` cutoffs `4 → 0`; `4.7×` faster (`1410s → 302s`); `PAT-04` flipped `write-compressor` (`3 → 28` writes) & `path-tracing` (`1 → 22` Python fits); exposed missing `done` gate |
| **v11 (`tb21-gen20-v11`)** | **20 tasks** (`5` regr + `15` fresh unseen) | + **Item #30 (`fast_then_think` Done-Gate)** | **`10 / 20` (50.0%)** *(**`7 / 15` = 46.7%** unseen)* | `0` | `1h 31m 56s` | Done-Gate rescued `build-cython-ext` & `merge-diff-arc-agi-task` (`0` false rejects on 7 clean passes) and blocked fake `e2e4` on `chess-best-move`; exposed `result_clip=1500` & Pre-Walk drift |
| **v13 (`tb21-f1f2-v13`)** | 4 proof tasks (`cancel-async`, `torch-*`, `mips-interp`) | + **Items #32/#33 (`52dd945`)**: `result_clip=8000`, `Hook.hide_actions` `21→11` Schema Diet, contract-safe Pre-Walk & Done-Gate | **`2 / 4` (50.0%)** | `0` | `28m 48s` | **`cancel-async-tasks` FLIPPED PASS in `5` steps (`7s` LLM!)**; **`torch-tensor-parallelism` restored (`13 c_replace` vs `3 c_write`, `0` cutoffs)**; `make-mips-interpreter` booted DOOM (`0x400110`) in 1,124L VM; **`0 / 221` dead host-tool calls** |
| **Combined 20-Task (`v11 + v13`)** | **20 tasks** (`5` regr + `15` unseen) | Full `v0.3.0` stack (`52dd945`) | **`12 / 20` (60.0%)** *(**`8 / 15` = 53.3%** unseen)* | **`0`** | — | Passing unseen: `build-cython-ext`, `build-pmars`, `cancel-async-tasks`, `cobol-modernization`, `custom-memory-heap-crash`, `fix-git`, `git-leak-recovery`, `headless-terminal`; passing dev regr: `kv-store-grpc`, `merge-diff-arc-agi-task`, `pypi-server`, `torch-tensor-parallelism` |

### 2.6.1 4-Mode Stage Sanity Reviewer A/B (`locarness/stage_gate.py`, 2026-12-29)

Controlled live A/B on `Basalt v0.12.0` (`Qwen4-35B-A3B STQ-3`) across 4 canonical code/ratchet snapshots (1 clean passing control + 3 real drift/shortcut failures: passthrough skeleton, hardcoded FEN bypass, premature `done` on unverified numeric metric):

| Reviewer Mode | Verdict Accuracy | False Rejects (Clean Control) | LLM Calls | Clean Control Latency | Total Time | Notes |
|---|---:|---:|---:|---:|---:|---|
| **`nothink`** | **`4 / 4` (100%)** | **`0`** | `4` | `0.6s` | **`3.3s`** | Fastest pure screen |
| **`fast_then_think`** *(adopted default)* | **`4 / 4` (100%)** | **`0`** | `7` | **`0.6s`** | `7.3s` | **Best hybrid:** `0.6s` fast pass on clean code; escalates to Think-ON confirmation only on flags/low confidence |
| `think` | `3 / 4` (75%) | `1` | `4` | — | `5.2s` | Upfront Think-ON overthought clean passing code |
| `think_then_json` | `3 / 4` (75%) | `1` | `8` | — | `11.7s` | Same upfront Think-ON false reject at 3.5× latency |

---

## 2.7 Controlled Feature-Impact & Schema-Diet Ablation (`Qwen3.5-9B Q8_0`, 9 Rungs / 72 Runs, 2026-12-29–30)

Isolating the exact individual and combined impact of Locarness mechanisms and tool-schema size using **`Qwen3.5-9B Q8_0`** (`lmstudio-community/qwen3.5-9b`, RTX 5080, `32K` ctx, `max_output=8192`, `parallel=1`, `budget=20`, `--no-profiles`, **`--restarts 0`** so raw feature lift is not masked by Attempt-2 retries).

- **Task & Hidden-Test Source (`bench/spreadsheet`, `73` private Docker-scored assertions under `tests_hidden/`, zero peeking during runs):**
  - `E06` *(9)* Cell Refs (`A1`, case-insensitivity, base-26 cols) · `E08` *(6)* Cycle Detection & Precedents · `E09` *(11)* Functions & Ranges (`SUM`/`AVG`/etc.) · `E11` *(8)* Comparisons (`<=`, `>=`, `<>`) · `E13` *(10)* String Literals & `&` Concat · `E15` *(10)* Absolute Refs (`$A$1`) · `E16` *(9)* Formula Copy / Ref Shifting · `E19` *(10)* Dependents & Topological Recalc Order.
- **Legend:** **`X/Y★`** = **FULL PASS** (`accepted` + 100% hidden + `0` regressions) · `X/Y✓` = `accepted` (visible + proof gates passed, missed ≥1 hidden edge case) · `X/Y` = non-accepted (`budget` or `blocked`).

| Rung (`--restarts 0`) | `E06` (9) | `E08` (6) | `E09` (11) | `E11` (8) | `E13` (10) | `E15` (10) | `E16` (9) | `E19` (10) | FULL | Acc | Hidden (73) | Acc Reg (Tot) | Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **R0 (`min5`, no hooks/guards)** | 1/9 | 3/6 | 1/11 | 7/8✓ | 1/10 | 8/10 | 4/9 | **10/10★** | **1/8** | 2/8 | **35/73 (47.9%)** | 0 (67) | 15.1m |
| **R1 (`+prove`, 5 tools)** | 3/9 | 3/6 | 0/11 | 7/8✓ | 1/10 | 3/10 | 4/9 | 8/10 | **0/8** | 1/8 | **29/73 (39.7%)** | 0 (63) | 19.7m |
| **R2 (`+minimap/read_part/find_symbol/grep`)** | 2/9 | 6/6 | 0/11 | 5/8 | 7/10 | 3/10 | 1/9 | 8/10 | **0/8** | 0/8 | **32/73 (43.8%)** | 0 (24) | 17.5m |
| **R3 (`+guards/edit_places/autosplit/repair`, 6t)** | 8/9✓ | 5/6✓ *(r=1)* | 7/11 | **8/8★** | 6/10 | 9/10 | 3/9 | 9/10✓ | **1/8** | 4/8 | **55/73 (75.3%)** | 1 (82) | 62.1m |
| **R4 (`+ --auto-think --role T_POS`, 6t)** | **9/9★** | 0/6 | 0/11 | **8/8★** | 10/10 | 0/10 | **9/9★** | **10/10★** | **4/8** | 4/8 | **46/73 (63.0%)** | 0 (22) | 108.1m |
| **R5 (`+ [PAT-XX]` + Done-Gate, 6t)** | **9/9★** | 3/6 | 0/11 | **8/8★** | 6/10 | 5/10 | 0/9 | **10/10★** | **3/8** | 3/8 | **41/73 (56.2%)** | 0 (77) | 101.0m |
| **R6 (`full 10-tool schema + minimap`)** | **9/9★** | **6/6★** | 0/11 | 8/8 | 4/10 | 6/10 | **9/9★** | 4/10 | **3/8** | 3/8 | **46/73 (63.0%)** | 0 (80) | 86.2m |
| **R4-Fixed (`replace_lines` + `N│ ` gutters, neg A/B)** | 5/9✓ | 2/6 | 0/11 | 7/8✓ | 1/10 | 3/10 | 0/9 | 0/10 | **0/8** | 2/8 | **18/73 (24.7%)** | 0 (106) | 113.8m |
| **R4-v2 (`replace` + `cad69b4` friction fixes, 6t)** | **9/9★** | 3/6 | 0/11 | 7/8✓ | 2/10 | 7/10 | 6/9✓ | **10/10★** | **2/8** | 4/8 | **44/73 (60.3%)** | 0 (46) | **78.0m** |

**Key empirical findings verified from `store.db` across all 9 rungs:**
1. **Two load-bearing pillars:** Adding edit guards + `edit_places` + `autosplit` + `--repair` (**R3**) drove **`+31.5 pp` hidden** (`43.8% → 75.3%`, `0/8 → 4/8` accepted); adding `--auto-think --role T_POS` (**R4**) jumped **FULL PASS 4× (`1/8 → 4/8`)** with **`10/10` accepted tasks across R4–R6 scoring `100%` hidden and `0` regressions**.
2. **Schema Diet (`R4` 6 tools vs. `R6` 10 tools) validated:** Pruned 6-tool **R4** beat Full 10-tool **R6** (`4/8` vs `3/8` FULL PASS, `22` vs `80` total regressions). Across **821 steps** with full retrieval enabled (R2 + R6), `find_symbol` was called **`0` times**, `to_plan` **`0` times**, and `grep` **`1` time**, while `read_part` was genuinely used (`151`× across R2–R6).
3. **Clean negative A/B on `replace_lines` + `N│ ` line gutters (`R4-Fixed`):** Replacing `replace` with line-range editing and prefixing every line of `Current files` with `N│ ` gutters degraded `9B` sharply (`63.0% → 24.7%`, `syntax_err` jumped `7.6×` from `8 → 61`); kept dark (`enable_replace_lines=False`).
4. **Friction fixes (`R4-v2`, `cad69b4`) cut wall time 28% (`108.1m → 78.0m`) and slashed every failure mode:** `PYTHONFAULTHANDLER=1` + 3-timeout circuit breaker + `24 KB` `file_clip` at `32K` ctx + Post-Error Blindness breaker + failed-repair rollback drove `TOO_BIG` lockouts **`→ 0`** (`E19`: `23st/425s → 4st/117.6s`), `exit 137` hangs **`→ 0`** (`10 → 0`), `noop` edits **`−40.5%`** (`37 → 22`), `old_miss` **`−19.0%`** (`58 → 47`), and `LOOP-5` stalls **`−47.4%`** (`19 → 10`).

---

## 2.8 Simplified 3-Stage Recovery, Capability-Tier Rulings & Terminal-Bench 2.1 `gen20` `v14` (`v0.3.1`–`v0.3.2`, 2027-01-01–02)

### A. `Qwen3.5-9B Q8_0` Full 8-Task Progression (Same Weights, Pure Harness Lift)

![Qwen3.5-9B Q8_0 Pure Harness Lift](assets/9b_harness_lift.png)

| Run (`Qwen3.5-9B Q8_0`, `32K` ctx) | FULL | Acc | Hidden (73) | Regressions | Invalid | Wall Time | Key Change |
|---|---:|---:|---:|---:|---:|---:|---|
| `pl-9b-abl-r0-min5` (Baseline) | 1/8 | 2/8 | 35/73 (47.9%) | 67 | — | 15.1m | Minimal 5-tool loop, no hooks/guards |
| `pl-9b-abl-r4-v2` | 2/8 | 4/8 | 44/73 (60.3%) | 46 | — | 78.0m | Guards + `--auto-think --role T_POS` |
| `pl-9b-abl-audit-v1` (Option 1) | 4/8 | 5/8 | 51/73 (69.9%) | 8 | 13 | 154.2m | Hunk echo + `--locals` + refreshed repair brief |
| `pl-9b-abl-v7-lean` (`7c69b89`) | 5/8 | 5/8 | 56/73 (76.7%) | **0** | **0** | 137.7m | `#37` Best-Checkpoint Ratchet + `--edge-audit` OFF |
| **`pl-9b-abl-v9-simple` (`75751e2`)** | **5/8** | **7/8** | **65/73 (89.0%)** | **0** | **0** | **147.3m** | **Simplified 3-Stage Recovery (`Attempt 1 → Repair Try 1–2 → Cross-Restart Attempt 2`), `NOOP-CIRCUIT=3`, `--no-self-rescue`** |

*Per-item `v9-simple`: `E06` 8/9 (`424s`), `E08` **6/6★** (`892s`), `E09` **11/11★** (`899s`, first-ever FULL), `E11` 7/8 (`426s`), `E13` **10/10★** (`2077s`), `E15` 4/10 (`2049s`), `E16` **9/9★** (`2049s`), `E19` **10/10★** (**`21.7s`**, 4 steps).*

### B. `Qwen3.8-27B UD-Q2_K_XL` (9.15 GB 2-Bit) Capability-Tier A/B

![Qwen3.8-27B Q2 Control and Capability-Tier Speedup](assets/27b_control_and_tier.png)

| Run (`Qwen3.8-27B Q2`, `32K` ctx) | FULL | Hidden (73) | Reg | Inv | Final Steps | E06–E16 Time | Total Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| `pl-27b-q2-all8-7fa63b0-r1..r3` (avg) | 8/8 | 73/73 (100%) | 0 | 0 | 114.3 | ~10.0m | 12.3m |
| `pl-27b-q2-v9-simple` (9B knobs) | 8/8 | 73/73 (100%) | 0 | 0 | 99 | 26.1m | 27.5m |
| **`pl-27b-q2-v9-27btier` (`7c5901b`)** | **8/8** | **73/73 (100%)** | **0** | **0** | **93** | **11.7m (-55%)** | **17.7m (-36%)** |

- **Empirical Capability-Tier Ruling (#39):** Keeping the Universal Signal Core (`clean_feedback`, `descriptive_tools`, AST hints, `#37` Ratchet) cut 27B steps (`114.3 → 93`, `E15`: `33 → 15` steps), while flipping 27B-tier knobs (`files_first=true`, `--auto-think` OFF on Attempt 1, `note_max_length=700`) cut `E06–E16` wall time **-55% (`26.1m → 11.7m`, `1.6×–3.0×` faster on every task)**.

### C. Terminal-Bench 2.1 `gen20` (`NovitaAI/tb21-code-debug`, `Qwen4-35B-A3B STQ-3`, Basalt `64K`)

![Terminal-Bench 2.1 gen20 v11 vs v14](assets/tb21_v11_vs_v14.png)

| Run (`Qwen4-35B-A3B STQ-3`, `n_concurrent=1`) | Pass Rate | Flips | Regressions | Total Steps (20 tasks) | Invalid Steps | Exceptions |
|---|---:|---:|---:|---:|---:|---:|
| `tb21-gen20-basalt-stq3-v11` (Baseline) | 10 / 20 (50.0%) | — | — | 1,339 | 6 | 0 |
| **`tb21-gen20-basalt-stq3-v14` (`v0.3.1`)** | **13 / 20 (65.0%)** | **+3** | **0** | **927 (-30.8%)** | **1 (-83.3%)** | **0** |

- **+3 Flips (`v11 FAIL → v14 PASS`):** `cancel-async-tasks` (`25 → 6` steps), `code-from-image` (`90 → 13` steps), `fix-ocaml-gc` (`101 → 65` steps).
- **Zero regressions** across all 10 retained passes, with major step reductions on `fix-git` (`95 → 11`), `pypi-server` (`49 → 11`), `headless-terminal` (`37 → 18`), and `merge-diff-arc-agi-task` (`62 → 37`).

---

## 3. Reproduction Commands

```bash
# Probe suite (Locarness v2 with adaptive F-### repair & oracle-free edge_audit)
uv run python -m bench.run \
  --model <model-id> \
  --label pl-repro-r1 \
  --base-url http://127.0.0.1:1234/v1 \
  --set probe \
  --hooks prove,minimap \
  --no-profiles \
  --context 16384 \
  --max-output 8192 \
  --restarts 1 \
  --escalation same \
  --repair

# Re-verify SWE-bench Verified official grading from committed predictions
python -m swebench.harness.run_evaluation \
  --dataset_name princeton-nlp/SWE-bench_Verified \
  --predictions_path benchmarks/results/swebench_verified_30/predictions_locarness.jsonl \
  --max_workers 2 \
  --run_id locarness-repro
```
