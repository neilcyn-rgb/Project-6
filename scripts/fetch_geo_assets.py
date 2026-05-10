"""Fetch and vendor geographic assets for Phase Zero.

Downloads:
  - Natural Earth admin-0 countries (1:110m, public domain) → data/geo/
  - GeoNames cities500 → data/geo/geonames_cities500.sqlite (FTS-indexed)

The AOR polygons (gcc_aor_land.geojson, gcc_aor_maritime.geojson) are composed
in src/phase_zero/scripts/compose_aor.py from these inputs plus the
country→AOR mapping in config/theaters.yaml.

This script is idempotent — re-running it skips already-present assets.

Usage:
    python scripts/fetch_geo_assets.py [--force]
"""
from __future__ import annotations

import argparse
import io
import sqlite3
import sys
import zipfile
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
GEO_DIR = REPO_ROOT / "data" / "geo"

NE_COUNTRIES_URL = (
    "https://naciscdn.org/naturalearth/110m/cultural/"
    "ne_110m_admin_0_countries.zip"
)
GEONAMES_CITIES500_URL = "https://download.geonames.org/export/dump/cities500.zip"


def fetch_natural_earth(force: bool = False) -> None:
    target = GEO_DIR / "ne_110m_admin_0_countries.geojson"
    if target.exists() and not force:
        print(f"[geo] {target.name} present, skipping (use --force to refetch)")
        return

    print(f"[geo] fetching Natural Earth countries ({NE_COUNTRIES_URL})")
    with httpx.Client(follow_redirects=True, timeout=120) as client:
        r = client.get(NE_COUNTRIES_URL)
        r.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        # Natural Earth ships shapefiles; we want the .shp + .dbf + .shx + .prj.
        # Convert to geojson via fiona/shapely — but to avoid heavy deps in
        # this script, we extract the raw shapefile and let a downstream
        # compose step convert. For v0.1 we ship a pre-converted geojson
        # alongside, or convert here using shapely if available.
        zf.extractall(GEO_DIR / "_ne_extracted")

    print(f"[geo] extracted Natural Earth shapefiles to {GEO_DIR / '_ne_extracted'}")
    print("[geo] NOTE: shapefile→geojson conversion is performed by")
    print("            src/phase_zero/scripts/compose_aor.py (run after this).")


def fetch_geonames_cities500(force: bool = False) -> None:
    target = GEO_DIR / "geonames_cities500.sqlite"
    if target.exists() and not force:
        print(f"[geo] {target.name} present, skipping (use --force to refetch)")
        return

    print(f"[geo] fetching GeoNames cities500 ({GEONAMES_CITIES500_URL})")
    with httpx.Client(follow_redirects=True, timeout=300) as client:
        r = client.get(GEONAMES_CITIES500_URL)
        r.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        with zf.open("cities500.txt") as f:
            text = f.read().decode("utf-8")

    # GeoNames cities500 columns (tab-separated):
    # geonameid, name, asciiname, alternatenames, latitude, longitude,
    # feature_class, feature_code, country_code, cc2, admin1_code,
    # admin2_code, admin3_code, admin4_code, population, elevation, dem,
    # timezone, modification_date
    print(f"[geo] populating {target}")
    if target.exists():
        target.unlink()
    conn = sqlite3.connect(target)
    try:
        conn.execute(
            """
            CREATE TABLE cities (
                geonameid INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                asciiname TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                country_code TEXT NOT NULL,
                admin1_code TEXT,
                population INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            "CREATE VIRTUAL TABLE cities_fts USING fts5(name, asciiname, "
            "country_code, content='cities', content_rowid='geonameid')"
        )
        rows = []
        for line in text.splitlines():
            parts = line.split("\t")
            if len(parts) < 15:
                continue
            try:
                rows.append(
                    (
                        int(parts[0]),
                        parts[1],
                        parts[2],
                        float(parts[4]),
                        float(parts[5]),
                        parts[8],
                        parts[10] or None,
                        int(parts[14] or 0),
                    )
                )
            except (ValueError, IndexError):
                continue
        conn.executemany("INSERT INTO cities VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
        conn.execute(
            "INSERT INTO cities_fts(rowid, name, asciiname, country_code) "
            "SELECT geonameid, name, asciiname, country_code FROM cities"
        )
        conn.execute("CREATE INDEX idx_cities_country ON cities(country_code)")
        conn.commit()
    finally:
        conn.close()

    print(f"[geo] inserted {len(rows)} cities")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="redownload even if present")
    args = parser.parse_args(argv)

    GEO_DIR.mkdir(parents=True, exist_ok=True)

    fetch_natural_earth(force=args.force)
    fetch_geonames_cities500(force=args.force)

    print("[geo] done. AOR polygon composition is performed at first ingest run")
    print("           (or run `phase-zero compose-aor` once that command lands).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
