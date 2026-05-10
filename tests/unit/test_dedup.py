from datetime import datetime, timezone

from phase_zero.ingest.dedup import event_dedup_hash, hash_inputs
from tests.unit.test_schema import _fixture_event


def _utc(year: int = 2026, month: int = 5, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def test_event_dedup_hash_uses_event_fields() -> None:
    e = _fixture_event()
    direct = hash_inputs(
        actor_primary_id=e.actor_primary.canonical_id,
        target_id=None,
        subcategory=e.event_subcategory,
        event_date=e.datetime_event,
        lat=e.lat,
        lon=e.lon,
    )
    assert event_dedup_hash(e) == direct


def test_hash_inputs_collapses_close_points() -> None:
    a = hash_inputs(
        actor_primary_id="USA", target_id="CHN",
        subcategory="FONOP", event_date=_utc(2026, 5, 1),
        lat=24.41, lon=120.59,
    )
    b = hash_inputs(
        actor_primary_id="USA", target_id="CHN",
        subcategory="FONOP", event_date=_utc(2026, 5, 1),
        lat=24.43, lon=120.61,
    )
    assert a == b


def test_hash_inputs_different_dates_differ() -> None:
    a = hash_inputs(
        actor_primary_id="USA", target_id="CHN",
        subcategory="FONOP", event_date=_utc(2026, 5, 1),
        lat=24.4, lon=120.6,
    )
    b = hash_inputs(
        actor_primary_id="USA", target_id="CHN",
        subcategory="FONOP", event_date=_utc(2026, 5, 2),
        lat=24.4, lon=120.6,
    )
    assert a != b
