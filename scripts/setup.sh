#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Checking prerequisites..."
command -v uv >/dev/null 2>&1 || { echo "ERROR: 'uv' not found. Install from https://docs.astral.sh/uv/"; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "ERROR: 'docker' not found. Install Docker first."; exit 1; }
docker info >/dev/null 2>&1 || { echo "ERROR: Docker daemon is not running. Start Docker and re-run."; exit 1; }

echo "==> Installing Python environment (uv sync)..."
uv sync

if ! docker image inspect locarness/sandbox:1 >/dev/null 2>&1; then
  echo "==> Building Docker sandbox image (locarness/sandbox:1)..."
  docker build -f sandbox/Dockerfile -t locarness/sandbox:1 sandbox/
else
  echo "==> Docker image locarness/sandbox:1 already exists (skipping build)."
fi

echo "==> Running core sanity tests..."
uv run pytest -q tests/test_slice_mcp.py tests/test_phase2_ast_repair.py

echo ""
echo "Locarness is ready!"
echo "  - MCP server:  uv run locarness-slice-mcp"
echo "  - Quick guide: docs/GETTING_STARTED.md"
