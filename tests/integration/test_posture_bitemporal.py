"""Posture bitemporal SCD-2 reconciliation.

These tests pin down the storage contract:
  - A new fact for an unobserved (actor, fact_type, theater) tuple opens
    a row with `valid_to = NULL`.
  - A later fact for the same key closes the previous row (sets its
    `valid_to`) and opens a new row.
  - `current_posture_facts(as_of=t)` returns the state as of time `t`,
    not the latest state.
  - Distinct actors keep independent state.

Re-derivation must never silently mutate historical rows.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from phase_zero.core.schema import (
    ActorRef,
    GeoPrecision,
    PostureFact,
    PostureFactType,
    Theater,
)


def _utc(year: int = 2026, month: int = 5, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def _fact(
    *,
    actor: str = "USA",
    fact_type: PostureFactType = PostureFactType.FONOP_CADENCE_30D,
    theater: Theater = Theater.INDOPACOM,
    country: str | None = "TWN",
    valid_from: datetime | None = None,
) -> PostureFact:
    return PostureFact(
        actor=ActorRef(canonical_id=actor, name=actor, iso3=actor),
        fact_type=fact_type,
        theater=theater,
        country_iso3=country,
        geo_precision=GeoPrecision.COUNTRY,
        value={"window_days": 30, "increment": 1},
        valid_from=valid_from or _utc(),
        recorded_at=_utc(),
        derived_from_event_ids=[uuid4()],
        confidence=0.8,
    )


def test_new_fact_opens_a_current_row(repo) -> None:
    fact = _fact(valid_from=_utc())
    repo.record_posture_fact(fact)

    current = repo.current_posture_facts()
    assert len(current) == 1
    assert current[0].fact_id == fact.fact_id
    assert current[0].valid_to is None


def test_later_fact_closes_earlier_open_row(repo) -> None:
    t0 = _utc(2026, 4, 1)
    t1 = _utc(2026, 5, 1)
    earlier = _fact(valid_from=t0)
    later = _fact(valid_from=t1)
    repo.record_posture_fact(earlier)
    repo.record_posture_fact(later)

    current = repo.current_posture_facts()
    # Only the later fact remains open.
    open_ids = [f.fact_id for f in current]
    assert later.fact_id in open_ids
    assert earlier.fact_id not in open_ids
    assert len(current) == 1


def test_distinct_actors_keep_independent_open_rows(repo) -> None:
    usa = _fact(actor="USA", valid_from=_utc())
    chn = _fact(actor="CHN", country="CHN", valid_from=_utc())
    repo.record_posture_fact(usa)
    repo.record_posture_fact(chn)

    current = repo.current_posture_facts()
    actors = {f.actor.canonical_id for f in current}
    assert actors == {"USA", "CHN"}
    assert len(current) == 2


def test_distinct_fact_types_keep_independent_rows(repo) -> None:
    fonop = _fact(fact_type=PostureFactType.FONOP_CADENCE_30D, valid_from=_utc())
    base = _fact(fact_type=PostureFactType.BASE_ACTIVE, valid_from=_utc())
    repo.record_posture_fact(fonop)
    repo.record_posture_fact(base)

    current = repo.current_posture_facts()
    types = {f.fact_type for f in current}
    assert types == {PostureFactType.FONOP_CADENCE_30D, PostureFactType.BASE_ACTIVE}


def test_as_of_query_returns_historical_state(repo) -> None:
    t0 = _utc(2026, 4, 1)
    t1 = _utc(2026, 5, 1)
    earlier = _fact(valid_from=t0)
    later = _fact(valid_from=t1)
    repo.record_posture_fact(earlier)
    repo.record_posture_fact(later)

    # "What was true on 2026-04-15?" → only the earlier fact, still open
    # from t0's perspective.
    as_of_mid = repo.current_posture_facts(as_of=t0 + timedelta(days=14))
    historical_ids = [f.fact_id for f in as_of_mid]
    assert earlier.fact_id in historical_ids
    assert later.fact_id not in historical_ids


def test_theater_filter_scopes_results(repo) -> None:
    indo = _fact(theater=Theater.INDOPACOM, valid_from=_utc())
    eucom = _fact(theater=Theater.EUCOM, country="DEU", valid_from=_utc())
    repo.record_posture_fact(indo)
    repo.record_posture_fact(eucom)

    only_indo = repo.current_posture_facts(theaters=[Theater.INDOPACOM])
    assert {f.theater for f in only_indo} == {Theater.INDOPACOM}
