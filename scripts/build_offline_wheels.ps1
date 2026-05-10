# Build an air-gap-friendly wheel bundle.
#
# Downloads all pinned dependencies as wheels into ./wheels/, including
# transitive deps. The Dockerfile picks these up when built with
#   --build-arg OFFLINE_WHEELS=1
#
# Run on a connected box, then ship the wheels/ directory along with the
# repo to the target environment.
#
# Usage:
#   pwsh scripts/build_offline_wheels.ps1

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$WheelDir = Join-Path $RepoRoot "wheels"
if (Test-Path $WheelDir) {
    Write-Host "[wheels] cleaning existing $WheelDir"
    Remove-Item -Recurse -Force $WheelDir
}
New-Item -ItemType Directory -Path $WheelDir | Out-Null

Write-Host "[wheels] downloading wheels for all pinned dependencies into $WheelDir"
pip download `
    --dest $WheelDir `
    --platform manylinux2014_x86_64 `
    --python-version 3.11 `
    --only-binary=:all: `
    .

Write-Host "[wheels] done. To build the offline image:"
Write-Host "  docker build --build-arg OFFLINE_WHEELS=1 -t phase_zero:offline ."
