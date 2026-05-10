"""Deduplication.

Layer 1 (synchronous, here): canonical SHA-256 hash of (actor, target,
subcategory, day-bucket, geo-bucket). Same hash → upsert merges sources.

Layer 2 (async, suggest-only in v0.1): MinHash + TF-IDF on text. Lives
in `dedup.py:fuzzy_candidates`. v0.2 wires it to a review queue.
"""
from __future__ import annotations

from datetime import datetime

from phase_zero.core.hashing import canonical_dedup_hash
from phase_zero.core.schema import IndicatorEvent


def event_dedup_hash(event: IndicatorEvent, *, decimals: int = 1) -> str:
    return canonical_dedup_hash(
        actor_primary_id=event.actor_primary.canonical_id,
        target_id=event.target.canonical_id if event.target else None,
        subcategory=event.event_subcategory,
        event_date=event.datetime_event.strftime("%Y-%m-%d"),
        lat=event.lat,
        lon=event.lon,
        decimals=decimals,
    )


def hash_inputs(
    *,
    actor_primary_id: str,
    target_id: str | None,
    subcategory: str,
    event_date: datetime,
    lat: float | None,
    lon: float | None,
    decimals: int = 1,
) -> str:
    return canonical_dedup_hash(
        actor_primary_id=actor_primary_id,
        target_id=target_id,
        subcategory=subcategory,
        event_date=event_date.strftime("%Y-%m-%d"),
        lat=lat,
        lon=lon,
        decimals=decimals,
    )
