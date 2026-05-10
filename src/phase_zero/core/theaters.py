"""Geographic Combatant Command (GCC) theater enum and resolution.

Two resolvers:
  - by_country(iso3): fast path via the country→theater map in
    config/theaters.yaml.
  - by_lat_lon(lat, lon): point-in-polygon against the AOR polygons
    in data/geo/gcc_aor_*.geojson, used for maritime locations and
    sub-state actors that don't resolve to an ISO3.

UCP boundary polygons are approximations (DoD does not publish a clean
public shapefile). The polygons live in `data/geo/` and are composed
during bootstrap from Natural Earth + the per-country mapping.
"""
from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from typing import TYPE_CHECKING

import yaml

from phase_zero.core.config import config_path, geo_path

if TYPE_CHECKING:
    from shapely.geometry.base import BaseGeometry


class Theater(StrEnum):
    EUCOM = "EUCOM"
    AFRICOM = "AFRICOM"
    CENTCOM = "CENTCOM"
    INDOPACOM = "INDOPACOM"
    NORTHCOM = "NORTHCOM"
    SOUTHCOM = "SOUTHCOM"
    GLOBAL = "GLOBAL"


@lru_cache(maxsize=1)
def _country_to_theater() -> dict[str, Theater]:
    cfg = yaml.safe_load(config_path("theaters.yaml").read_text(encoding="utf-8"))
    return {iso3: Theater(t) for iso3, t in cfg.get("country_to_theater", {}).items()}


def by_country(iso3: str | None) -> Theater | None:
    if not iso3:
        return None
    return _country_to_theater().get(iso3.upper())


@lru_cache(maxsize=1)
def _polygons() -> list[tuple[Theater, "BaseGeometry"]]:
    import json

    from shapely.geometry import shape

    polys: list[tuple[Theater, BaseGeometry]] = []
    for fname in ("gcc_aor_land.geojson", "gcc_aor_maritime.geojson"):
        p = geo_path(fname)
        if not p.exists():
            continue
        gj = json.loads(p.read_text(encoding="utf-8"))
        for feat in gj.get("features", []):
            props = feat.get("properties", {}) or {}
            theater_str = props.get("theater") or props.get("AOR")
            if not theater_str:
                continue
            try:
                t = Theater(theater_str)
            except ValueError:
                continue
            polys.append((t, shape(feat["geometry"])))
    return polys


def by_lat_lon(lat: float, lon: float) -> Theater | None:
    """Point-in-polygon against AOR polygons. Returns None if no match."""
    if not _polygons():
        return None
    from shapely.geometry import Point

    pt = Point(lon, lat)
    for t, poly in _polygons():
        if poly.contains(pt):
            return t
    return None


def resolve(
    iso3: str | None = None, lat: float | None = None, lon: float | None = None
) -> Theater:
    """Best-effort theater resolution; falls back to GLOBAL."""
    t = by_country(iso3) if iso3 else None
    if t:
        return t
    if lat is not None and lon is not None:
        t2 = by_lat_lon(lat, lon)
        if t2:
            return t2
    return Theater.GLOBAL
