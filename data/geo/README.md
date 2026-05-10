# Vendored Geographic Assets

This directory holds geo data that the dashboard depends on. Most of it is
fetched by `scripts/fetch_geo_assets.py` and gitignored to keep the repo
small; the AOR polygons and any hand-curated data are committed.

## Files

- `ne_110m_admin_0_countries.geojson` — Natural Earth 1:110m admin-0 country
  polygons. Public domain (Natural Earth). Fetched by `fetch_geo_assets.py`.
- `geonames_cities500.sqlite` — GeoNames cities500 dataset, normalized into a
  SQLite database with FTS5 indexing. Used by the offline gazetteer geocoder.
  CC-BY 4.0 (GeoNames). Fetched by `fetch_geo_assets.py`. **Gitignored.**
- `gcc_aor_land.geojson` — Geographic Combatant Command AOR boundaries for
  land. **Hand-composed approximation** of the Unified Command Plan (UCP)
  boundaries by mapping country ISO3 codes to AOR via
  `config/theaters.yaml`. Committed.
- `gcc_aor_maritime.geojson` — Maritime AOR boundary approximation. **Manually
  drawn** based on textual descriptions of UCP maritime boundaries. The DoD
  does not publish a clean public shapefile of UCP maritime boundaries.
  Committed with a "approximate" legend note in the UI. Reviewed and updated
  by analysts as needed.
- `maritime_features.geojson` — Curated polygons for named seas, straits, and
  bodies of water (Taiwan Strait, South China Sea, Bab el-Mandeb, etc.).
  Used to geocode events whose location is described in maritime terms only.
  Committed.
- `tiles/` — MBTiles for offline basemap rendering (used in hardened deploy
  via TileServer-GL). Optional; gitignored.

## Re-generating

```
python scripts/fetch_geo_assets.py --force
phase-zero compose-aor   # composes gcc_aor_land.geojson from theaters.yaml
```

## Honesty

UCP boundaries (especially maritime) are not officially published as a clean
public dataset. The polygons in this directory are approximations adequate for
visualization and theater filtering, **not authoritative cartography**. The UI
includes a legend note to that effect.
