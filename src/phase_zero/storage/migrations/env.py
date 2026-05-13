"""Alembic environment for Phase Zero.

Reads DATABASE_URL from the environment so dev / prod / enclave all
share one code path. `target_metadata` is the same metadata that
`PostgisRepository` builds — the migration baseline is the SQLAlchemy
schema, not auto-generated divergence from it.

PostGIS is created as part of the initial migration, not here, so a
fresh DB only needs `alembic upgrade head` to be production-ready.
"""
from __future__ import annotations

import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from phase_zero.storage.tables import build_metadata


config = context.config

# Override sqlalchemy.url from the environment. We do not store the URL
# in alembic.ini.
db_url = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://phasezero:phasezero@localhost:5432/phasezero",
)
config.set_main_option("sqlalchemy.url", db_url)

# PostGIS is the only backend Alembic owns; DuckDB still uses
# `metadata.create_all()` via the repository.
target_metadata = build_metadata(with_postgis=True)


def run_migrations_offline() -> None:
    """Render SQL without a live DB connection (`alembic upgrade --sql`)."""
    context.configure(
        url=db_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
