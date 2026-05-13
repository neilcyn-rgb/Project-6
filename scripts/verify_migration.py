"""Introspect the migrated database — print tables and key indexes."""
import os

from sqlalchemy import create_engine, inspect

engine = create_engine(os.environ["DATABASE_URL"])
insp = inspect(engine)

tables = sorted(insp.get_table_names())
print("tables:", tables)
print()

for t in ("events", "posture_facts", "ingest_runs"):
    if t not in tables:
        continue
    print(f"{t} indexes:")
    for ix in insp.get_indexes(t):
        print(f"  - {ix['name']} on {ix['column_names']}")
    print()

with engine.connect() as conn:
    from sqlalchemy import text
    extensions = conn.execute(
        text("SELECT extname FROM pg_extension WHERE extname='postgis'")
    ).all()
    print("postgis extension:", "installed" if extensions else "MISSING")

    rev = conn.execute(text("SELECT version_num FROM alembic_version")).first()
    print("alembic_version:", rev[0] if rev else "MISSING")
