"""Narrative-level queries."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from phase_zero.core.schema import IndicatorEvent, Narrative
from phase_zero.storage.base import Repository


@dataclass(frozen=True)
class NarrativeSummary:
    narrative: Narrative
    event_count: int
    actor_iso3_counts: dict[str, int]
    theater_counts: dict[str, int]


def list_with_counts(repo: Repository, recent_events: list[IndicatorEvent]) -> list[NarrativeSummary]:
    """Return seed narratives + per-narrative event/actor/theater counts.

    `recent_events` is the in-memory population the caller has already
    fetched (e.g., the last 30 days of events). Counting from
    in-memory keeps this function side-effect-free and trivially
    testable — a future v0.2 may replace it with a SQL aggregation
    when scale demands.
    """
    narratives = repo.list_narratives()
    by_narrative: dict[str, list[IndicatorEvent]] = {}
    for ev in recent_events:
        for link in ev.narrative_links:
            by_narrative.setdefault(link.narrative_id, []).append(ev)

    summaries: list[NarrativeSummary] = []
    for n in narratives:
        evs = by_narrative.get(n.narrative_id, [])
        actor_counts = Counter(
            e.actor_primary.iso3 or e.actor_primary.canonical_id for e in evs
        )
        theater_counts = Counter(e.theater.value for e in evs)
        summaries.append(
            NarrativeSummary(
                narrative=n,
                event_count=len(evs),
                actor_iso3_counts=dict(actor_counts),
                theater_counts=dict(theater_counts),
            )
        )
    return summaries
