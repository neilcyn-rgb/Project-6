"""Posture-derivation ingest stage.

Wraps `core.posture.derive_facts` with the failure-isolation contract
the runner and CLI share. The bitemporal SCD-2 reconciliation lives in
the storage layer — this module only produces candidate facts.
"""
from __future__ import annotations

import structlog

from phase_zero.core.posture import derive_facts
from phase_zero.core.schema import IndicatorEvent, PostureFact

log = structlog.get_logger(__name__)


def derive(event: IndicatorEvent) -> list[PostureFact]:
    """Emit candidate PostureFacts for an event. Empty list on failure."""
    try:
        return derive_facts(event)
    except Exception as exc:  # noqa: BLE001
        log.warning(
            "posture_derive.failed",
            event_id=str(event.event_id),
            subcategory=event.event_subcategory,
            error=str(exc),
        )
        return []
