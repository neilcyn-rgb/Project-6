"""Schema coverage for the BEND framework additions.

Confirms enum membership and that the new optional fields default
sensibly so existing IndicatorEvent / NarrativeLink construction code
keeps working.
"""
from __future__ import annotations

from datetime import datetime, timezone

from phase_zero.core.schema import (
    ActorRef,
    ActorType,
    BendManeuver,
    IndicatorEvent,
    NarrativeLink,
    NarrativeStance,
    SourceRef,
    SourceTier,
    Theater,
    TimePrecision,
)
from phase_zero.core.taxonomy import EventCategory


def test_bend_maneuver_enum_has_all_sixteen() -> None:
    expected = {
        # Narrative — positive
        "ENGAGE", "EXPLAIN", "EXCITE", "ENHANCE",
        # Narrative — negative
        "DISMISS", "DISTORT", "DISMAY", "DISTRACT",
        # Network — positive
        "BACK", "BUILD", "BRIDGE", "BOOST",
        # Network — negative
        "NEUTRALIZE", "NUKE", "NARROW", "NEGLECT",
    }
    assert {m.value for m in BendManeuver} == expected


def test_actor_type_enum_has_carley_types() -> None:
    expected = {
        "HUMAN", "BOT", "TROLL", "CYBORG",
        "NEWS_AGENCY", "GOVERNMENT", "CELEBRITY",
        "SUPER_FRIEND", "SUPER_SPREADER", "UNKNOWN",
    }
    assert {a.value for a in ActorType} == expected


def test_actor_ref_defaults_to_unknown_type() -> None:
    a = ActorRef(canonical_id="USA", name="USA", iso3="USA")
    assert a.actor_type == ActorType.UNKNOWN


def test_actor_ref_accepts_explicit_type() -> None:
    a = ActorRef(canonical_id="bot-007", name="Bot 7", actor_type=ActorType.BOT)
    assert a.actor_type == ActorType.BOT


def test_narrative_link_defaults_bend_to_none() -> None:
    link = NarrativeLink(narrative_id="n-test", stance=NarrativeStance.ADVANCES)
    assert link.bend_maneuver is None


def test_narrative_link_accepts_bend_maneuver() -> None:
    link = NarrativeLink(
        narrative_id="n-test",
        stance=NarrativeStance.CONTESTS,
        bend_maneuver=BendManeuver.DISTORT,
    )
    assert link.bend_maneuver == BendManeuver.DISTORT


def test_indicator_event_independent_count_defaults_to_one() -> None:
    actor = ActorRef(canonical_id="USA", name="USA", iso3="USA")
    src = SourceRef(name="x", tier=SourceTier.OFFICIAL_USG, retrieved_at=_utc())
    ev = IndicatorEvent(
        dedup_hash="0" * 64,
        adapter="x",
        adapter_version="0.1.0",
        ingested_at=_utc(),
        event_category=EventCategory.POSTURE,
        event_subcategory="FONOP",
        actor_primary=actor,
        theater=Theater.INDOPACOM,
        datetime_event=_utc(),
        datetime_event_precision=TimePrecision.DAY,
        datetime_observed=_utc(),
        sources=[src],
        source_tier=SourceTier.OFFICIAL_USG,
        headline="x",
        summary="x",
        raw_text="x",
    )
    assert ev.corroboration_count == 1
    assert ev.corroboration_independent_count == 1


def _utc() -> datetime:
    return datetime(2026, 5, 1, tzinfo=timezone.utc)
