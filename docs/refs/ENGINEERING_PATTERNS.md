# General Engineering & Algorithmic Patterns (Anchored Refbook)

Domain-general design patterns with permanent `[PAT-XX]` anchors. Consult on demand via `read_ref(query)` when designing multi-stage pipelines, constrained state machines, interpreters, or oracle-verified codecs.

## [PAT-01] Multi-Pass Rewrite & Transducer Pipeline
- **Applies when:** Transforming structured strings, trees, or state encodings through ordered rewrite rules (compilers, macro expanders, AST passes, string/regex transducers).
- **Invariants:**
  - `[PAT-01.1]` Canonicalize raw input into a fixed-width or sentinel-bordered representation before applying rewrite rules so boundary edge cases cannot bleed across rows/records.
  - `[PAT-01.2]` Generate rules programmatically via small, composable builder functions (one helper per rule category) — never hand-write giant monolithic rule dumps or hardcode single test inputs.
  - `[PAT-01.3]` Separate candidate-generation passes from global constraint-filter / validation passes, then normalize/deduplicate output in a dedicated final pass.
- **Anti-patterns:** Hardcoding literal test fixtures as rules; cramming parsing, generation, and global validation into a single monolithic pattern or 500-line script.

## [PAT-02] Space-for-Time Clocked State Machine
- **Applies when:** Implementing computation under a strict gate, instruction, or memory ceiling where unrolled combinational logic exceeds the budget.
- **Invariants:**
  - `[PAT-02.1]` Verify the simulator's exact tick/register propagation semantics (bit order, feedback timing, cycle budget) with a tiny <=30-line probe before building the full machine.
  - `[PAT-02.2]` Fold repeated arithmetic or search steps into clocked feedback registers, a step counter, and small multiplexers (bit-serial / restoring shift-subtract / iterative accumulator) instead of unrolling N copies.
  - `[PAT-02.3]` Test each register/sub-unit independently against a pure software reference oracle over boundary inputs (`0`, `1`, powers of 2, max) before wiring the final output stage.
- **Anti-patterns:** Leaving a passthrough wire skeleton that only matches trivial inputs; unrolling combinational multipliers/tables past the hard line/gate limit.

## [PAT-03] Minimal Core Kernel + Desugaring Evaluator
- **Applies when:** Building an interpreter, metacircular evaluator, DSL runtime, or VM on top of a constrained host language.
- **Invariants:**
  - `[PAT-03.1]` Audit the host runtime's exact primitive table, special forms, I/O semantics, and recursion/data-type limits directly from source BEFORE writing evaluator code.
  - `[PAT-03.2]` Keep the core evaluator minimal (literals, lookup, branch, definition/assignment, closure creation, application) and desugar higher-level syntax into core forms instead of duplicating evaluation logic.
  - `[PAT-03.3]` Represent environments and closures with explicit tagged structures and verify 1-level execution on every small test before testing self-hosting / nested evaluation.
- **Anti-patterns:** Assuming standard-library helpers or special forms not verified in the host runtime; deleting and rewriting the entire evaluator instead of surgically fixing one failing form.

## [PAT-04] Oracle-Driven Incremental Fitting & Round-Trip Codec
- **Applies when:** Reconstructing a program, compressed stream, or rendered output against a black-box or white-box verifier/decompressor with quantitative accuracy or size limits.
- **Invariants:**
  - `[PAT-04.1]` Build a minimal end-to-end baseline that passes round-trip / format validity first (even if oversized or low accuracy) and automate computing the exact metric (byte diff, L2 error, mismatch offset).
  - `[PAT-04.2]` Inspect the concrete mismatch or biggest size/error contributor programmatically on every iteration rather than guessing constants or looping blindly on raw disassembly.
  - `[PAT-04.3]` Optimize one bottleneck at a time while keeping the automated round-trip validity check green on every edit.
- **Anti-patterns:** Spending 70%+ of steps reading disassembly without writing a testable round-trip prototype; calling `done` without measuring the exact required similarity or byte-size threshold.

## [PAT-05] Regression-Ratchet & Differential Oracle Testing
- **Applies when:** Iteratively extending any multi-feature system across multiple edits or stages where later changes risk silently breaking earlier behavior.
- **Invariants:**
  - `[PAT-05.1]` Lock each passing milestone check into an append-only cumulative regression test (never weaken or delete earlier assertions when adding new features).
  - `[PAT-05.2]` Compare outputs against a simple brute-force reference oracle on small, boundary, and randomized inputs (`0`, empty, single-element, self-operation, inverse pair).
  - `[PAT-05.3]` Run verification after every 1–2 edits and fix regressions in earlier checks before adding the next feature.
- **Anti-patterns:** Editing 3+ times without running a test; spawning multiple duplicate scratch scripts (`solve1.py`, `solve2.py`) instead of refining one canonical tested implementation.

## [PAT-06] Surgical Contract & Call-Site Preservation
- **Applies when:** Extending or bug-fixing an existing multi-file codebase with public functions, parsers, evaluators, or callers outside the immediate edit site.
- **Invariants:**
  - `[PAT-06.1]` Inspect all callers and public signatures via AST/outline before changing any shared helper; preserve existing return arity and default behavior unless the spec explicitly changes them.
  - `[PAT-06.2]` Keep regex/parser anchors scoped properly (avoid `$`-anchored patterns with offset `.match(src, pos)`) and preserve all existing dispatch branches when adding new cases.
  - `[PAT-06.3]` Apply minimal surgical edits (`replace`) anchored on exact lines rather than overwriting whole modules.
- **Anti-patterns:** Widening a helper's return tuple under existing callers; dropping existing `isinstance`/dispatch branches during a rewrite.
