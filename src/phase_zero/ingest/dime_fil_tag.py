"""DIME-FIL ingest-stage tagger.

Thin wrapper over `core.dime_fil.assign` that:
  - Centralizes the per-event entry points (live ingest + re-tag CLI).
  - Isolates failure: an exception here yields an empty element set and
    a warning log; the event still ingests, just without DIME-FIL chips.

The classifier rules themselves live in `core/dime_fil.py` and
`config/dime_fil.yaml`.
"""
from __future__ import annotations

import structlog

from phase_zero.core.dime_fil import DimeFilElement, assign
from phase_zero.core.schema import IndicatorEvent

log = structlog.get_logger(__name__)


def tag(subcategory: str, text: str = "") -> set[DimeFilElement]:
    """Live-ingest entry point. Inputs are the partial data normalize has."""
    try:
        return assign(subcategory, text)
    except Exception as exc:  # noqa: BLE001
        log.warning("dime_fil_tag.failed", subcategory=subcategory, error=str(exc))
        return set()


def tag_event(event: IndicatorEvent) -> set[DimeFilElement]:
    """Re-tag entry point used by CLI on already-stored events."""
    text = " ".join(
        s for s in (event.headline, event.summary, event.translated_summary) if s
    )
    return tag(event.event_subcategory, text)
