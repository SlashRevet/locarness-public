# Locarness Extensions Guide (Item #11 & Item #27)

Locarness keeps its core loop strictly **language-agnostic, deterministic, and shell-free** (`PRIN-2`).
When a project or benchmark needs extra capabilities — such as parameterized terminal commands, custom linters, domain inspection tools, or ecosystem-specific checks — attach them through the **opt-in Extension Layer** (`locarness/extensions.py`) without editing core code.

> **Zero-overhead default:** If you do not pass `--extensions` or `--commands`, **zero extensions are loaded** and prompts are byte-identical to core Locarness.

---

## 1. Using Extensions

### Built-in Add-On: Parameterized Command Templates (`cmd_templates`)

Create `.locarness/commands.toml` in your project (or pass any TOML file via `--commands <path>`):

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
description = "Run a single pytest file with an optional -k expression"
template = "pytest -q {test_path} -k {expr}"
timeout = 30
max_output = 3000
[command.args]
test_path = "path"
expr = "ident"

[[command]]
name = "git_log_file"
description = "Show recent commits touching one workspace file"
template = "git log -n {count} --oneline -- {target}"
timeout = 10
max_output = 1500
[command.args]
count = "int"
target = "path"
```

Run `lc headless` or `bench.run` with `--commands`:

```bash
# Headless task run (auto-enables `cmd_templates`)
lc headless --prompt @task.md --accept "pytest -q" --commands .locarness/commands.toml

# Benchmark suite run
uv run python -m bench.run --model <model> --label my-run --set probe --commands .locarness/commands.toml
```

#### Supported Slot Types (`[command.args]`)

| Slot Type | JSON Schema Type | Validation & Safety Rule |
|---|---|---|
| `path` | `"string"` | Must stay inside workspace (rejects `..`, leading `/`, `~`, and shell metacharacters); always `shlex.quote`d |
| `ident` | `"string"` | Matches `^[A-Za-z0-9_.:/-]{1,120}$` (no spaces, semicolons, pipes, `$()`, or backticks); always `shlex.quote`d |
| `int` | `"integer"` | Strict integer (rejects booleans and strings) |
| `enum:a\|b\|c` | `"string"` | Exact match against the pipe-separated allowlist; always `shlex.quote`d |
| `text` | `"string"` | Single-line, `<= 160` chars, no `\n`/`\r`/`\0`; always `shlex.quote`d |

Every `{slot}` in `template` must match `[command.args]` 1-to-1, and template names cannot shadow core actions (`read_file`, `write_file`, `replace`, `run_tests`, `done`, etc.). Commands always execute inside `run_in_sandbox` (Docker or `--local-exec`) with bounded `timeout` (`1..300s`) and `max_output` (`200..20000` chars).

### Loading Custom Extensions (`--extensions`)

`--extensions` accepts a comma-separated list of specs resolved in this order:

1. **Built-in add-on name:** e.g. `cmd_templates`
2. **Installed Python entry point:** packages registering `locarness.extensions` in `pyproject.toml`
3. **Dotted `module.path:factory`:** e.g. `my_tools.locarness_ext:make_hook`
4. **Explicit `.py` file path:** absolute path, workspace-relative path, or `<name>` inside `.locarness/plugins/<name>.py`

```bash
# Load a workspace plugin at .locarness/plugins/ruff_gate.py alongside cmd_templates
lc headless --prompt @task.md --accept "pytest -q" --extensions ruff_gate --commands .locarness/commands.toml
```

> **Security note:** Locarness **never** auto-executes `.py` files sitting in a repository. A workspace plugin only runs when explicitly named in `--extensions` / `RunConfig.extensions`.

---

## 2. Creating Your Own Extension

Every extension returns a `locarness.hooks.Hook` subclass via `make_hook(ctx, cfg)` (or registers itself via `register_extension(registry)`).

### Available `Hook` Moments

Implement only the methods you need — every moment is a no-op by default:

| Method | Purpose |
|---|---|
| `actions() -> list[Action]` | Add schema-constrained JSON actions (`"string"`, `"integer"`, `"boolean"` args) |
| `rules() -> str` | Append short, frozen system-prompt rule line(s) |
| `write_roots() / show_roots()` | Add extra writable or read-only shown folders |
| `before_steps() -> str` | Inject one compact notice before Step 1 (new runs only) |
| `before_action(name, path) -> str \| None` | Return a refusal string to block an action, or `None` to allow |
| `execute(name, args) -> str \| None` | Handle your extension's own actions; return `None` for actions you don't own |
| `checks(action) -> list[Check]` | Run extra checks before or after `run_tests` / `done` |
| `after_accept(files) -> str \| None` | Veto `done` after acceptance passes (return message), or `None` to accept |
| `tail() -> str` | Optional short dynamic footer at the end of each step prompt |
| `on_resume(steps)` | Rebuild internal state after a run restart |
| `report() -> dict` | Add structured counters to the run summary (`SUM-1`) |

### Example 1: Workspace Plugin (`.locarness/plugins/ruff_gate.py`)

Adds a pre-acceptance `ruff check` gate without touching Locarness core:

```python
from locarness.hooks import Check, Hook, HookContext


class RuffGateHook(Hook):
    name = "ruff_gate"

    def checks(self, action: str) -> list[Check]:
        if action == "done":
            return [Check(label="ruff", cmd="ruff check .", before=True)]
        return []


def make_hook(ctx: HookContext, cfg) -> Hook:
    return RuffGateHook()
```

Enable it with:

```bash
lc headless --prompt @task.md --accept "pytest -q" --extensions ruff_gate
```

### Example 2: Custom Action Plugin (`.locarness/plugins/schema_info.py`)

Exposes a read-only inspection action constrained by JSON schema:

```python
from locarness.actions import Action
from locarness.hooks import Hook, HookContext
from locarness.sandbox import clip


class SchemaInfoHook(Hook):
    name = "schema_info"

    def __init__(self, ctx: HookContext):
        self.ctx = ctx
        self.calls = 0

    def actions(self) -> list[Action]:
        return [
            Action(
                "show_tables",
                "List SQL table names defined in a workspace schema file",
                {"path": "string"},
            )
        ]

    def execute(self, name: str, args: dict) -> str | None:
        if name != "show_tables":
            return None
        target = (self.ctx.ws / args["path"]).resolve()
        if not target.is_relative_to(self.ctx.ws.resolve()) or not target.is_file():
            return f"invalid schema file: {args['path']}"
        self.calls += 1
        lines = [ln.strip() for ln in target.read_text(encoding="utf-8").splitlines() if "CREATE TABLE" in ln.upper()]
        return clip("\n".join(lines) or "(no tables found)", 1500)

    def report(self) -> dict:
        return {"calls": self.calls}


def make_hook(ctx: HookContext, cfg) -> Hook:
    return SchemaInfoHook(ctx)
```

### Example 3: Packaging as an Installable Python Extension

In your extension package's `pyproject.toml`:

```toml
[project.entry-points."locarness.extensions"]
my_toolchain = "my_pkg.locarness_plugin:make_hook"
```

Once installed (`pip install` / `uv pip install`), any Locarness run can enable it simply with `--extensions my_toolchain`.

---

## 3. Design Checklist for Clean Extensions

1. **Always bound output:** Clip tool output (`locarness.sandbox.clip`) to a few thousand chars so small-context models never get flooded.
2. **Validate every path & argument:** Resolve paths against `ctx.ws.resolve()` and verify `is_relative_to`; never interpolate unquoted strings into shell commands.
3. **Use `run_in_sandbox` for subprocesses:** Pass `**cfg.sandbox` so your extension respects Docker isolation and `--local-exec` automatically.
4. **Stay zero-overhead when off:** Never mutate global state at import time beyond optional `REGISTRY` registration.
5. **Keep actions crisp for small models:** Prefer 1–4 well-named, narrow actions with typed slots over one generic "do anything" tool.
