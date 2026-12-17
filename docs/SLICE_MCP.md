# Locarness Slice MCP (`locarness-slice-mcp`)

A slim 8-tool stdio/HTTP MCP server that works with **any MCP client** — **LM Studio Bionic** (100% local desktop UI), **DeerFlow**, **Claude Code**, **Codex**, **Cline**, or **Cursor** — backed by Locarness's full stateless coding harness.

- **Planner / Slicer (your MCP client):** Any long-context model (e.g. a local MoE like `Qwen4-35B-A3B` at 128k in Bionic, or Claude/Codex in the cloud) inspects compact repo maps (`Python`, `Rust`, `C/C++`, binary files), plans 1–8 focused slices per wave, and confirms with you.
- **Coder / Worker (Locarness):** A fast local dense model (e.g. `Qwen3.8-27B` at 16k + MTP) executes each slice in Locarness's stateless loop with **code-enforced `write_roots`**, Docker-sandboxed red-before-green acceptance checks, and git commits/rollbacks.
- **Opt-in Single-GPU Auto-Swap:** When `[planner]` is configured (for 100% local setups like Bionic on a single 16 GB GPU), `run_slices` unloads the planner, loads the coder via `lms`, runs the slice(s), and reloads the planner. When `[planner]` is omitted (e.g. Claude Code or Codex), **no planner swap happens** — it uses your already-loaded local coder directly.

## The 8 Tools

| Tool | Purpose |
|---|---|
| `init_repo(workspace)` | Zero-LLM AST indexer (`Python`, `Rust`, `C/C++`, `JS/TS`, `Go`) that writes `.locarness/ast_index.json` + god-module outlines (`>300` lines) so Locarness can drop into any repo and start slicing immediately. |
| `inspect_task(request, workspace)` | Returns files, Python/Rust/C symbols, import graph, shared contracts, tests, `SPEC.md`, active SQLite decisions, and any saved handover + completed slices. Auto-runs `init_repo` if needed and remembers the last-used `workspace`. |
| `propose_slices(slices, workspace)` | Validates `write_roots`, orders slices bottom-up by imports, pre-checks every `accept_cmd` in the Docker sandbox (must fail before running, no Python syntax errors), attaches kept contracts, and saves the plan. |
| `run_slices(plan_id, slice_num, coder, workspace)` | Runs one slice (`slice_num=1`, recommended for clients with a 60s tool timeout) or the whole wave with enforced `write_roots`, automatic governing-decision grounding, optional single-GPU swap, desktop notification (`notify-send`), and git diff output. |
| `save_handover(goal, done, next_steps, key_facts, workspace)` | Writes `.locarness/handover.json` and `.locarness/HANDOVER.md` so a brand-new 0-token chat picks up right where the last one left off. |
| `log_decision(title, body, topic, touches, anchor_note, supersedes, anchor, workspace)` | Deterministically allocates `D-###` and mints/links a `[topic.n]` anchor in `.locarness/project.db`, links `file:`/`sym:`/`commit:` targets, and mirrors `.locarness/DECISIONS.md` and `.locarness/ANCHORS.md`. |
| `query_decisions(decision_id, anchor, file, symbol, topic, query, workspace)` | Bidirectional deterministic lookup: `D-###` ↔ `[topic.n]` ↔ `file:`/`sym:` links ↔ FTS5 search ↔ live `D-###`/`[topic.n]` code-comment pointers. |
| `build_edge_tests(cases, imports, probe_setup, probes, lang, workspace)` | Observes real baseline values from the workspace (`probes`) and renders contract-grounded edge-case tests (`self_op`, `empty_noop`, `round_trip`, `boundary`, `inverse_pair`, `isolation`, `determinism`) for Python, C, or Rust. |

---

## Client Setup

### 1. LM Studio Bionic (100% local showcase)
Add to `~/.lmstudio/apps/bionic/.internal/ng-mcp.json` (Bionic requires `"env": {}` inside `connection`):

```json
{
  "id": "replace-with-uuid",
  "name": "locarness",
  "enabled": true,
  "connection": {
    "type": "stdio",
    "command": "uv",
    "args": ["run", "--quiet", "--project", "/path/to/Locarness", "locarness-slice-mcp"],
    "env": {}
  }
}
```

### 2. Claude Code
```bash
claude mcp add locarness -- uv run --quiet --project /path/to/Locarness locarness-slice-mcp
```

### 3. Codex / Cursor / LM Studio (`mcp.json`)
```json
{
  "mcpServers": {
    "locarness": {
      "command": "uv",
      "args": ["run", "--quiet", "--project", "/path/to/Locarness", "locarness-slice-mcp"]
    }
  }
}
```

---

## Optional Single-GPU Swap Config (`~/.config/locarness/slice.toml` or `.locarness/config.toml`)

Only needed when your planner **and** coder share one local GPU (e.g. Bionic with `Qwen4-35B-A3B` at 128k + `Qwen3.8-27B` at 16k on a 16 GB card). Cloud clients (Claude Code / Codex) can omit `[planner]` completely.

```toml
[planner]
load_args = ["load", "<your-planner-model-key>", "-c", "131072", "--parallel", "1", "--gpu", "0.60", "--identifier", "planner", "-y"]

[coder]
name = "qwen3.8-27b"
model_key = "qwen3.8-27b@q3_k_xl"
model_id = "locarness"
profile = "fast-16k"        # or "wide-32k"
# context_tokens = 32768    # optional explicit override (also updates inspect_task's slice_size_hint)
escalation = "same"
load_args = ["load", "qwen3.8-27b@q3_k_xl", "-c", "16384", "--parallel", "1", "--gpu", "max", "--identifier", "locarness", "-y"]
```

## Notes & Known LM Studio Bionic Catches

A battle-tested 100% local single-GPU setup (e.g., 16 GB VRAM running a 128K MoE planner in Bionic + a 16K dense coder in Locarness):

1. **`"env": {}` is mandatory in `ng-mcp.json`:** Bionic silently ignores or fails to start stdio MCP servers if `"env": {}` is missing inside `"connection"`.
2. **Always pass `--quiet` to `uv run`:** Without `--quiet`, `uv` can print status lines to `stdout` and break the stdio JSON-RPC MCP handshake.
3. **Bionic 60-second timeout & "Model Unavailable" during GPU swap:** Always run slices one at a time (`run_slices(plan_id, slice_num=1)`, then `slice_num=2`, …). While Locarness unloads your planner to free VRAM for the coder, **Bionic will temporarily show the planner as "Unavailable"** (and may time out after 60s). **Do not close or reset the chat** — Locarness finishes the slice in the background, automatically reloads your planner, and sends a `notify-send` desktop popup. Once LM Studio shows **`Ready`** again, just tell Bionic `"The coder is done, continue"` and it picks up right where it stopped!
4. **Copy exact `model_key` strings from `lms ls`:** Use the exact key shown by `lms ls` (not the UI display name) in `~/.config/locarness/slice.toml`. Locarness automatically runs `lms unload --all` and waits until `lms ps --json` confirms VRAM is free before loading the coder (preventing OOM race conditions).
5. **Same model for planner & coder?** Omit `[planner]` in `slice.toml` — Locarness is stateless (fresh prompt every step), so it reuses your already-loaded model with zero unload/reload delay.
6. **Structured failure diagnosis & git safety:** When a slice does not reach `accepted`, `run_slices` rolls back the workspace and returns a `diagnosis` object (`regression`, `harness_error`, `stalled_on_assertion`, `budget_exhausted`, or `blocked_other`) with evidence and a hint. Always start on a clean feature branch (`git checkout -b locarness/my-feature`) before running a wave.
