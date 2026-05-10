"""DVIDS API adapter.

DVIDS publishes US military news/imagery via a public API at
api.dvidshub.net (free key required). For v0.1 we pull `news` only;
imagery and video are scaffolded for v0.4+.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

import httpx
import structlog

from phase_zero.core.schema import SourceTier
from phase_zero.core.time import now_utc, parse as parse_dt
from phase_zero.ingest.base import ParsedItem, RawPayload
from phase_zero.ingest.registry import SourceConfig

log = structlog.get_logger(__name__)


@dataclass
class DvidsAdapter:
    name: str = "dvids"
    tier: SourceTier = SourceTier.OFFICIAL_USG
    language: str = "en"
    base_url: str = "https://api.dvidshub.net"
    adapter_version: str = "0.1.0"
    default_enabled: bool = True
    requires_secret: bool = True

    def _api_key(self) -> str | None:
        return os.environ.get("DVIDS_API_KEY") or None

    def fetch(self, since: datetime | None) -> Iterable[RawPayload]:
        api_key = self._api_key()
        if not api_key:
            log.warning("dvids.no_api_key")
            return []

        url = f"{self.base_url}/search"
        params = {
            "api_key": api_key,
            "type": "news",
            "max_results": 50,
            "sort": "publishdate",
        }
        if since:
            params["from_date"] = since.strftime("%Y-%m-%d")

        try:
            with httpx.Client(timeout=60) as client:
                r = client.get(url, params=params)
                r.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            log.error("dvids.fetch_failed", error=str(exc))
            return []

        yield RawPayload(
            key=f"dvids:{params.get('from_date', 'all')}",
            url=str(r.url),
            fetched_at=now_utc(),
            content=r.content,
            content_type=r.headers.get("content-type"),
        )

    def parse(self, raw: RawPayload) -> Iterable[ParsedItem]:
        import json
        try:
            data = json.loads(raw.content.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"dvids.parse: invalid json: {exc}") from exc

        for entry in data.get("results", []) or []:
            published = None
            for key in ("publishdate", "datepublished", "date"):
                v = entry.get(key)
                if v:
                    try:
                        published = parse_dt(str(v))
                        break
                    except Exception:  # noqa: BLE001
                        pass

            unit = entry.get("unit_name") or entry.get("branch") or "USA"
            country = entry.get("country") or "USA"
            place = entry.get("location") or entry.get("city")

            yield ParsedItem(
                source_name=self.name,
                source_tier=self.tier,
                source_url=entry.get("url"),
                language="en",
                headline=entry.get("title", "")[:300],
                summary=(entry.get("description") or entry.get("body", ""))[:1500],
                raw_text=entry.get("body", "") or entry.get("description", ""),
                published_at=published,
                place_name=place,
                country_iso3=country if len(country) == 3 else "USA",
                actor_primary_iso3="USA",
                raw_metadata={"unit": unit, "branch": entry.get("branch")},
            )

    def normalize(self, item: ParsedItem):
        from phase_zero.ingest.normalize import normalize as _normalize
        from phase_zero.ingest.translate import build_translator
        from phase_zero.ingest.geocode import build_geocoder
        return _normalize(
            item,
            translator=build_translator(),
            geocoder=build_geocoder(),
            adapter_name=self.name,
            adapter_version=self.adapter_version,
        )


def build(source: SourceConfig) -> DvidsAdapter:
    return DvidsAdapter(
        name=source.name,
        tier=source.tier,
        base_url=source.options.get("base_url", "https://api.dvidshub.net"),
    )
