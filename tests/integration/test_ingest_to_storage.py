"""End-to-end ingest → storage round-trip.

Drives the real `normalize()` pipeline + `PostgisRepository.upsert_event`
+ `get_event` round-trip to confirm the JSON-column serialization
doesn't lose any field, and that dedup increments corroboration as
designed.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from phase_zero.core.schema import (
    ActorAlignment,
    DimeFilElement,
    SourceTier,
    Theater,
)
from phase_zero.ingest.base import ParsedItem
from phase_zero.ingest.geocode import OfflineGazetteerGeocoder
from phase_zero.ingest.normalize import normalize
from phase_zero.ingest.translate import NoneTranslator
from phase_zero.storage.base import EventFilter


def _utc(year: int = 2026, month: int = 5, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def _fonop_item(*, published_at: datetime | None = None) -> ParsedItem:
    return ParsedItem(
        source_name="dvids",
        source_tier=SourceTier.OFFICIAL_USG,
        source_url="https://example/release/1",
        language="en",
        headline="USS Chung-Hoon transits Taiwan Strait",
        summary="Routine transit through international waters in accordance with international law.",
        raw_text="Full release text describing the transit and US 7th Fleet's position.",
        published_at=published_at or _utc(),
        place_name="Taiwan Strait",
        country_iso3=None,
        actor_primary_iso3="USA",
        actor_target_iso3s=["CHN"],
        suggested_subcategory="FONOP",
    )


def _normalize(item: ParsedItem):
    return normalize(
        item,
        translator=NoneTranslator(),
        geocoder=OfflineGazetteerGeocoder(),
        adapter_name="dvids",
        adapter_version="0.1.0",
    )


def test_event_round_trips_through_storage(repo) -> None:
    event = _normalize(_fonop_item())
    inserted = repo.upsert_event(event)
    assert inserted is True

    fetched = repo.get_event(str(event.event_id))
    assert fetched is not None
    assert fetched.event_id == event.event_id
    assert fetched.dedup_hash == event.dedup_hash
    assert fetched.event_subcategory == "FONOP"
    assert fetched.actor_primary.canonical_id == "USA"
    assert fetched.actor_alignment == ActorAlignment.US_ALLIED
    assert DimeFilElement.MILITARY in fetched.dime_fil
    assert fetched.headline == event.headline
    assert fetched.summary == event.summary
    assert fetched.raw_text == event.raw_text
    assert fetched.theater in (Theater.INDOPACOM, Theater.GLOBAL)
    # Source list survives the events_sources join.
    assert len(fetched.sources) == 1
    assert fetched.sources[0].name == "dvids"


def test_duplicate_dedup_hash_increments_corroboration(repo) -> None:
    event = _normalize(_fonop_item())
    assert repo.upsert_event(event) is True
    # Same source-shape ParsedItem produces the same dedup_hash; second
    # ingest should not insert a new row, just bump corroboration.
    second = _normalize(_fonop_item())
    assert second.dedup_hash == event.dedup_hash
    assert repo.upsert_event(second) is False

    stored = repo.find_by_dedup_hash(event.dedup_hash)
    assert stored is not None
    assert stored.corroboration_count == 2
    # And the second source appended.
    assert len(stored.sources) == 2


def test_search_by_theater_filter(repo) -> None:
    repo.upsert_event(_normalize(_fonop_item()))
    # An EUCOM-region event for contrast.
    eucom_item = ParsedItem(
        source_name="eucom_press",
        source_tier=SourceTier.OFFICIAL_USG,
        language="en",
        headline="DEFENDER 26 multinational exercise concludes",
        summary="...",
        raw_text="...",
        published_at=_utc(),
        actor_primary_iso3="DEU",
        suggested_subcategory="EXERCISE_MULTILATERAL",
    )
    repo.upsert_event(_normalize(eucom_item))

    eucom_results = repo.search_events(EventFilter(theaters=(Theater.EUCOM,)))
    # The DEU event resolves to EUCOM via the actor-country fallback.
    assert len(eucom_results) == 1
    assert eucom_results[0].theater == Theater.EUCOM

    all_results = repo.search_events(EventFilter())
    assert len(all_results) == 2


def test_search_date_window_excludes_old_events(repo) -> None:
    old = _normalize(_fonop_item(published_at=_utc(2025, 1, 1)))
    new_item = _fonop_item(published_at=_utc())
    new_item.headline = "second transit"  # change dedup hash
    new = _normalize(new_item)
    repo.upsert_event(old)
    repo.upsert_event(new)

    recent = repo.search_events(EventFilter(date_from=_utc() - timedelta(days=30)))
    headlines = {e.headline for e in recent}
    assert "second transit" in headlines
    assert old.headline not in headlines
