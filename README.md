# Locarness

**A stateless, test-verified coding harness for local LLMs. Deterministic code, not the model, decides when a task is done.**

> **Why Locarness? (The Two Truck Drivers)**  
> Picture two truck drivers given the same delivery route with the same broken gear: a coffee-stained paper map and a trailer that barely holds the cargo. The veteran driver (a frontier or 100B+ model) still makes it to the destination, while the less experienced driver (a small, heavily quantized local model) takes a wrong turn and loses half the load. Instead of spending months retraining the rookie, you upgrade the equipment: **GPS navigation** (AST symbol retrieval), **clear maps for the roads under the coffee stain** (`read_ref` reference manuals), **a modern truck** (stateless prompts, `autosplit`, and `scope_heal`), and **locked cargo straps** (`write_roots`, Docker test gates, and git rollback). Suddenly the veteran finishes faster, and the rookie delivers the entire load safely with zero cargo lost. **That is Locarness**: we do not claim to make a small model's weights smarter, we extract the latent capability already inside them with better engineering infrastructure. *(Why this works against quantization error compounding, backed by our `8/24 → 23/24` and `59/80 → 4` receipts: [docs/MILESTONE_JOURNEY.md](docs/MILESTONE_JOURNEY.md).)*

```mermaid
flowchart LR
    Plan["1. Plan & AST Index\ninit_repo · Import Order"]
    Loop["2. Stateless Loop\nFresh Prompt · write_roots"]
    LLM["Local LLM (/v1)\n16K · Thinking OFF"]
    Gate{"3. Docker Gate\nTests + Prove"}
    Commit["Clean Git Commit\n0 Regressions"]

    Fix["4. F-### Repair (1-2x)\nAST Slice · Checkpoint"]
    Promote["Promote Test + D-###"]
    Esc["escalation_F-###.md\nOptional Cloud Diff"]
    Rollback["Safe Git Rollback\n0 Broken Code"]

    Plan --> Loop --> Gate
    Loop <--> LLM
    Gate -- Pass --> Commit
    Gate -- Fail --> Fix
    Fix -- Pass --> Promote --> Commit
    Fix -- Cap --> Esc
    Esc -- Patch --> Gate
    Esc -- Stop --> Rollback

    style Commit fill:#1b4332,stroke:#52b788,color:#ffffff
    style Gate fill:#1d3557,stroke:#457b9d,color:#ffffff
    style Rollback fill:#4a1c1c,stroke:#e63946,color:#ffffff
```

**Why Locarness?**
- **Make 2-bit models match 4-bit MoEs:** On isolated multi-file tasks, a **9.3 GB 2-bit dense model (`Qwen3.8-27B Q2_K_XL`)** under Locarness hits **95.8% (23/24)** — matching a **34 GB 4-bit MoE (`Qwen4-35B-A3B UD-Q4_K_XL`)** and jumping **+62.5 points** over its own Plain baseline (`33.3%`).
- **Make 12–16 GB consumer GPUs viable for real coding:** Run at **16K context with thinking OFF** — replacing growing chat histories with AST-scoped prompts, Docker-sandboxed tests, `write_roots` locks, and automatic git rollback (**0 accepted regressions** across 312 runs).

## Visual Highlights (`v0.3.2`)

> **Same weights, pure harness lift:** Below are real, unedited results measured on a single consumer RTX 5080 (16 GB) across `Qwen3.5-9B Q8_0`, `Qwen3.8-27B Q2_K_XL` (9.15 GB 2-bit), and `Qwen4-35B-A3B STQ-3` (full tables & reproduction commands in [docs/BENCHMARKS.md](docs/BENCHMARKS.md)).

![Qwen3.5-9B Q8_0 Pure Harness Lift](docs/assets/9b_harness_lift.png)

![Qwen3.8-27B Q2 Control and Capability-Tier Speedup](docs/assets/27b_control_and_tier.png)

![Terminal-Bench 2.1 gen20 v11 vs v14](docs/assets/tb21_v11_vs_v14.png)

### Web UI Run Inspector (`locarness-ui`)
Every step, tool call, diff, test digest, and `F-###` repair attempt is stored in SQLite (`store.db`) and inspectable live in the built-in FastAPI web UI (`uv run locarness-ui`):

![Locarness Web UI Step Inspector on E09 Repair](docs/assets/locarness_ui_e09.png)

## Headline Results

> **Benchmark version note:** The Spreadsheet Probe (`3×8`, 13 models), 3-Way Control Test, and SWE-bench Verified pilot below were recorded on **`Locarness v0.1.x` (`2026-11-26` baseline)** — *before* `v0.2.0–v0.2.4` added `autosplit`, `read_ref`, `scope_heal`, `triage`, and C/C++ `namespan`. Newer `v0.2.x` runs (such as the GBA stress test and Windows `1×8` reproduction) are tagged with their exact version in their respective docs.

- **Spreadsheet Probe Suite (Full Locarness `v0.1.x` — 8 tasks × 3 rounds = 24 runs/model, Docker-scored):**
- **SWE-bench Verified Pilot (Lightweight `v0.1.x` AST/gate adapter — 30 stratified tasks, 28 runnable, official `swebench==4.0.4` grader):**

| Benchmark / Model | Locarness (No-Think) | Plain (Think ON) | Accepted Regressions | Speed / Tokens |
|---|---:|---:|---|---|
| **Qwen4-35B-A3B `UD-Q3_K_XL`** *(Full, 24 GB)* | **24 / 24 (100%)** | 20 / 24 (83.3%) | **0** vs 0 | **2.5× faster** |
| **Qwen3.8-27B `Q3_K_XL`** *(Full, 16 GB)* | **24 / 24 (100%)** | 8 / 24 (33.3%) | **0** vs **20** | **1.6× faster** |
| **Qwen3.8-27B `Q2_K_XL`** *(Full, 2-bit, 12 GB)* | **23 / 24 (95.8%)** | 8 / 24 (33.3%) | **0** vs 0 | **4.6× faster** |
| **Qwen4-35B-A3B `UD-Q4_K_XL`** *(Full, 2×3090)* | **23 / 24 (95.8%)** | 21 / 24 (87.5%) | **0** vs 0 | **1.5× faster** |
| **All 13 probe models** *(312 Full Locarness runs)* | — | — | **0** vs **463** | — |
| **SWE-bench Verified pilot** *(Lite adapter, N=28)* | **10 / 28 (35.7%)** | 9 / 28 (32.1%) | `0` infra errors | **5.76× faster · 11.6× fewer tokens** |

## 3-Way Control Test: Why Thinking Hurts 2-Bit Quants (`Qwen3.8-27B Q2_K_XL`, 9.3 GB)

| Arm (16K Context, Same 2-Bit Weights) | Tasks Fully Right | Hidden Tests Passed | Regressions | Output Tokens | Wall Time |
|---|---:|---:|---:|---:|---:|
| **Plain (Think ON)** | 8 / 24 (33.3%) | 80 / 219 (36.5%) | 0 | 861,997 | 167.4m |
| **Plain (No-Think)** | 9 / 24 (37.5%) | 179 / 219 (81.7%) | **36** | 202,306 | **29.6m** |
| **Locarness (No-Think)** | **23 / 24 (95.8%)** | **218 / 219 (99.5%)** | **0** | **92,459** | 36.6m |

Turning thinking **OFF** eliminates low-bit quantization overthinking (`36.5% → 81.7%` hidden tests, **5.6× faster**), yet Plain still stops at "mostly right" (`9/24` tasks, `36` regressions). Adding **Locarness** on the exact same No-Think 2-bit model closes the gap to **`218/219` (99.5%)** hidden tests, **`23/24` (95.8%)** tasks, **`0` regressions**, and **9.3× fewer output tokens** than Plain (Think ON).

## Token Economics & Overhead

| Metric | Measured Number | Why It Matters |
|---|---|---|
| **MCP schema overhead** (`locarness-slice-mcp`, 8 tools) | **`~1,551` tokens** (`6,207` chars) | Slim footprint before your first prompt — leaves 16K context wide open |
| **Output tokens (Spreadsheet Probe)** | **3.7× – 7.2× fewer** (`~3K` vs `10K–22K`) | No thinking-token runaway; **~90%+ KV prefix cache hits** on prompt tokens |
| **Output tokens (SWE-bench Verified pilot)** | **11.6× fewer** (`45.6K` vs `528.5K`) | Also **−19.8% prompt tokens** (`2.69M` vs `3.35M`) and **5.76× faster** wall time |
| **Engine A/B control** (`UD-IQ4_XS`: Seppia vs `llama.cpp`) | **Identical `22 / 24`** (`0` regressions) | Gains come from the harness structure, not inference-engine quirks |

## Pick Your Setup (Lightweight → Full)

| Mode | Best For | What You Need |
|---|---|---|
| **Lightweight (CLI only)** | Quick single-task runs or reproducing benchmarks — no MCP, no `slice.toml` | `bash scripts/setup.sh` + any `/v1` server (`--base-url`) |
| **Standard IDE (MCP)** | Pairing Claude Code / Cursor / Codex with an already-loaded local coder | Add `locarness-slice-mcp` to your IDE's MCP config |
| **100% Local Single-GPU** | Running planner + coder on one 16 GB card (e.g. LM Studio Bionic) | Add `[planner]` + `[coder]` to `~/.config/locarness/slice.toml` |

```bash
# Linux / macOS                         # Windows (PowerShell)
bash scripts/setup.sh                   .\scripts\setup.ps1
```

## Included Tests & Reproducibility

- **Included & runnable:** Full harness unit tests (`tests/`), the 20-task benchmark codebase with visible tests + `prove` goal suites (`bench/spreadsheet/`), and 75 auditable result receipts (`benchmarks/results/`, including SWE-bench predictions you can re-grade yourself).
- **Kept private:** Only `bench/spreadsheet/tests_hidden/` stays private to prevent benchmark contamination.

## Roadmap

- **`v0.1` – `v0.2`:** Stateless harness, 8-tool Slice MCP, `autosplit`, `read_ref`, `scope_heal`, `lc headless --local-exec`, and auditable benchmark receipts.
- **`v0.3.0` – `v0.3.2` (Current Release):** Full GBA recompile stress test (`885/885` solo, `7/7` greenfield slices), `clean_feedback` + `descriptive_tools`, `#36` Layer 1 Slicing Archetypes, `#37` Best-Checkpoint & Cross-Restart Ratchet, `NOOP-CIRCUIT`, simplified 3-stage recovery (`9B Q8`: **`47.9% → 89.0%`** hidden, `7/8 ACC`, `0` reg; `27B Q2`: **`8/8 FULL`**, `93` final steps, `-55%` time with 27B-tier tuning), and **Terminal-Bench 2.1 `gen20`: `10/20 → 13/20 (65.0%)`** (`+3` flips, `0` reg, `-30.8%` steps).
- **`v0.4.0` (Next):** Larger real-repo **SWE-bench Verified / Terminal-Bench** validation + **#40 Capability-Tier Presets (`small | medium | large`)**, cleaned-up `.locarness/config.toml`, and `lc doctor` zero-cloud setup wizard.

## Documentation

| Doc | What's Inside |
|---|---|
| **[docs/GETTING_STARTED.md](docs/GETTING_STARTED.md)** | Install, MCP & CLI quickstart, workspace git flow, single-GPU swap, troubleshooting |
| **[docs/BENCHMARKS.md](docs/BENCHMARKS.md)** | Full 13-model Master Table, SWE-bench Verified pilot, and reproduction commands |
| **[docs/TESTS.md](docs/TESTS.md)** | All 5 test layers, scoring rules, and how to re-run or re-verify results |
| **[docs/SLICE_MCP.md](docs/SLICE_MCP.md)** | Full 8-tool MCP reference and `slice.toml` configuration |
| **[docs/HOW_A_RUN_WORKS.md](docs/HOW_A_RUN_WORKS.md)** | Step-by-step anatomy of one run with a real first prompt |
| **[docs/FINDINGS.md](docs/FINDINGS.md)** | Full research record, ablations, limits, and related work (`DECISIONS.md`, `EXPERIMENTS.md`, `RULINGS.md`) |

---

*Disclosure: Locarness and its documentation were built with AI coding assistants; all benchmark runs, Docker evaluations, and result receipts in `benchmarks/results/` are real and unedited.*

---
Built from private commit `9639b5c67b2d0028c9948a280bfe70902d41fea8`.
