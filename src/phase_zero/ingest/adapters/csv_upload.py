"""CSV upload adapter.

Used by the Streamlit Upload page to ingest user-supplied event CSVs.
The CSV must have at minimum: headline, summary, actor_primary_iso3,
event_date (YYYY-MM-DD or ISO8601). Optional columns include
country_iso3, place_name, target_iso3, suggested_subcategory,
language.

Unlike RSS adapters, CSV "fetch" reads from a local file path and
does not run on a cron.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Iterable

import structlog

from phase_zero.core.schema import SourceTier
from phase_zero.core.time import now_utc, parse as parse_dt
from phase_zero.ingest.base import ParsedItem, RawPayload

log = structlog.get_logger(__name__)


REQUIRED_COLUMNS = ("headline", "actor_primary_iso3", "event_date")


@dataclass
class CsvUploadAdapter:
    name: str = "csv_upload"
    tier: SourceTier = SourceTier.USER_UPLOAD
    language: str = "en"
    file_path: str | None = None
    file_bytes: bytes | None = None
    adapter_version: str = "0.1.0"
    default_enabled: bool = False
    requires_secret: bool = False

    def fetch(self, since: datetime | None) -> Iterable[RawPayload]:
        if self.file_bytes is not None:
            content = self.file_bytes
            key = "csv_upload:bytes"
        elif self.file_path:
            content = Path(self.file_path).read_bytes()
            key = f"csv_upload:{self.file_path}"
        else:
            return []
        yield RawPayload(
            key=key,
            url=None,
            fetched_at=now_utc(),
            content=content,
            content_type="text/csv",
        )

    def parse(self, raw: RawPayload) -> Iterable[ParsedItem]:
        text = raw.content.decode("utf-8-sig")
        reader = csv.DictReader(StringIO(text))
        if not reader.fieldnames:
            raise ValueError("csv_upload: no header row")
        missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"csv_upload: missing required columns {missing}")

        for row in reader:
            try:
                event_dt = parse_dt(row["event_date"])
            except Exception as exc:
                raise ValueError(f"csv_upload: bad event_date {row.get('event_date')!r}: {exc}") from exc
            yield ParsedItem(
                source_name=self.name,
                source_tier=self.tier,
                source_url=row.get("source_url") or None,
                language=row.get("language") or "en",
                headline=row.get("headline", "").strip(),
                summary=row.get("summary", "").strip(),
                raw_text=row.get("raw_text") or row.get("summary", ""),
                published_at=event_dt,
                place_name=row.get("place_name") or None,
                country_iso3=row.get("country_iso3") or None,
                actor_primary_iso3=(row.get("actor_primary_iso3") or "").upper() or None,
                actor_target_iso3s=[row["target_iso3"].upper()] if row.get("target_iso3") else [],
                suggested_subcategory=row.get("suggested_subcategory") or None,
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


def from_bytes(data: bytes) -> CsvUploadAdapter:
    """Construct a CsvUploadAdapter from in-memory bytes (Streamlit uploader)."""
    return CsvUploadAdapter(file_bytes=data)
