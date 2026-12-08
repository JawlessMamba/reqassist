# ReqAssist tasks for Windows PowerShell (same targets as the Makefile).
#   ./scripts/dev.ps1 help
param([Parameter(Position = 0)][string]$Target = "help")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"

function Invoke-In([string]$Dir, [scriptblock]$Block) {
    Push-Location $Dir
    try { & $Block; if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { exit $LASTEXITCODE } } finally { Pop-Location }
}

switch ($Target) {
    "install"   { Invoke-In $Backend { uv sync }; Invoke-In $Frontend { npm install } }
    "dev"       {
        "1. Fill in backend/.env and frontend/.env.local (see README.md)."
        "2. Terminal 1:  ./scripts/dev.ps1 api   -> http://localhost:8000/docs"
        "3. Terminal 2:  ./scripts/dev.ps1 web   -> http://localhost:3000"
    }
    "api"       { Invoke-In $Backend { uv run uvicorn app.main:app --reload --port 8000 } }
    "web"       { Invoke-In $Frontend { npm run dev } }
    "migrate"   { Invoke-In $Backend { uv run python -m scripts.migrate } }
    "testdb"    { Invoke-In $Root { docker compose up -d testdb } }
    "lint"      {
        Invoke-In $Backend { uv run ruff check .; uv run ruff format --check . }
        Invoke-In $Frontend { npm run lint; npm run format:check }
    }
    "typecheck" { Invoke-In $Backend { uv run mypy app }; Invoke-In $Frontend { npm run typecheck } }
    "test"      {
        Invoke-In $Root { docker compose up -d testdb }
        Invoke-In $Backend { uv run pytest -q; uv run pytest ../database/tests -q }
        Invoke-In $Frontend { npm test }
    }
    "openapi"   { Invoke-In $Frontend { npm run gen:api } }
    "eval"      { Invoke-In $Backend { uv run python -m eval.smoke_pipeline } }
    default     { "Targets: install dev api web migrate testdb lint typecheck test openapi eval" }
}
