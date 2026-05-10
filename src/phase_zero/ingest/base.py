"""Source-adapter contract.

Every adapter is a class with three methods:

  fetch(since)    yield RawPayload — bytes from the source, plus URL/etag
  parse(raw)      yield ParsedItem — a structured record close to the
                  source format, NOT yet normalized
  normalize(item) → IndicatorEvent — the canonical, dedup-able record

Each method runs in its own try/except in the runner; failures DLQ
their input. A `parse` failure does not lose the `fetch` raw payload,
and a `normalize` failure does not lose the parsed item.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Protocol

from phase_zero.core.schema import IndicatorEvent, SourceTier


@dataclass(frozen=True)
class RawPayload:
    """A unit of raw bytes fetched from the source.

    `key` is a stable identifier (URL, ID, etc.) used by the DLQ writer
    and to detect duplicates across runs.
    """

    key: str
    url: str | None
    fetched_at: datetime
    content: bytes
    content_type: str | None = None
    etag: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedItem:
    """Source-shaped record after parsing — typically a single article.

    The fields below are best-effort hints; missing values are normal,
    and the normalizer will fall back on heuristics.
    """

    source_name: str
    source_tier: SourceTier
    source_url: str | None = None
    language: str = "en"
    headline: str = ""
    summary: str = ""
    raw_text: str = ""
    published_at: datetime | None = None
    place_name: str | None = None
    country_iso3: str | None = None
    actor_primary_iso3: str | None = None
    actor_target_iso3s: list[str] = field(default_factory=list)
    suggested_subcategory: str | None = None  # adapter may suggest; normalize may override
    raw_metadata: dict[str, Any] = field(default_factory=dict)
    snippet_hash: str | None = None


class SourceAdapter(Protocol):
    """Three-stage fetch/parse/normalize."""

    name: str
    tier: SourceTier
    default_enabled: bool
    requires_secret: bool
    adapter_version: str

    def fetch(self, since: datetime | None) -> Iterable[RawPayload]: ...
    def parse(self, raw: RawPayload) -> Iterable[ParsedItem]: ...
    def normalize(self, item: ParsedItem) -> IndicatorEvent: ...
