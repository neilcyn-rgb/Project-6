"""Map page services: separate geo-able events from non-geo events."""
from __future__ import annotations

from dataclasses import dataclass

from phase_zero.core.schema import IndicatorEvent
from phase_zero.services.events import EventQuery, search
from phase_zero.storage.base import Repository


@dataclass(frozen=True)
class MapViewData:
    geo_events: list[IndicatorEvent]
    non_geo_events: list[IndicatorEvent]


def map_view(repo: Repository, q: EventQuery) -> MapViewData:
    """Return both populations the Map page renders.

    Two separate calls so the SQL filters do the work; we never
    post-filter in Python for geo-precision.
    """
    geo = search(repo, EventQuery(**{**q.__dict__, "geo_only": True, "non_geo_only": False}))
    non_geo = search(repo, EventQuery(**{**q.__dict__, "geo_only": False, "non_geo_only": True}))
    return MapViewData(geo_events=geo, non_geo_events=non_geo)
