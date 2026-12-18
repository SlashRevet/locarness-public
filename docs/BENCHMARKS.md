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
