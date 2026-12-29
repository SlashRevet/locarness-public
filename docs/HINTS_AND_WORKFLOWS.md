# Workflows, Runner Boundaries & External Hints

This guide documents how Locarness's three execution runners differ by design, the real-world catches that shaped their defaults, and how to add custom hints via `.locarness/hints.toml` or `--hints <file>`.

---

## 1. Runner Feature Matrix (By Design)

Locarness intentionally separates **autonomous one-shot runs** (`lc headless`) from **planner-orchestrated MCP runs** (`lc slice`) and **reproducible benchmark runs** (`bench.run`):

| Capability | `lc headless` | `lc slice` (MCP) | `bench.run` | Why |
|---|---|---|---|---|
| **Auto-split on failure** (with clean workspace restore) | On (`--no-auto-split`) | Off | On (`--no-auto-split`) | `lc slice` is already sliced by an outer planner; inner autosplit would conflict with the planner's `slice_plan`. |
| **Pre-flight / incremental split (`--split-first`)** | Conservative auto + `--split-first` | Outer planner | Opt-in `--split-first` | Never blindly splits on directory `write_roots=["."]`, which would force-split 1-file bugfixes in large repos. |
| **Fresh restarts + Dead-Ends Ledger** | Default `1` (`--restarts N`) | Off | Default `1` (`--restarts N`) | Headless runs autonomously; MCP returns `diagnosis` to the outer planner so it decides whether to retry or re-slice. |
| **Phase 2 `F-###` AST-scoped repair + Self-Rescue** | Default on (`--no-repair`) | Default on (`post_slice_phase2`) | Opt-in (`--repair`) | Recovers failing runs automatically using runtime crash locals and failure-first context. |
| **Post-pass `edge_audit`** | Opt-in (`--edge-audit`) | Off | Under `--repair` | Avoids extra LLM calls & slow test re-runs on passing CI tasks or intermediate MCP slices. |
| **External hints (`.locarness/hints.toml` / `--hints`)** | Auto + `--hints` | Auto (`.locarness/hints.toml`) | Auto + `--hints` | Zero effect unless a hints file is present. |

---

## 2. Key Catches & Lessons Learned

1. **Always restore a clean workspace before `autosplit`:** Starting sub-slice `1/N` on top of `P-001`'s half-broken edits forces sub-slice 1 to debug broken state instead of building cleanly.
2. **Never add LLM-guessed `grep` gates in front of a real test suite on the final sub-slice:** If the goal mentions a deferred feature (*"only matters later, for `Sheet.copy`"*), the splitter may list `copy` as a symbol; the final pass's real test suite (`unittest`/`pytest`/`cargo test`) is the ground-truth gate.
3. **Just-in-time deterministic post-edit hints beat upfront prompt bloat:** Small local models (9B–27B) lose accuracy when overloaded with upfront instructions, but recover immediately from targeted post-edit AST warnings:
   - `EDIT-VARARG-SIG` — leading parameter drift on `*args` functions
   - `EDIT-DROPPED-CODE` — accidentally dropped top-level defs or `isinstance` branches
   - `EDIT-ANCHORED-REGEX` — `$`-anchored `re.compile(...)` used with 2-arg `.match(src, pos)`
   - `EDIT-RETURN-ARITY` — changing a public function's returned tuple arity while callers unpack it

---

## 3. External Hints (`.locarness/hints.toml` & `--hints`)

You can extend Locarness with project-specific static rules (`[[rule]]`) or task-level pitfall guidance (`[[task_hint]]`) without touching Locarness's Python code.

### Example `.locarness/hints.toml`

```toml
# Static post-edit regex checks (only fire when newly introduced by an edit)
[[rule]]
id = "NO-EVAL"
glob = "*.py"
pattern = "\\beval\\("
message = "Do not call eval() directly; parse expressions safely."

[[rule]]
id = "NO-RAW-SQL"
glob = "src/*.py"
requires = "execute("
pattern = "execute\\(f[\"']"
message = "Use parameterized SQL queries instead of f-strings inside execute()."

# Concise pitfall hints injected into the task prompt
[[task_hint]]
text = "Keep public helper return tuples backwards-compatible; add a new helper instead of changing tuple length."

[[task_hint]]
text = "When updating an AST node type, check every isinstance() dispatcher across parser, evaluator, and dependency walkers."
```

### Passing one-off hints from a chat planner (`--hints`)

Ask any chat model to write 3–5 bullet points of task pitfalls into `hints.md`, then pass it directly:

```bash
lc headless --prompt @task.md --accept "pytest -q" --hints hints.md
```

---

## 4. Capability Extensions (Item #11) & Parameterized Command Templates (Item #27)

Locarness core stays strictly language-agnostic and shell-free (`PRIN-2`). Optional capabilities attach via the **Extension Layer** (`locarness/extensions.py`) using `--extensions` (or `RunConfig.extensions`) — **zero extensions load unless explicitly opted in**:

- **Built-in add-ons:** e.g. `--extensions cmd_templates`
- **Workspace plugins:** drop `<name>.py` defining `make_hook(ctx, cfg) -> Hook` into `.locarness/plugins/` and pass `--extensions <name>`
- **Installed Python packages:** register entry points under group `locarness.extensions`, or pass `pkg.module:make_hook`

### Parameterized Command Templates (`.locarness/commands.toml` / `--commands`)

Instead of giving a local model an unconstrained `bash` tool, declare safe **slot-filling command templates**. The harness owns the binary, flags, strict slot validation (`path`, `ident`, `int`, `enum:a|b`, `text`), `shlex.quote`, sandboxed execution, timeouts, and output clipping — the model only fills the typed JSON-schema slots:

```toml
[[command]]
name = "list_dir"
description = "List files inside a workspace directory"
template = "ls -la {dir}"
timeout = 10
max_output = 2000
[command.args]
dir = "path"

[[command]]
name = "pytest_one"
description = "Run one pytest test file with a -k expression"
template = "pytest -q {test_path} -k {expr}"
timeout = 30
max_output = 3000
[command.args]
test_path = "path"
expr = "ident"

[[command]]
name = "git_log_file"
description = "Show recent commits touching one file"
template = "git log -n {count} --oneline -- {target}"
timeout = 10
max_output = 1500
[command.args]
count = "int"
target = "path"
```

Pass it directly to `lc headless` or `bench.run`:

```bash
lc headless --prompt @task.md --accept "pytest -q" --commands .locarness/commands.toml
```
