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
