# Testing Architecture

Locarness separates **harness self-tests** from **benchmark evaluation suites**, and runs all untrusted model code inside a network-isolated Docker sandbox (`--network none`, `--memory 2g`, `--pids-limit 256`).

## 1. Test Layers at a Glance

| Layer | Location | Needs GPU? | Needs Docker? | Purpose |
|---|---|---:|---:|---|
| **Core Unit Tests** | `tests/test_slice_mcp.py`, `tests/test_phase2_ast_repair.py`, `tests/test_*.py` | No | Only loop tests | Verifies AST indexing, `F-###` repair immutability, retry caps, escalation bundles, MCP tools, and store logic |
| **Visible Benchmark Tests** | `bench/spreadsheet/tests_visible/` | No | Yes | Shown to the model during a benchmark run |
| **Goal Proofs (`prove`)** | `bench/spreadsheet/proofs/` | No | Yes | Pre-written behavioral goal tests + earlier-task regression checks; `"done"` is refused while any fails |
| **Hidden Grading Tests** | *(kept private, not exported)* | No | Yes | Run only post-run to score "fully right" without leaking to the model or public training sets |
| **SWE-bench Verified** | `benchmarks/results/swebench_verified_30/` | For inference | Yes | Official `swebench==4.0.4` Docker grader running upstream `FAIL_TO_PASS` + `PASS_TO_PASS` suites |

## 2. Running the Harness Tests

```bash
# Fast core sanity suite (no GPU, no Docker)
uv run pytest -q tests/test_slice_mcp.py tests/test_phase2_ast_repair.py

# Full exported test suite
uv run pytest -q
```

## 3. How a Run Is Scored

In the spreadsheet probe suite (`bench/spreadsheet/`):
1. **Runtime acceptance (`accepted`):** The model must pass all visible tests (`tests_visible/`), all `prove` goal tests, oracle-free `edge_audit` invariants (when `--repair` is enabled), and introduce **0 regressions** on prior tasks.
2. **Post-run grading (`PASS`):** A run counts as a benchmark PASS only if it was `accepted`, passed **100% of hidden tests**, and introduced **0 regressions**.
3. **Public reproduction note:** Because `tests_hidden/` stays private so the benchmark remains uncontaminated, running `bench.run` in the public repo scores on visible tests + `prove` goals + regression checks and reports that explicitly.

## 4. Re-Verifying SWE-bench Verified Predictions

You can independently re-grade our committed predictions (`predictions_plain.jsonl` and `predictions_locarness.jsonl`) with the official `swebench==4.0.4` Docker harness:

```bash
python -m swebench.harness.run_evaluation \
  --dataset_name princeton-nlp/SWE-bench_Verified \
  --predictions_path benchmarks/results/swebench_verified_30/predictions_locarness.jsonl \
  --max_workers 2 \
  --run_id locarness-repro
```
