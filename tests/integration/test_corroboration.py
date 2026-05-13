"""Independent-corroboration accounting (Carley 2020).

Verifies the storage-side distinction between raw `corroboration_count`
(bumps on every duplicate ingest) and `corroboration_independent_count`
(counts distinct named sources).

The case that motivates the split: a single upstream story republished
across many platforms shouldn't inflate independent corroboration. Only
a different source name should.
"""
from __future__ import annotations

from datetime import datetime, timezone

from phase_zero.core.schema import SourceTier
from phase_zero.ingest.base import ParsedItem
from phase_zero.ingest.geocode import OfflineGazetteerGeocoder
from phase_zero.ingest.normalize import normalize
from phase_zero.ingest.translate import NoneTranslator


def _utc() -> datetime:
    return datetime(2026, 5, 1, tzinfo=timezone.utc)


def _item(source_name: str = "dvids") -> ParsedItem:
    # Headline and shape are kept constant so the dedup_hash matches.
    # The only thing that varies is the source_name.
    return ParsedItem(
        source_name=source_name,
        source_tier=SourceTier.OFFICIAL_USG,
        language="en",
        headline="USS Chung-Hoon transits Taiwan Strait",
        summary="Routine transit.",
        raw_text="Full release.",
        published_at=_utc(),
        place_name="Taiwan Strait",
        actor_primary_iso3="USA",
        actor_target_iso3s=["CHN"],
        suggested_subcategory="FONOP",
    )


def _normalize(item: ParsedItem):
    return normalize(
        item,
        translator=NoneTranslator(),
        geocoder=OfflineGazetteerGeocoder(),
        adapter_name=item.source_name,
        adapter_version="0.1.0",
    )


def test_same_source_republished_only_bumps_raw_count(repo) -> None:
    first = _normalize(_item(source_name="dvids"))
    second = _normalize(_item(source_name="dvids"))
    assert first.dedup_hash == second.dedup_hash

    repo.upsert_event(first)
    repo.upsert_event(second)

    stored = repo.find_by_dedup_hash(first.dedup_hash)
    assert stored is not None
    assert stored.corroboration_count == 2
    # Same source name twice = one independent witness.
    assert stored.corroboration_independent_count == 1


def test_distinct_sources_bump_independent_count(repo) -> None:
    dvids = _normalize(_item(source_name="dvids"))
    reuters = _normalize(_item(source_name="reuters"))
    # Headline and shape are the same → dedup_hash matches.
    assert dvids.dedup_hash == reuters.dedup_hash

    repo.upsert_event(dvids)
    repo.upsert_event(reuters)

    stored = repo.find_by_dedup_hash(dvids.dedup_hash)
    assert stored is not None
    assert stored.corroboration_count == 2
    assert stored.corroboration_independent_count == 2


def test_three_sources_two_unique(repo) -> None:
    a = _normalize(_item(source_name="dvids"))
    b = _normalize(_item(source_name="reuters"))
    c = _normalize(_item(source_name="dvids"))  # republishing again
    repo.upsert_event(a)
    repo.upsert_event(b)
    repo.upsert_event(c)

    stored = repo.find_by_dedup_hash(a.dedup_hash)
    assert stored.corroboration_count == 3
    assert stored.corroboration_independent_count == 2
