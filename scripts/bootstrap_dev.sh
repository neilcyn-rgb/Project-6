#!/usr/bin/env bash
# Bootstrap a local Phase Zero development environment on Linux/macOS.
# Idempotent — safe to re-run.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "[bootstrap] repo root: $REPO_ROOT"

# 1. .env
if [[ ! -f .env ]]; then
    cp .env.example .env
    echo "[bootstrap] created .env from .env.example"
else
    echo "[bootstrap] .env already exists, leaving alone"
fi

# 2. Local data dirs
for d in data/raw data/processed data/dlq data/logs data/geo data/translation data/seeds; do
    mkdir -p "$d"
done

# 3. Geo assets
if [[ -f scripts/fetch_geo_assets.py ]]; then
    echo "[bootstrap] fetching geo assets..."
    python scripts/fetch_geo_assets.py
fi

# 4. Translation models
if [[ -f scripts/fetch_translation_models.py ]]; then
    echo "[bootstrap] fetching Argos translation models (ru/zh/ko/fa)..."
    python scripts/fetch_translation_models.py
fi

cat <<'EOF'

[bootstrap] done. Next:
  docker compose up -d
  docker compose run --rm app phase-zero migrate
  docker compose run --rm app phase-zero ingest --since=2026-04-01
  Open http://localhost:8501
EOF
