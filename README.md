# Locarness

**A stateless, test-verified coding harness for local LLMs — deterministic code, not the model, decides when a task is done.**

```mermaid
flowchart TD
    Plan["1. Plan & Index\nYour IDE / MCP Client + 0-LLM AST Index (init_repo)\nBottom-Up Import Order · Red-Before-Green Pre-Check"]

    subgraph Loop ["2. Stateless Local Coding Loop (16K Context, Thinking OFF)"]
        Step["Fresh Prompt per Step\nLive Files + AST Slices + Governing D-### Rules\nHard-Enforced write_roots + Syntax Guard"]
        LLM["Any Local LLM (/v1)\nllama-server · LM Studio · Ollama · vLLM"]
        Step <--> LLM
    end

    Gate{"3. Isolated Docker Gate\n--network none · Tests + Prove + Regressions"}

    Commit["Clean Git Commit on Your Branch\n0 Accepted Regressions"]

    subgraph Repair ["4. Self-Repair & Escalation Loop (Immutable F-### Contract)"]
        Fix["Bounded AST-Scoped Repair (1-2 Tries)\nAuto-Adapts: template · numbered_parts · loop_collapse Checkpoint-Resume"]
        Promote["Promote Permanent Regression Test\n+ Log Root Cause as D-### Rule"]
        Esc["Retry Cap Hit -> Write escalation_F-###.md\nAST Slice + 1-Hop Signatures + Rejected Diffs + Gate"]
        Cloud["Optional Cloud Model / Chat\nReturns Unified Diff -> Re-Verified by Local Gate"]
        Rollback["Safe Git Rollback\n0 Broken Code Left Behind"]
    end

    Plan --> Step
    Step --> Gate
    Gate -- "All Pass" --> Commit
    Gate -- "Fail / Edge Audit" --> Fix
    Fix -- "Passes Gate" --> Promote --> Commit
    Fix -- "Cap Reached" --> Esc
    Esc -- "Apply Cloud Patch" --> Cloud --> Gate
    Esc -- "Stop Here" --> Rollback

    style Commit fill:#1b4332,stroke:#52b788,color:#ffffff
    style Gate fill:#1d3557,stroke:#457b9d,color:#ffffff
    style Rollback fill:#4a1c1c,stroke:#e63946,color:#ffffff
```

**Why Locarness?**
- **Make 2-bit models match 4-bit MoEs:** On isolated multi-file tasks, a **9.3 GB 2-bit dense model (`Qwen3.8-27B Q2_K_XL`)** under Locarness hits **95.8% (23/24)** — matching a **34 GB 4-bit MoE (`Qwen4-35B-A3B UD-Q4_K_XL`)** and jumping **+62.5 points** over its own Plain baseline (`33.3%`).
- **Make 12–16 GB consumer GPUs viable for real coding:** Run at **16K context with thinking OFF** — replacing growing chat histories with AST-scoped prompts, Docker-sandboxed tests, `write_roots` locks, and automatic git rollback (**0 accepted regressions** across 312 runs).

## Headline Results

- **Spreadsheet Probe Suite (Full Locarness — 8 tasks × 3 rounds = 24 runs/model, Docker-scored):**
- **SWE-bench Verified Pilot (Lightweight AST/gate adapter — 30 stratified tasks, 28 runnable, official `swebench==4.0.4` grader):**

| Benchmark / Model | Locarness (No-Think) | Plain (Think ON) | Accepted Regressions | Speed / Tokens |
|---|---:|---:|---|---|
| **Qwen4-35B-A3B `UD-Q3_K_XL`** *(Full, 24 GB)* | **24 / 24 (100%)** | 20 / 24 (83.3%) | **0** vs 0 | **2.5× faster** |
| **Qwen3.8-27B `Q3_K_XL`** *(Full, 16 GB)* | **24 / 24 (100%)** | 8 / 24 (33.3%) | **0** vs **20** | **1.6× faster** |
| **Qwen3.8-27B `Q2_K_XL`** *(Full, 2-bit, 12 GB)* | **23 / 24 (95.8%)** | 8 / 24 (33.3%) | **0** vs 0 | **4.6× faster** |
| **Qwen4-35B-A3B `UD-Q4_K_XL`** *(Full, 2×3090)* | **23 / 24 (95.8%)** | 21 / 24 (87.5%) | **0** vs 0 | **1.5× faster** |
| **All 13 probe models** *(312 Full Locarness runs)* | — | — | **0** vs **463** | — |
| **SWE-bench Verified pilot** *(Lite adapter, N=28)* | **10 / 28 (35.7%)** | 9 / 28 (32.1%) | `0` infra errors | **5.76× faster · 11.6× fewer tokens** |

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

- **`v0.1` (Current Release):** Stateless harness, 8-tool Slice MCP (`init_repo`, `propose_slices`, `run_slices`, `F-###` self-repair, `loop_collapse` checkpoint-resume, cloud escalation bundles), 1-command Linux/Windows setup, and auditable benchmark receipts.
- **`v0.2` (Hardening & Full SWE-bench Waves):** Incorporate community feedback, add **git worktree isolation** for MCP `run_slices`, **adaptive per-slice test timeouts**, a **deterministic `propose_slices` token-budget gate**, **`lc stats` local telemetry/savings summary**, and run **Full Locarness** on **SWE-bench Verified** in per-repo waves (`N=50–100+`) with warm Docker/KV caches.
- **`v0.3` (Multi-Language & GBA Recompile Stress Test):** Add first-class **TypeScript & C/C++** verification digests/`edge_audit`, and stress-test Locarness end-to-end on a full small **GBA static recompile** — publishing **benchmark metrics, failure-pattern catalogue, and verification results only** (no game/ROM code), proof-checked against an existing private reference recompile.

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
Built from private commit `fcf008823ae2210156f18e7c9fa2e28fc10c0dde`.
