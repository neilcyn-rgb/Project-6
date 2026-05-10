"""Event search and aggregation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable

from phase_zero.core.schema import IndicatorEvent, Theater
from phase_zero.core.time import now_utc
from phase_zero.storage.base import EventFilter, Repository


@dataclass(frozen=True)
class EventQuery:
    theater: Theater | None = None
    actor_alignments: tuple[str, ...] | None = None
    subcategories: tuple[str, ...] | None = None
    dime_fil_any: tuple[str, ...] | None = None
    narrative_ids: tuple[str, ...] | None = None
    campaign_ids: tuple[str, ...] | None = None
    days: int = 30
    text_search: str | None = None
    limit: int = 500
    geo_only: bool = False
    non_geo_only: bool = False


def _to_filter(q: EventQuery) -> EventFilter:
    geo_in: tuple[str, ...] | None = None
    if q.geo_only:
        geo_in = ("POINT", "CITY", "ADMIN1")
    elif q.non_geo_only:
        geo_in = ("UNKNOWN", "REGION", "COUNTRY")
    return EventFilter(
        theaters=(q.theater,) if q.theater else None,
        actor_alignments=q.actor_alignments,
        subcategories=q.subcategories,
        dime_fil_any=q.dime_fil_any,
        narrative_ids=q.narrative_ids,
        campaign_ids=q.campaign_ids,
        date_from=now_utc() - timedelta(days=q.days),
        text_search=q.text_search,
        limit=q.limit,
        geo_precision_in=geo_in,
    )


def search(repo: Repository, q: EventQuery) -> list[IndicatorEvent]:
    return repo.search_events(_to_filter(q))


def get(repo: Repository, event_id: str) -> IndicatorEvent | None:
    return repo.get_event(event_id)


def counts_by_subcategory(events: Iterable[IndicatorEvent]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for e in events:
        counts[e.event_subcategory] = counts.get(e.event_subcategory, 0) + 1
    return counts


def counts_by_actor_alignment(events: Iterable[IndicatorEvent]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for e in events:
        counts[e.actor_alignment.value] = counts.get(e.actor_alignment.value, 0) + 1
    return counts
