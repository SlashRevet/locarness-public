# Getting Started with Locarness

## 1. How Locarness Works (60-Second Overview)

Most coding agents keep one growing chat history and rely on the model to decide when it is done. Local models (especially 2-bit/3-bit quants at 16K context) fail in that setup by losing track of edits, regressing earlier code, or burning thousands of thinking tokens.

Locarness moves control **out of the prompt and into deterministic code**:

```text
  Your IDE / MCP Client (Planner)          Locarness (Stateless Harness)          Any Local LLM (/v1)
  ┌─────────────────────────────┐          ┌──────────────────────────────┐       ┌──────────────────┐
  │ Claude Code / Cursor /      │  MCP     │ 1. 0-LLM AST index (init)    │       │ llama-server     │
  │ Codex / LM Studio Bionic    │ ───────► │ 2. Fresh prompt per step     │ ────► │ LM Studio        │
  │                             │  diff +  │ 3. Enforced write_roots      │ ◄──── │ Ollama / vLLM    │
  │ Inspects compact maps,      │ ◄─────── │ 4. Docker sandbox tests      │       │ (Thinking OFF,   │
  │ proposes focused slices     │  status  │ 5. F-### bounded self-repair │       │  16K context)    │
  └─────────────────────────────┘          └──────────────────────────────┘       └──────────────────┘
```

- **Zero-LLM AST Indexing (`init_repo`):** Indexes Python, Rust, C/C++, JS/TS, and Go symbols into `.locarness/ast_index.json` before the LLM ever runs, so the model reads targeted AST slices instead of dumping whole files.
- **Stateless Step Loop:** Every step builds a fresh prompt from the live files on disk + step history — no lossy chat summarization.
- **Code-Enforced Guardrails:** `write_roots` restricts which files can be edited, syntax errors are rejected before touching disk, repetition loops are detected, and `"done"` is refused until acceptance + regression tests pass inside Docker.
- **Self-Repair & Escalation:** If a slice fails, Locarness captures an immutable `F-###` failure contract, runs a bounded AST-scoped repair pass (auto-adapting `reply_form=template`, `numbered_parts`, or `loop_collapse` checkpoint-resume), promotes permanent regression tests on success, or writes a compact `.locarness/escalations/escalation_F-###.md` bundle for a cloud model if retries are exhausted.

---

## 2. Install (3 Minutes)

### Prerequisites
- **Python 3.12+** and **[uv](https://docs.astral.sh/uv/)**
- **Docker** (rootless or standard, daemon running) for the isolated test sandbox
- **Any OpenAI-compatible local LLM server** (default: `http://127.0.0.1:1234/v1` — works with `llama-server`, LM Studio, Ollama, or vLLM; **16,384 context** recommended)

### One-Command Setup
```bash
git clone <repo-url> locarness
cd locarness

# Linux / macOS
bash scripts/setup.sh

# Windows (PowerShell, with Docker Desktop running)
.\scripts\setup.ps1
```

`scripts/setup.sh` checks `uv` and `docker`, installs Python dependencies (`uv sync`), builds the `locarness/sandbox:1` Docker image, and runs the core sanity tests.

<details>
<summary>Or run the 3 install steps manually</summary>

```bash
uv sync
docker build -f sandbox/Dockerfile -t locarness/sandbox:1 sandbox/
uv run pytest -q tests/test_slice_mcp.py tests/test_phase2_ast_repair.py
```
</details>

---

## 3. Pick Your Path to Run

### Path A (Recommended): Connect to Your IDE / MCP Client (`locarness-slice-mcp`)

Drop Locarness into **any existing git repository** via its slim 8-tool MCP server (`~1,550` tokens schema overhead):

- **Claude Code:**
  ```bash
  claude mcp add locarness -- uv run --quiet --project /path/to/locarness locarness-slice-mcp
  ```
- **Cursor / Codex / LM Studio (`mcp.json`):**
  ```json
  {
    "mcpServers": {
      "locarness": {
        "command": "uv",
        "args": ["run", "--quiet", "--project", "/path/to/locarness", "locarness-slice-mcp"]
      }
    }
  }
  ```
- **LM Studio Bionic (`~/.lmstudio/apps/bionic/.internal/ng-mcp.json`):** See [docs/SLICE_MCP.md](SLICE_MCP.md#1-lm-studio-bionic-100-local-showcase).

**Workflow inside your MCP client:**
1. Point your client at your repo and ask it to run **`init_repo`** (0-LLM AST indexing) or **`inspect_task`**.
2. Review the proposed slice plan (**`propose_slices`**) — Locarness pre-verifies that each acceptance test fails before running.
3. Run slices one by one (**`run_slices`**) against your local model.

**Configuring your local coder model:**
- If you already have a model loaded on `http://127.0.0.1:1234/v1` (LM Studio, `llama-server`, Ollama), no swap config is needed.
- If your planner and coder **share one local GPU** (e.g., 16 GB card), create `~/.config/locarness/slice.toml` (or `.locarness/config.toml`) to enable automatic model swapping — see [docs/SLICE_MCP.md](SLICE_MCP.md#optional-single-gpu-swap-config-configlocarnessslicetoml-or-locarnessconfigtoml).

---

### Path B: Run Directly from the CLI / Reproduce Benchmarks

Start any OpenAI-compatible server (`llama-server`, LM Studio, etc.) at e.g. `http://127.0.0.1:1234/v1` with **16,384 context**, then run a single benchmark task:

```bash
uv run python -m bench.run \
  --model <your-model-id> \
  --label my-first-run \
  --base-url http://127.0.0.1:1234/v1 \
  --items E08 \
  --hooks prove,minimap \
  --no-profiles \
  --context 16384 \
  --max-output 8192 \
  --restarts 1 \
  --escalation same \
  --repair
```

- Run logs and step-by-step transcripts are saved under `runs/p0/my-first-run/`.
- Pass `--set probe` instead of `--items E08` to run all 8 probe items.
- See [docs/BENCHMARKS.md](BENCHMARKS.md) for measured results across 13 model/quant configurations + our SWE-bench Verified pilot.

---

## 4. Workspaces, Git Flow & Single-GPU Setup

- **How edits flow into your repo (MCP `run_slices`):**
  - `run_slices` operates directly on your **current git branch** inside the target workspace.
  - **Accepted slice:** Auto-committed cleanly to your current branch (returns commit SHA + `git diff`).
  - **Failed / blocked slice:** Automatically **rolled back** to the pre-slice commit (`0` broken edits left behind); returns a structured `diagnosis` + `.locarness/escalations/escalation_F-###.md`.
  - **Best practice:** Start on a clean feature branch (`git checkout -b locarness/my-feature`), run your wave, review with `git log -p`, and merge into `main` when satisfied. *(The CLI `lc run` also supports isolated git worktrees via `lc checkouts` / `lc take`.)*
- **Fresh project checklist:**
  1. Ensure the folder is a git repo with at least one commit (`git init && git commit`).
  2. Add `.locarness/` to `.gitignore` so local state (`project.db`, `ast_anchors.json`) stays out of git.
  3. Because `propose_slices` enforces **red-before-green**, a brand-new repo needs at least one failing test (or a `python -c "assert ..."` smoke check) as `accept_cmd`.
- **Multi-project isolation:** Install Locarness **once**; every project keeps its own isolated `.locarness/` folder (`workspace="/path/to/repo"`).
- **LM Studio single-GPU swapping vs. same model:**
  - **Same model for planner & coder:** Omit `[planner]` in `slice.toml` — Locarness is stateless (fresh prompt every step), so it reuses the already-loaded model with zero reload overhead.
  - **Different planner & coder on 1 GPU:** Run `lms ls` to copy exact `model_key` strings into `~/.config/locarness/slice.toml` (`[planner]` + `[coder]`) for automatic unload/load swapping.

---

## 5. Troubleshooting

| Symptom | Fix |
|---|---|
| `Cannot connect to the Docker daemon` | Start Docker (`systemctl --user start docker` for rootless, or `sudo systemctl start docker`) and verify `docker ps` works. |
| `Unable to find image 'locarness/sandbox:1'` | Run `docker build -f sandbox/Dockerfile -t locarness/sandbox:1 sandbox/` (or `bash scripts/setup.sh`). |
| `context length exceeded` / HTTP 400 | Load your model with at least **`16384` context** (or pass `--context 8192 --max-output 4096` for 8K loads). |
| Older coder model breaks JSON newlines | Pass `--repair` — Locarness automatically detects JSON syntax corruption and switches the repair pass to `reply_form=template`. |
| Want deeper internals? | Read [docs/HOW_A_RUN_WORKS.md](HOW_A_RUN_WORKS.md) (step-by-step prompt anatomy) and [docs/FINDINGS.md](FINDINGS.md). |
