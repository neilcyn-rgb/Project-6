"""Geocoder Protocol and offline gazetteer implementation.

Default: `OfflineGazetteerGeocoder` queries the vendored
`data/geo/geonames_cities500.sqlite` (FTS5-indexed) plus the curated
`data/geo/maritime_features.geojson`. Air-gap clean. No outbound HTTP.

`PeliasGeocoder` is the swap-in for hardened deploys with a self-hosted
Pelias (or Nominatim-compatible) endpoint — interface defined, not
wired in v0.1.
"""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from typing import Protocol

import structlog

from phase_zero.core.config import geo_path
from phase_zero.core.schema import GeoPrecision

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class GeoResult:
    lat: float | None
    lon: float | None
    country_iso3: str | None
    admin1: str | None
    place_name: str | None
    precision: GeoPrecision
    is_maritime: bool


_NO_GEO = GeoResult(
    lat=None, lon=None, country_iso3=None, admin1=None,
    place_name=None, precision=GeoPrecision.UNKNOWN, is_maritime=False,
)


class Geocoder(Protocol):
    name: str

    def locate(
        self,
        place: str | None,
        *,
        country_iso3: str | None = None,
    ) -> GeoResult: ...


class OfflineGazetteerGeocoder:
    """Offline lookup against vendored GeoNames + maritime features."""

    name = "offline_gazetteer"

    def __init__(self) -> None:
        self._conn: sqlite3.Connection | None = None
        self._maritime: list[dict] | None = None

    def _gazetteer(self) -> sqlite3.Connection | None:
        if self._conn is not None:
            return self._conn
        path = geo_path("geonames_cities500.sqlite")
        if not path.exists():
            log.warning("geocode.gazetteer.missing", path=str(path))
            return None
        self._conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self._conn.row_factory = sqlite3.Row
        return self._conn

    def _maritime_features(self) -> list[dict]:
        if self._maritime is not None:
            return self._maritime
        path = geo_path("maritime_features.geojson")
        if not path.exists():
            self._maritime = []
            return self._maritime
        try:
            gj = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            log.warning("geocode.maritime.parse_failed", error=str(exc))
            self._maritime = []
            return self._maritime
        out = []
        for feat in gj.get("features", []):
            props = feat.get("properties", {}) or {}
            for name in [props.get("name", ""), *props.get("aliases", [])]:
                if name:
                    out.append({
                        "name": name.lower(),
                        "lat": props.get("centroid_lat"),
                        "lon": props.get("centroid_lon"),
                        "country_iso3": None,
                    })
        self._maritime = out
        return self._maritime

    def locate(
        self,
        place: str | None,
        *,
        country_iso3: str | None = None,
    ) -> GeoResult:
        if not place:
            if country_iso3:
                return GeoResult(
                    lat=None, lon=None, country_iso3=country_iso3,
                    admin1=None, place_name=None,
                    precision=GeoPrecision.COUNTRY, is_maritime=False,
                )
            return _NO_GEO

        place_norm = place.strip()
        place_lower = place_norm.lower()

        # 1. Maritime features check
        for feat in self._maritime_features():
            if feat["name"] in place_lower or place_lower in feat["name"]:
                return GeoResult(
                    lat=feat.get("lat"),
                    lon=feat.get("lon"),
                    country_iso3=country_iso3,
                    admin1=None,
                    place_name=place_norm,
                    precision=GeoPrecision.REGION,
                    is_maritime=True,
                )

        # 2. Gazetteer FTS lookup
        conn = self._gazetteer()
        if conn is not None:
            try:
                cur = conn.execute(
                    """
                    SELECT c.name, c.country_code, c.admin1_code, c.latitude, c.longitude, c.population
                    FROM cities_fts f
                    JOIN cities c ON c.geonameid = f.rowid
                    WHERE cities_fts MATCH :q
                    """ + (" AND c.country_code = :cc" if country_iso3 else "") + """
                    ORDER BY c.population DESC
                    LIMIT 1
                    """,
                    {"q": _fts_escape(place_norm), "cc": _iso3_to_iso2(country_iso3) if country_iso3 else None},
                )
                row = cur.fetchone()
                if row:
                    return GeoResult(
                        lat=row["latitude"],
                        lon=row["longitude"],
                        country_iso3=_iso2_to_iso3(row["country_code"]) or country_iso3,
                        admin1=row["admin1_code"],
                        place_name=row["name"],
                        precision=GeoPrecision.CITY,
                        is_maritime=False,
                    )
            except sqlite3.OperationalError as exc:
                log.warning("geocode.gazetteer.query_failed", error=str(exc))

        # 3. Country fallback
        if country_iso3:
            return GeoResult(
                lat=None, lon=None, country_iso3=country_iso3,
                admin1=None, place_name=place_norm,
                precision=GeoPrecision.COUNTRY, is_maritime=False,
            )

        return _NO_GEO


class PeliasGeocoder:
    """Stub. v0.1 raises; v0.2+ wires to a self-hosted Pelias endpoint."""

    name = "pelias"

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url

    def locate(
        self,
        place: str | None,
        *,
        country_iso3: str | None = None,
    ) -> GeoResult:
        raise NotImplementedError("PeliasGeocoder is not implemented in v0.1")


def build_geocoder() -> Geocoder:
    backend = os.environ.get("PHASE_ZERO_GEOCODER", "offline").lower()
    if backend == "offline":
        return OfflineGazetteerGeocoder()
    if backend == "pelias":
        return PeliasGeocoder(base_url=os.environ.get("PELIAS_URL", ""))
    raise ValueError(f"unknown PHASE_ZERO_GEOCODER={backend!r}")


def _fts_escape(s: str) -> str:
    # FTS5 MATCH expects quoted phrase or careful tokens
    return f'"{s.replace(chr(34), "")}"'


# Lightweight ISO2↔ISO3 mapping for the GeoNames country_code column.
# Only includes commonly observed countries; falls back to passthrough.
_ISO2_ISO3 = {
    "US": "USA", "GB": "GBR", "DE": "DEU", "FR": "FRA", "IT": "ITA",
    "CN": "CHN", "RU": "RUS", "JP": "JPN", "KR": "KOR", "KP": "PRK",
    "TW": "TWN", "PH": "PHL", "VN": "VNM", "AU": "AUS", "IN": "IND",
    "ID": "IDN", "MY": "MYS", "TH": "THA", "SG": "SGP", "NZ": "NZL",
    "IR": "IRN", "IQ": "IRQ", "SY": "SYR", "TR": "TUR", "IL": "ISR",
    "SA": "SAU", "AE": "ARE", "EG": "EGY", "YE": "YEM", "PK": "PAK",
    "AF": "AFG", "UA": "UKR", "PL": "POL", "BY": "BLR", "ES": "ESP",
    "PT": "PRT", "NL": "NLD", "BE": "BEL", "CH": "CHE", "SE": "SWE",
    "NO": "NOR", "FI": "FIN", "DK": "DNK", "EE": "EST", "LV": "LVA",
    "LT": "LTU", "CZ": "CZE", "SK": "SVK", "HU": "HUN", "RO": "ROU",
    "BG": "BGR", "GR": "GRC", "RS": "SRB", "HR": "HRV", "BA": "BIH",
    "MD": "MDA", "GE": "GEO", "AM": "ARM", "AZ": "AZE", "KZ": "KAZ",
    "UZ": "UZB", "KG": "KGZ", "TJ": "TJK", "TM": "TKM",
    "CA": "CAN", "MX": "MEX", "BR": "BRA", "AR": "ARG", "CL": "CHL",
    "CO": "COL", "PE": "PER", "VE": "VEN", "EC": "ECU", "BO": "BOL",
    "ZA": "ZAF", "NG": "NGA", "KE": "KEN", "ET": "ETH", "DZ": "DZA",
    "MA": "MAR", "TN": "TUN", "LY": "LBY", "SD": "SDN", "ML": "MLI",
    "BF": "BFA", "NE": "NER", "TD": "TCD", "DJ": "DJI", "SO": "SOM",
    "MZ": "MOZ", "ZW": "ZWE", "ZM": "ZMB", "AO": "AGO", "MG": "MDG",
    "TZ": "TZA", "UG": "UGA", "RW": "RWA", "GH": "GHA", "CI": "CIV",
    "SN": "SEN", "CM": "CMR", "CG": "COG", "CD": "COD", "CF": "CAF",
    "GA": "GAB", "BI": "BDI", "ER": "ERI", "LR": "LBR", "SL": "SLE",
    "GN": "GIN", "GM": "GMB", "GQ": "GNQ", "GW": "GNB", "BJ": "BEN",
    "TG": "TGO", "MR": "MRT", "MW": "MWI", "NA": "NAM", "BW": "BWA",
    "SZ": "SWZ", "LS": "LSO", "FJ": "FJI", "PG": "PNG", "SB": "SLB",
    "MM": "MMR", "LK": "LKA", "BD": "BGD", "NP": "NPL", "BT": "BTN",
    "MV": "MDV", "BN": "BRN", "LA": "LAO", "KH": "KHM", "IS": "ISL",
    "IE": "IRL", "AT": "AUT", "BG": "BGR", "MT": "MLT", "CY": "CYP",
}
_ISO3_ISO2 = {v: k for k, v in _ISO2_ISO3.items()}


def _iso2_to_iso3(code: str | None) -> str | None:
    return _ISO2_ISO3.get(code) if code else None


def _iso3_to_iso2(code: str | None) -> str | None:
    return _ISO3_ISO2.get(code) if code else None
