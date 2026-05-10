"""Timeline view: events sorted by event-time, optionally per-theater."""
from __future__ import annotations

from phase_zero.core.schema import IndicatorEvent
from phase_zero.services.events import EventQuery, search
from phase_zero.storage.base import Repository


def timeline(repo: Repository, q: EventQuery) -> list[IndicatorEvent]:
    events = search(repo, q)
    events.sort(key=lambda e: e.datetime_event, reverse=True)
    return events
