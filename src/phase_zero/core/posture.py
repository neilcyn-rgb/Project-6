"""Event → PostureFact derivation rules.

This module is pure: it takes an `IndicatorEvent` and emits zero or more
`PostureFact` rows. The bitemporal merge (closing existing rows, opening
corrected ones) is the storage layer's job — `posture_derive` produces
candidate facts and the storage layer applies SCD-2 reconciliation.
"""
from __future__ import annotations

from datetime import timedelta

from phase_zero.core.schema import (
    IndicatorEvent,
    PostureFact,
    PostureFactType,
)
from phase_zero.core.time import now_utc


SUBCATEGORY_TO_FACT_TYPE: dict[str, PostureFactType] = {
    "FONOP": PostureFactType.FONOP_CADENCE_30D,
    "ADIZ_INCURSION": PostureFactType.ADIZ_INCURSION_RATE,
    "BASING_CHANGE": PostureFactType.BASE_ACTIVE,
    "ROTATIONAL_DEPLOYMENT": PostureFactType.FORCES_ROTATION,
    "EXERCISE_BILATERAL": PostureFactType.EXERCISE_ONGOING,
    "EXERCISE_MULTILATERAL": PostureFactType.EXERCISE_ONGOING,
    "DEFENSE_AGREEMENT": PostureFactType.AGREEMENT_IN_FORCE,
    "MOU_SIGNING": PostureFactType.AGREEMENT_IN_FORCE,
    "TREATY_SIGNING": PostureFactType.AGREEMENT_IN_FORCE,
}

# Default duration of an exercise if no terminating event arrives. A
# subsequent "exercise concluded" event closes the fact via the storage
# layer's SCD-2 logic.
EXERCISE_DEFAULT_DURATION_DAYS = 14


def derive_facts(event: IndicatorEvent) -> list[PostureFact]:
    fact_type = SUBCATEGORY_TO_FACT_TYPE.get(event.event_subcategory)
    if fact_type is None:
        return []

    base = {
        "actor": event.actor_primary,
        "subject": event.target,
        "fact_type": fact_type,
        "theater": event.theater,
        "country_iso3": event.country_iso3,
        "lat": event.lat,
        "lon": event.lon,
        "geo_precision": event.geo_precision,
        "valid_from": event.datetime_event,
        "recorded_at": now_utc(),
        "derived_from_event_ids": [event.event_id],
        "confidence": event.confidence,
    }

    if fact_type == PostureFactType.FONOP_CADENCE_30D:
        return [PostureFact(**base, value={"window_days": 30, "increment": 1})]

    if fact_type == PostureFactType.ADIZ_INCURSION_RATE:
        return [PostureFact(**base, value={"window_days": 30, "increment": 1})]

    if fact_type == PostureFactType.BASE_ACTIVE:
        return [PostureFact(**base, value={"location_name": event.place_name})]

    if fact_type == PostureFactType.FORCES_ROTATION:
        unit = event.entities[0].text if event.entities else None
        return [PostureFact(**base, value={"unit": unit})]

    if fact_type == PostureFactType.EXERCISE_ONGOING:
        valid_to = event.datetime_event + timedelta(days=EXERCISE_DEFAULT_DURATION_DAYS)
        return [
            PostureFact(
                **{**base, "valid_to": valid_to},
                value={"exercise_name": event.headline[:120]},
            )
        ]

    if fact_type == PostureFactType.AGREEMENT_IN_FORCE:
        return [
            PostureFact(
                **base,
                value={"agreement_excerpt": event.summary[:200]},
            )
        ]

    return []
