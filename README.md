# Locarness

**A stateless, test-verified coding harness for local LLMs — deterministic code, not the model, decides when a task is done.**

Locarness sits between your editor/CLI and any OpenAI-compatible local server (`/v1`: LM Studio, `llama.cpp`, Seppia, vLLM). Instead of letting chat history grow until a local model drifts, it builds a fresh AST-scoped prompt each step, locks edits to `write_roots`, runs tests in Docker, and commits only verified, zero-regression changes.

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

## How It Integrates

| Mode | Best For | Setup |
|---|---|---|
| **CLI (`lc`)** | Single-task runs, scripts, CI, or reproducing benchmarks | `bash scripts/setup.sh` + any `/v1` server (`--base-url`) |
| **Headless Container (`lc headless`)** | External harness benchmarks & CI containers (no Docker-in-Docker) | `lc headless --prompt ... --base-url ... --model ... --local-exec` |
| **IDE MCP (`locarness-slice-mcp`)** | Pairing Claude Code / Cursor / Codex with a local coder (`~1,551` tok schema) | Add `locarness-slice-mcp` to your IDE's MCP config |
| **100% Local Single-GPU** | Running planner + coder on one 12–16 GB GPU | Add `[planner]` + `[coder]` to `~/.config/locarness/slice.toml` |

```bash
# Linux / macOS                         # Windows (PowerShell)
bash scripts/setup.sh                   .\scripts\setup.ps1
```

## 3×8 Benchmark Wins (Spreadsheet Probe Suite & SWE-bench Pilot)

| Model / Benchmark | Locarness (No-Think) | Plain (Think ON) | Regressions | Speed / Tokens |
|---|---:|---:|---|---|
| **Qwen4-35B-A3B `UD-Q3_K_XL`** *(24 GB)* | **24 / 24 (100%)** | 20 / 24 (83.3%) | **0** vs 0 | **2.5× faster** |
| **Qwen3.8-27B `Q3_K_XL`** *(16 GB)* | **24 / 24 (100%)** | 8 / 24 (33.3%) | **0** vs **20** | **1.6× faster** |
| **Qwen3.8-27B `Q2_K_XL`** *(2-bit, 9.3 GB)* | **23 / 24 (95.8%)** | 8 / 24 (33.3%) | **0** vs 0 | **4.6× faster · 9.3× fewer out tok** |
| **All 13 probe models** *(312 runs)* | — | — | **0** vs **463** | `~90%+` KV prefix cache hits |
| **SWE-bench Verified pilot** *(N=28, Lite)* | **10 / 28 (35.7%)** | 9 / 28 (32.1%) | `0` infra errors | **5.76× faster · 11.6× fewer out tok** |

> Full 13-model matrix, 3-way Q2 control (`Plain Think ON` vs `Plain No-Think` vs `Locarness`), and receipts: **[docs/BENCHMARKS.md](docs/BENCHMARKS.md)**.

## Full-ROM GBA Stress Test (Overview)

*Dragon Ball Z: The Legacy of Goku* (GBA US retail ROM, user-supplied; no ROM or game code in repo) on **1× RTX 5080 (16 GB)** with **`Qwen3.8-27B UD-Q2_K_XL`** (`9.15 GiB`, 2-bit, `32K`, No-Think) using a minimal prompt.

| Phase | Model | Result | Key Numbers |
|---|---|---:|---|
| **Run 1** (baseline, 300 fns) | `27B Q2` (No-Think) | **255 / 300** (`85.0%`) | `0` regressions; 45 blocked by export/harness friction |
| **Run 2** (full ROM, after generalized fixes) | `27B Q2` (No-Think) | **884 / 885** solo → **885 / 885** (`100%`) | `6,469/6,477` valid tool calls (`99.88%`), `0` regressions, `52,869` LOC C11, `6.65 h` |
| **Control** (Thinking ON, Wave 887) | `27B Q2` (Think ON) | **0 / 1** (`BLOCKED`) | `0/2` tool calls, `804.4s` (No-Think solved it in `57.7s` / `6` steps) |
| **Autonomous bring-up** | `27B Q2` → `Qwen4-35B-A3B` | `119/119` GCC-14 · `103/126` stubs · `3/3` runtime | `27B Q2` healed 3 crashes (`DMA3` active); `Qwen4` went `8/8` (`OAM=82–100`) |
| **Greenfield ARMv4T recompiler** | `27B Q2` (No-Think) + `read_ref` + `autosplit.py` | **7 / 7 (`100%`)** self-planned slices (`3,274` LOC, `1h 06m`) | Zero human slicing/code; auto-split recovered `Slice 1` (4/4) & `Slice 4` (2/2) *(scaffold only; live CPU loop next)* |

> Full rig specs, run explanations, tool-call/token breakdowns, generalized fixes, ceilings & footnotes: **[docs/GBA_RECOMPILE_BENCHMARK.md](docs/GBA_RECOMPILE_BENCHMARK.md)**.

## Documentation

| Doc | What's Inside |
|---|---|
| **[docs/GETTING_STARTED.md](docs/GETTING_STARTED.md)** | Install, MCP & CLI quickstart, workspace git flow, single-GPU swap |
| **[docs/BENCHMARKS.md](docs/BENCHMARKS.md)** | Full 13-model Master Table, 3-way Q2 control, SWE-bench Verified pilot, reproduction |
| **[docs/GBA_RECOMPILE_BENCHMARK.md](docs/GBA_RECOMPILE_BENCHMARK.md)** | Full GBA decompilation & autonomous bring-up report (exact 5 prompts, slice history, tool calls, fixes, ceilings) |
| **[docs/MILESTONE_JOURNEY.md](docs/MILESTONE_JOURNEY.md)** | Chronicle of every "model ceiling" that turned out to be a Locarness door (`read_ref`, `autosplit`, `scope_heal`, `triage`) |
| **[docs/TESTS.md](docs/TESTS.md)** | All 5 test layers, scoring rules, and how to re-run or re-verify results |
| **[docs/SLICE_MCP.md](docs/SLICE_MCP.md)** | Full 8-tool MCP reference and `slice.toml` configuration |
| **[docs/HOW_A_RUN_WORKS.md](docs/HOW_A_RUN_WORKS.md)** | Step-by-step anatomy of one run with a real first prompt |
| **[docs/FINDINGS.md](docs/FINDINGS.md)** | Full research record, ablations, limits, and related work |

---

*Disclosure: Locarness and its documentation were built with AI coding assistants; all benchmark runs, Docker evaluations, and result receipts in `benchmarks/results/` are real and unedited.*
