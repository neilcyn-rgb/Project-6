# Storage Migrations

**v0.1 status: Alembic deferred.** The CLI command `phase-zero migrate`
currently invokes `Repository.create_all()`, which uses
SQLAlchemy `MetaData.create_all()` to build the schema directly. This
is fine for greenfield deploys but does not handle live schema
evolution.

**v0.2 will switch to Alembic.** The single initial migration will be
auto-generated from the `tables.py` metadata, and subsequent changes
will be tracked as proper revisions. See PLAN.md §v0.2 for the plan
item.

Why deferred: schema is still in motion during v0.1 and Alembic
auto-generation against PostGIS columns has gotchas (geometry types
need explicit handling). Pinning the schema first, then capturing the
"first stable" migration as `0001_initial.py`, is cheaper than
re-baselining as the schema iterates.

## When you change the schema in v0.1

1. Edit `src/phase_zero/storage/tables.py`.
2. Drop and recreate the dev database:
   ```
   docker compose down -v   # nukes the volume
   docker compose up -d
   docker compose run --rm app phase-zero migrate
   ```
3. Re-ingest seed data.

This is acceptable because we have no production data to preserve in
v0.1. Once the schema stabilizes, switch to Alembic.
