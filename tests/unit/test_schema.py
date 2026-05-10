from datetime import datetime, timezone

from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.schema import (
    ActorAlignment,
    ActorRef,
    GeoPrecision,
    IndicatorEvent,
    Narrative,
    NarrativeSourceStatus,
    SCHEMA_VERSION,
    SourceRef,
    SourceTier,
    Theater,
    TimePrecision,
)
from phase_zero.core.taxonomy import EventCategory


def _utc(year: int = 2026, month: int = 5, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def _fixture_event() -> IndicatorEvent:
    actor = ActorRef(canonical_id="USA", name="United States", iso3="USA")
    src = SourceRef(
        name="dvids",
        url="https://example",
        tier=SourceTier.OFFICIAL_USG,
        retrieved_at=_utc(),
    )
    return IndicatorEvent(
        dedup_hash="x" * 64,
        adapter="dvids",
        adapter_version="0.1.0",
        ingested_at=_utc(),
        event_category=EventCategory.POSTURE,
        event_subcategory="FONOP",
        dime_fil={DimeFilElement.MILITARY, DimeFilElement.INFORMATION},
        actor_primary=actor,
        actor_alignment=ActorAlignment.US_ALLIED,
        theater=Theater.INDOPACOM,
        country_iso3="TWN",
        lat=24.4,
        lon=120.6,
        geo_precision=GeoPrecision.CITY,
        is_maritime=True,
        datetime_event=_utc(2026, 5, 1),
        datetime_event_precision=TimePrecision.DAY,
        datetime_observed=_utc(2026, 5, 2),
        sources=[src],
        source_tier=SourceTier.OFFICIAL_USG,
        headline="USS test transit",
        summary="The USS Test conducted a routine transit through the Taiwan Strait.",
        raw_text="...",
    )


def test_event_constructs_with_required_fields() -> None:
    e = _fixture_event()
    assert e.schema_version == SCHEMA_VERSION
    assert e.event_category == EventCategory.POSTURE
    assert e.event_subcategory == "FONOP"
    assert DimeFilElement.MILITARY in e.dime_fil
    assert e.theater == Theater.INDOPACOM


def test_event_round_trips_through_model_dump() -> None:
    e = _fixture_event()
    dumped = e.model_dump(mode="json")
    re = IndicatorEvent.model_validate(dumped)
    assert re.event_id == e.event_id
    assert re.dime_fil == e.dime_fil
    assert re.theater == Theater.INDOPACOM


def test_narrative_seed_status() -> None:
    n = Narrative(
        narrative_id="n-x",
        name="Test",
        description="...",
        source_status=NarrativeSourceStatus.SEED,
    )
    assert n.source_status == NarrativeSourceStatus.SEED
