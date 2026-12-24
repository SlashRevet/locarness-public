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
$ErrorActionPreference = "Continue"
docker info *> $null
$dockerOk = $LASTEXITCODE
$ErrorActionPreference = "Stop"
if ($dockerOk -ne 0) {
    Write-Error "ERROR: Docker daemon is not running. Start Docker Desktop and re-run."
    exit 1
}

Write-Host "==> Installing Python environment (uv sync --python 3.12)..."
uv sync --python 3.12

$ErrorActionPreference = "Continue"
docker image inspect locarness/sandbox:1 *> $null
$imgOk = $LASTEXITCODE
$ErrorActionPreference = "Stop"
if ($imgOk -ne 0) {
    Write-Host "==> Building Docker sandbox image (locarness/sandbox:1)..."
    docker build -f sandbox/Dockerfile -t locarness/sandbox:1 sandbox/
} else {
    Write-Host "==> Docker image locarness/sandbox:1 already exists (skipping build)."
}

Write-Host "==> Running core sanity tests..."
uv run --python 3.12 pytest -q tests/test_slice_mcp.py tests/test_phase2_ast_repair.py

Write-Host ""
Write-Host "Locarness is ready!"
Write-Host "  - MCP server:  uv run locarness-slice-mcp"
Write-Host "  - Quick guide: docs/GETTING_STARTED.md"
