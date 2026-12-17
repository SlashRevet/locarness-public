$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

Write-Host "==> Checking prerequisites..."
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "ERROR: 'uv' not found. Install from https://docs.astral.sh/uv/"
    exit 1
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "ERROR: 'docker' not found. Install Docker Desktop first."
    exit 1
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "ERROR: Docker daemon is not running. Start Docker Desktop and re-run."
    exit 1
}

Write-Host "==> Installing Python environment (uv sync)..."
uv sync

docker image inspect locarness/sandbox:1 *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "==> Building Docker sandbox image (locarness/sandbox:1)..."
    docker build -f sandbox/Dockerfile -t locarness/sandbox:1 sandbox/
} else {
    Write-Host "==> Docker image locarness/sandbox:1 already exists (skipping build)."
}

Write-Host "==> Running core sanity tests..."
uv run pytest -q tests/test_slice_mcp.py tests/test_phase2_ast_repair.py

Write-Host ""
Write-Host "Locarness is ready!"
Write-Host "  - MCP server:  uv run locarness-slice-mcp"
Write-Host "  - Quick guide: docs/GETTING_STARTED.md"
