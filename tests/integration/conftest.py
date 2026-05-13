"""Integration-test fixtures.

These tests run against a live Postgres+PostGIS instance. By default
the URL points at the compose `db` service; override with
`DATABASE_URL` if running outside compose.

If no DB is reachable, the whole integration module is skipped — so
`pytest tests/` from a laptop without Docker still works for unit
tests.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

DEFAULT_URL = "postgresql+psycopg://phasezero:phasezero@db:5432/phasezero"


def _resolved_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_URL)


def _can_connect(url: str) -> bool:
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


# Skip the entire integration module if no DB is reachable. Cheaper than
# decorating every test, and gives a single clear reason in the pytest
# output.
if not _can_connect(_resolved_url()):
    pytest.skip(
        f"integration db not reachable at {_resolved_url()}",
        allow_module_level=True,
    )


@pytest.fixture(scope="session")
def db_url() -> str:
    return _resolved_url()


@pytest.fixture(scope="session")
def _migrated(db_url: str) -> str:
    """Apply alembic head once per session. Idempotent."""
    from alembic import command
    from alembic.config import Config

    here = Path(__file__).resolve()
    ini_path = next(
        (p / "alembic.ini" for p in here.parents if (p / "alembic.ini").is_file()),
        None,
    )
    if ini_path is None:
        pytest.fail("alembic.ini not found above tests/integration/")

    cfg = Config(str(ini_path))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    return db_url


@pytest.fixture
def repo(_migrated: str):
    """Fresh PostgisRepository — all phase-zero tables truncated."""
    from phase_zero.storage.postgis_repo import PostgisRepository

    r = PostgisRepository(url=_migrated)
    with r.engine.begin() as conn:
        # One CASCADE truncate hits dependents too; RESTART IDENTITY
        # resets the autoincrement so ingest_runs.id and review-queue
        # IDs are predictable across tests.
        conn.execute(
            text(
                "TRUNCATE TABLE "
                "events, events_sources, narratives, event_narratives, "
                "campaigns, event_campaigns, narrative_campaigns, "
                "posture_facts, posture_fact_events, "
                "ingest_runs, dedup_review, campaign_review "
                "RESTART IDENTITY CASCADE"
            )
        )
    return r
