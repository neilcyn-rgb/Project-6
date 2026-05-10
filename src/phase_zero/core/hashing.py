"""Canonical dedup hash.

Two events ingested independently from different sources should collapse
to the same `dedup_hash` if and only if they describe the same activity.
Hash inputs are normalized (lowercased, trimmed) and use a coarse geo
bucket so minor lat/lon differences across sources don't break identity.
"""
from __future__ import annotations

import hashlib


def round_geo(lat: float | None, lon: float | None, decimals: int) -> str:
    if lat is None or lon is None:
        return ""
    return f"{round(lat, decimals)},{round(lon, decimals)}"


def canonical_dedup_hash(
    *,
    actor_primary_id: str,
    target_id: str | None,
    subcategory: str,
    event_date: str,
    lat: float | None,
    lon: float | None,
    decimals: int = 1,
) -> str:
    """Return the deterministic SHA-256 hex digest used for cross-source dedup.

    Args:
        actor_primary_id: canonical actor identifier (ISO3 or ORG:NAME).
        target_id: canonical target identifier; "" if absent.
        subcategory: event subcategory string from taxonomy.yaml.
        event_date: ISO date string (YYYY-MM-DD), in UTC.
        lat, lon: event coordinates; may be None for non-geo events.
        decimals: lat/lon rounding precision (default 1 → ~11km bucket).
    """
    parts = [
        (actor_primary_id or "").strip().lower(),
        (target_id or "").strip().lower(),
        subcategory.strip().lower(),
        event_date.strip(),
        round_geo(lat, lon, decimals),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
