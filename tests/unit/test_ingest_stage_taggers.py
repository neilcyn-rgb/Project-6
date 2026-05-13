"""Tests for the ingest-stage tagger wrappers.

Three concerns:
  1. Delegation — wrapper output matches the underlying core function.
  2. Failure isolation — an exception in the core layer yields an empty
     result, not a raise; ingest can keep going.
  3. `tag_event` / `derive` paths operating on IndicatorEvent for the
     re-tag CLI commands.
"""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import patch

from phase_zero.core.dime_fil import DimeFilElement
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
from phase_zero.ingest import dime_fil_tag, narrative_tag, posture_derive


def _utc(year: int = 2026, month: int = 5, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def _event(
    *,
    subcategory: str = "FONOP",
    actor_iso3: str = "CHN",
    headline: str = "Beijing reiterated the one-China principle",
    summary: str = "rejected the latest Taiwan independence rhetoric and reaffirmed reunification",
) -> IndicatorEvent:
    actor = ActorRef(canonical_id=actor_iso3, name=actor_iso3, iso3=actor_iso3)
    src = SourceRef(name="test", tier=SourceTier.STATE_MEDIA, retrieved_at=_utc())
    return IndicatorEvent(
        dedup_hash="0" * 64,
        adapter="test",
        adapter_version="0.1.0",
        ingested_at=_utc(),
        event_category=EventCategory.POSTURE,
        event_subcategory=subcategory,
        dime_fil=set(),
        actor_primary=actor,
        actor_alignment=ActorAlignment.ADVERSARY,
        theater=Theater.INDOPACOM,
        country_iso3=actor_iso3,
        datetime_event=_utc(),
        datetime_event_precision=TimePrecision.DAY,
        datetime_observed=_utc(),
        sources=[src],
        source_tier=SourceTier.STATE_MEDIA,
        headline=headline,
        summary=summary,
        raw_text=headline,
        geo_precision=GeoPrecision.COUNTRY,
    )


# ─── dime_fil_tag ────────────────────────────────────────────────────────


def test_dime_fil_tag_delegates_to_assign() -> None:
    elements = dime_fil_tag.tag("FONOP", "")
    assert DimeFilElement.MILITARY in elements


def test_dime_fil_tag_failure_returns_empty_set() -> None:
    with patch("phase_zero.ingest.dime_fil_tag.assign", side_effect=RuntimeError("boom")):
        result = dime_fil_tag.tag("FONOP", "any text")
    assert result == set()


def test_dime_fil_tag_event_uses_event_fields() -> None:
    ev = _event(subcategory="FONOP")
    elements = dime_fil_tag.tag_event(ev)
    assert DimeFilElement.MILITARY in elements


# ─── narrative_tag ───────────────────────────────────────────────────────


def test_narrative_tag_links_known_phrase_with_stance() -> None:
    links = narrative_tag.tag(
        "Beijing reiterated the one-China principle and rejected Taiwan independence rhetoric",
        actor_iso3="CHN",
    )
    onechina = next((l for l in links if l.narrative_id == "n-prc-onechina"), None)
    assert onechina is not None
    assert onechina.stance.value == "ADVANCES"


def test_narrative_tag_empty_text_returns_empty() -> None:
    assert narrative_tag.tag("", "CHN") == []


def test_narrative_tag_failure_returns_empty_list() -> None:
    with patch(
        "phase_zero.ingest.narrative_tag.keyword_match", side_effect=RuntimeError("boom")
    ):
        result = narrative_tag.tag("Beijing one-China principle", "CHN")
    assert result == []


def test_narrative_tag_event_uses_actor_and_text() -> None:
    ev = _event()
    links = narrative_tag.tag_event(ev)
    onechina = next((l for l in links if l.narrative_id == "n-prc-onechina"), None)
    assert onechina is not None
    assert onechina.stance.value == "ADVANCES"


# ─── posture_derive ──────────────────────────────────────────────────────


def test_posture_derive_emits_for_fonop() -> None:
    facts = posture_derive.derive(_event(subcategory="FONOP"))
    assert len(facts) == 1
    assert facts[0].fact_type == PostureFactType.FONOP_CADENCE_30D


def test_posture_derive_failure_returns_empty_list() -> None:
    ev = _event(subcategory="FONOP")
    with patch(
        "phase_zero.ingest.posture_derive.derive_facts", side_effect=RuntimeError("boom")
    ):
        result = posture_derive.derive(ev)
    assert result == []


def test_posture_derive_silent_on_unmapped_subcategory() -> None:
    assert posture_derive.derive(_event(subcategory="STRATEGIC_MESSAGING")) == []
