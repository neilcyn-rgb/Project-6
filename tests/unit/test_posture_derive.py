from datetime import datetime, timezone

from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.posture import derive_facts
from phase_zero.core.schema import (
    ActorAlignment,
    ActorRef,
    GeoPrecision,
    IndicatorEvent,
    PostureFactType,
    SourceRef,
    SourceTier,
    Theater,
    TimePrecision,
)
from phase_zero.core.taxonomy import EventCategory


def _utc(year: int = 2026, month: int = 5, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def _event(subcategory: str) -> IndicatorEvent:
    actor = ActorRef(canonical_id="USA", name="USA", iso3="USA")
    src = SourceRef(name="dvids", tier=SourceTier.OFFICIAL_USG, retrieved_at=_utc())
    return IndicatorEvent(
        dedup_hash="0" * 64,
        adapter="dvids",
        adapter_version="0.1.0",
        ingested_at=_utc(),
        event_category=EventCategory.POSTURE,
        event_subcategory=subcategory,
        dime_fil={DimeFilElement.MILITARY},
        actor_primary=actor,
        actor_alignment=ActorAlignment.US_ALLIED,
        theater=Theater.INDOPACOM,
        country_iso3="JPN",
        datetime_event=_utc(),
        datetime_event_precision=TimePrecision.DAY,
        datetime_observed=_utc(),
        sources=[src],
        source_tier=SourceTier.OFFICIAL_USG,
        headline="Test exercise begins",
        summary="bilateral training event",
        raw_text="...",
        geo_precision=GeoPrecision.COUNTRY,
    )


def test_fonop_emits_cadence_fact() -> None:
    facts = derive_facts(_event("FONOP"))
    assert len(facts) == 1
    assert facts[0].fact_type == PostureFactType.FONOP_CADENCE_30D


def test_exercise_emits_ongoing_with_default_valid_to() -> None:
    facts = derive_facts(_event("EXERCISE_BILATERAL"))
    assert len(facts) == 1
    assert facts[0].fact_type == PostureFactType.EXERCISE_ONGOING
    assert facts[0].valid_to is not None
    assert facts[0].valid_to > facts[0].valid_from


def test_subcategory_without_posture_mapping_is_silent() -> None:
    assert derive_facts(_event("STRATEGIC_MESSAGING")) == []
