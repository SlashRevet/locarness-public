#!/usr/bin/env python3
"""Minimal MCP server that gives a local LLM a shell and file tools - inside a container.

Why self-written instead of Desktop Commander: four tools instead of ~25 (every tool
description costs context a 32k local model needs for the actual work), no telemetry,
no headless Chromium, and short enough to read in full.

Runs inside the sandbox image; LM Studio starts it via `docker run -i` (stdio).
Only /workspace is shared with the host (the folder mounted there). Everything else the
model does - installs, deletes, experiments - stays in a container thrown away
after the chat (--rm).

NEVER print to stdout here: stdout is the MCP protocol channel.
"""
import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

WS = Path("/workspace")
MAX_OUT = 8000          # characters of command output returned to the model
mcp = FastMCP("sandbox")


def _in_ws(path: str) -> Path:
    """Resolve a path relative to /workspace and refuse anything outside it."""
    p = (WS / path).resolve()
    if p != WS and WS not in p.parents:
        raise ValueError(f"{path}: only paths inside /workspace are allowed")
    return p


def _clip(text: str) -> str:
    # Keep the END of long output - errors and results are usually there.
    return text if len(text) <= MAX_OUT else f"[... {len(text) - MAX_OUT} chars cut ...]\n" + text[-MAX_OUT:]


@mcp.tool()
def run_command(command: str, timeout_seconds: int = 120) -> str:
    """Run a bash command in the sandbox (Debian, Python 3.12, Node.js, git, ripgrep).
    Working directory is /workspace, the only folder shared with the user.
    Internet access works (pip install, npm install, git clone).
    Returns the exit code plus stdout and stderr."""
    try:
        p = subprocess.run(["bash", "-lc", command], cwd=WS, capture_output=True,
                           text=True, timeout=max(1, min(timeout_seconds, 900)))
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return _clip(f"TIMEOUT after {timeout_seconds}s\n{out}")
    return _clip(f"exit code {p.returncode}\n--- stdout ---\n{p.stdout}\n--- stderr ---\n{p.stderr}")


@mcp.tool()
def read_file(path: str, start_line: int = 1, max_lines: int = 400) -> str:
    """Read a text file inside /workspace, with line numbers. Use start_line to page through long files."""
    lines = _in_ws(path).read_text(errors="replace").splitlines()
    chunk = lines[start_line - 1:start_line - 1 + max_lines]
    body = "\n".join(f"{i:5d}  {l}" for i, l in enumerate(chunk, start_line))
    rest = len(lines) - (start_line - 1 + len(chunk))
    return body + (f"\n[... {rest} more lines, continue with start_line={start_line + len(chunk)}]" if rest > 0 else "")


@mcp.tool()
def write_file(path: str, content: str) -> str:
    """Create or overwrite a text file inside /workspace (parent folders are created)."""
    p = _in_ws(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"wrote {len(content)} chars to {p}"


@mcp.tool()
def list_files(path: str = ".", max_entries: int = 200) -> str:
    """List files and folders below a folder inside /workspace (recursive, hidden folders skipped)."""
    root = _in_ws(path)
    items = sorted(q for q in root.rglob("*") if not any(part.startswith(".") for part in q.relative_to(root).parts))
    out = [f"{'d' if q.is_dir() else 'f'} {q.relative_to(WS)}" for q in items[:max_entries]]
    return "\n".join(out) + (f"\n[... {len(items) - max_entries} more]" if len(items) > max_entries else "") or "(empty)"


if __name__ == "__main__":
    mcp.run()   # stdio transport
