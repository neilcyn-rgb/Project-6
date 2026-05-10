"""Generic RSS / Atom adapter.

Drives most foreign MoD/MFA, NATO, and wire feeds that publish standard
RSS or Atom. Adapter-specific overrides live in dedicated modules
(dvids, usni_fleet, etc.).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

import feedparser
import httpx
import structlog

from phase_zero.core.schema import SourceTier
from phase_zero.core.time import now_utc, parse as parse_dt
from phase_zero.ingest.base import ParsedItem, RawPayload
from phase_zero.ingest.registry import SourceConfig

log = structlog.get_logger(__name__)


@dataclass
class RssGenericAdapter:
    name: str
    tier: SourceTier
    language: str
    feed_url: str
    country: str | None
    adapter_version: str = "0.1.0"
    default_enabled: bool = True
    requires_secret: bool = False

    def fetch(self, since: datetime | None) -> Iterable[RawPayload]:
        log.info("rss_generic.fetch", source=self.name, url=self.feed_url)
        try:
            with httpx.Client(follow_redirects=True, timeout=30) as client:
                r = client.get(self.feed_url, headers={"User-Agent": "phase-zero/0.1"})
                r.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            log.error("rss_generic.fetch_failed", source=self.name, error=str(exc))
            return []

        yield RawPayload(
            key=self.feed_url,
            url=self.feed_url,
            fetched_at=now_utc(),
            content=r.content,
            content_type=r.headers.get("content-type"),
            etag=r.headers.get("etag"),
        )

    def parse(self, raw: RawPayload) -> Iterable[ParsedItem]:
        feed = feedparser.parse(raw.content)
        for entry in feed.entries:
            published = None
            for key in ("published", "updated", "pubDate", "dc:date"):
                value = entry.get(key)
                if value:
                    try:
                        published = parse_dt(value)
                        break
                    except Exception:  # noqa: BLE001
                        pass
            headline = entry.get("title", "").strip()
            summary = entry.get("summary", "").strip() or entry.get("description", "").strip()
            link = entry.get("link") or entry.get("id")
            yield ParsedItem(
                source_name=self.name,
                source_tier=self.tier,
                source_url=link,
                language=self.language,
                headline=headline,
                summary=summary,
                raw_text=summary or headline,
                published_at=published,
                country_iso3=self.country,
                actor_primary_iso3=self.country,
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


def build(source: SourceConfig) -> RssGenericAdapter:
    return RssGenericAdapter(
        name=source.name,
        tier=source.tier,
        language=source.language,
        feed_url=source.options["feed_url"],
        country=source.options.get("country"),
    )
