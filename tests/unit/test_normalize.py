from datetime import datetime, timezone

from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.schema import (
    ActorAlignment,
    GeoPrecision,
    SourceTier,
    Theater,
)
from phase_zero.core.taxonomy import EventCategory
from phase_zero.ingest.base import ParsedItem
from phase_zero.ingest.normalize import normalize
from phase_zero.ingest.translate import NoneTranslator
from phase_zero.ingest.geocode import OfflineGazetteerGeocoder


def _utc(year: int = 2026, month: int = 5, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def _item_fonop_taiwan() -> ParsedItem:
    return ParsedItem(
        source_name="dvids",
        source_tier=SourceTier.OFFICIAL_USG,
        source_url="https://example/release/1",
        language="en",
        headline="USS Chung-Hoon transits Taiwan Strait",
        summary="Routine transit through international waters in the Taiwan Strait in accordance with international law.",
        raw_text="...",
        published_at=_utc(),
        place_name="Taiwan Strait",
        country_iso3=None,
        actor_primary_iso3="USA",
        actor_target_iso3s=["CHN"],
        suggested_subcategory="FONOP",
    )


def test_normalize_produces_valid_event() -> None:
    ev = normalize(
        _item_fonop_taiwan(),
        translator=NoneTranslator(),
        geocoder=OfflineGazetteerGeocoder(),
        adapter_name="dvids",
        adapter_version="0.1.0",
    )
    assert ev.event_subcategory == "FONOP"
    assert ev.event_category == EventCategory.POSTURE
    assert ev.actor_primary.canonical_id == "USA"
    assert ev.actor_alignment == ActorAlignment.US_ALLIED
    assert DimeFilElement.MILITARY in ev.dime_fil
    assert DimeFilElement.INFORMATION in ev.dime_fil
    # Taiwan Strait is a curated maritime feature
    assert ev.is_maritime is True
    assert ev.geo_precision == GeoPrecision.REGION


def test_normalize_resolves_theater_via_actor_country() -> None:
    item = ParsedItem(
        source_name="x", source_tier=SourceTier.OFFICIAL_USG,
        language="en", headline="Routine NATO statement",
        summary="...", raw_text="...",
        published_at=_utc(),
        actor_primary_iso3="DEU",
    )
    ev = normalize(
        item,
        translator=NoneTranslator(),
        geocoder=OfflineGazetteerGeocoder(),
        adapter_name="x",
        adapter_version="0.1.0",
    )
    # DEU → EUCOM via country_to_theater mapping
    assert ev.theater == Theater.EUCOM


def test_normalize_falls_back_to_strategic_messaging_when_uncertain() -> None:
    item = ParsedItem(
        source_name="x", source_tier=SourceTier.OFFICIAL_FOREIGN,
        language="en",
        headline="Statement reaffirms commitment",
        summary="A general policy statement was issued.",
        raw_text="...",
        published_at=_utc(),
        actor_primary_iso3="BRA",
    )
    ev = normalize(
        item,
        translator=NoneTranslator(),
        geocoder=OfflineGazetteerGeocoder(),
        adapter_name="x",
        adapter_version="0.1.0",
    )
    assert ev.event_subcategory == "STRATEGIC_MESSAGING"
    assert ev.event_category == EventCategory.DIPLOMATIC


def test_normalize_dedup_hash_is_deterministic() -> None:
    item = _item_fonop_taiwan()
    ev1 = normalize(item, translator=NoneTranslator(), geocoder=OfflineGazetteerGeocoder(),
                    adapter_name="dvids", adapter_version="0.1.0")
    ev2 = normalize(item, translator=NoneTranslator(), geocoder=OfflineGazetteerGeocoder(),
                    adapter_name="dvids", adapter_version="0.1.0")
    assert ev1.dedup_hash == ev2.dedup_hash
