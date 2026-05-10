"""Persistent storage layer.

Two backends, one Protocol. Selection driven by `PHASE_ZERO_STORAGE`:

  postgres   — `PostgisRepository`, default for the docker-compose dev
               stack and the hardened deploy. PostGIS + JSONB.
  duckdb     — `DuckDBRepository`, single-file fallback for offline use
               and as the portability forcing function for queries.
"""
from phase_zero.storage.base import Repository, build_repository  # noqa: F401
