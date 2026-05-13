# Storage Migrations

Alembic owns the Postgres schema. `0001_initial.py` captures the full
v0.1 schema — every table referenced by `tables.py` plus the PostGIS
extension and the `events.geom` geometry column.

DuckDB keeps using `Repository.create_all()` (driven by `tables.py`);
Alembic against the in-process DuckDB path would add friction without
catching real production drift.

## Applying migrations

```
docker compose run --rm app phase-zero migrate
```

This routes to `alembic upgrade head` when `PHASE_ZERO_STORAGE=postgres`
(the default), and to `create_all()` when `PHASE_ZERO_STORAGE=duckdb`.

`DATABASE_URL` is read from the environment by `env.py`; the URL is
intentionally not stored in `alembic.ini`.

## Authoring a new revision

1. Edit `src/phase_zero/storage/tables.py` to reflect the new schema.
2. Generate a skeleton:
   ```
   docker compose run --rm app alembic revision -m "describe change"
   ```
3. **Hand-edit the generated file.** Autogen against PostGIS columns
   (geometry types, GiST indexes) is unreliable; treat the skeleton as
   a starting point, not the final answer. The initial migration is
   the reference style — explicit `op.execute()` for PostGIS bits,
   `op.create_*` for the rest.
4. Apply locally:
   ```
   docker compose run --rm app phase-zero migrate
   ```
5. Commit the new `versions/NNNN_*.py` alongside the `tables.py` edit.

Once a revision is in `main`, treat it as immutable history — fix
mistakes with a new revision, not a hand-edit of the old one.

## Resetting the dev database

```
docker compose down -v          # nukes the postgres volume
docker compose up -d db
docker compose run --rm app phase-zero migrate
docker compose run --rm app phase-zero bootstrap     # reloads SEED narratives + campaigns
```

This is fine for v0.1 because we have no production data to preserve.
After v0.1 ships, follow normal migration discipline (forward-only;
write a downgrade if you can, but expect to roll forward).
