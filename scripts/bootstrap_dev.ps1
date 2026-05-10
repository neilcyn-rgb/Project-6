# Bootstrap a local Phase Zero development environment on Windows + PowerShell.
# Idempotent — safe to re-run.
#
# Steps:
#   1. Copy .env.example to .env if missing.
#   2. Create local data directories (raw/processed/dlq/logs).
#   3. Fetch vendored geo assets (Natural Earth + GeoNames + AOR polygons).
#   4. Fetch vendored Argos translation models for ru/zh/ko/fa.
#   5. Print next steps.
#
# Run with:  pwsh scripts/bootstrap_dev.ps1

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "[bootstrap] repo root: $RepoRoot"

# 1. .env from .env.example
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[bootstrap] created .env from .env.example"
} else {
    Write-Host "[bootstrap] .env already exists, leaving alone"
}

# 2. Local data dirs
$DataDirs = @(
    "data/raw",
    "data/processed",
    "data/dlq",
    "data/logs",
    "data/geo",
    "data/translation",
    "data/seeds"
)
foreach ($d in $DataDirs) {
    if (-not (Test-Path $d)) {
        New-Item -ItemType Directory -Path $d -Force | Out-Null
        Write-Host "[bootstrap] created $d"
    }
}

# 3. Fetch geo assets
if (Test-Path "scripts/fetch_geo_assets.py") {
    Write-Host "[bootstrap] fetching geo assets..."
    python scripts/fetch_geo_assets.py
} else {
    Write-Host "[bootstrap] fetch_geo_assets.py not found, skipping"
}

# 4. Fetch translation models
if (Test-Path "scripts/fetch_translation_models.py") {
    Write-Host "[bootstrap] fetching Argos translation models (ru/zh/ko/fa)..."
    python scripts/fetch_translation_models.py
} else {
    Write-Host "[bootstrap] fetch_translation_models.py not found, skipping"
}

Write-Host ""
Write-Host "[bootstrap] done. Next:"
Write-Host "  docker compose up -d"
Write-Host "  docker compose run --rm app phase-zero migrate"
Write-Host "  docker compose run --rm app phase-zero ingest --since=2026-04-01"
Write-Host "  Open http://localhost:8501"
