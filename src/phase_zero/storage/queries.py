"""Named queries used by services/ and ui/ layers.

Thin wrappers around the Repository — keeping query construction here
means service code stays expressive and tests only hit one place when
filter shape changes.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from phase_zero.core.schema import IndicatorEvent, Theater
from phase_zero.core.time import now_utc
from phase_zero.storage.base import EventFilter, Repository


def recent_events_for_theater(
    repo: Repository,
    theater: Theater,
    *,
    days: int = 30,
    limit: int = 200,
) -> list[IndicatorEvent]:
    return repo.search_events(
        EventFilter(
            theaters=(theater,),
            date_from=now_utc() - timedelta(days=days),
            limit=limit,
        )
    )


def events_with_geo(
    repo: Repository,
    *,
    theater: Theater | None = None,
    days: int = 30,
    limit: int = 1000,
) -> list[IndicatorEvent]:
    return repo.search_events(
        EventFilter(
            theaters=(theater,) if theater else None,
            geo_precision_in=("POINT", "CITY", "ADMIN1"),
            date_from=now_utc() - timedelta(days=days),
            limit=limit,
        )
    )


def non_geo_events(
    repo: Repository,
    *,
    theater: Theater | None = None,
    days: int = 30,
    limit: int = 200,
) -> list[IndicatorEvent]:
    return repo.search_events(
        EventFilter(
            theaters=(theater,) if theater else None,
            geo_precision_in=("UNKNOWN", "REGION", "COUNTRY"),
            date_from=now_utc() - timedelta(days=days),
            limit=limit,
        )
    )
