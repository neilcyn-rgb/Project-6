"""Narrative ingest-stage tagger.

Composes `keyword_match` + `apply_stance` from `core.narratives` into the
single call sites used by both live ingest and the `phase-zero
narrative-tag` CLI command. v0.2 will add an embedding-cosine pass
behind the same entry points; callers will not change.

Failure isolation: an exception yields an empty link list plus a
warning log. The event still ingests, just without narrative chips.
"""
from __future__ import annotations

import structlog

from phase_zero.core.narratives import (
    apply_stance,
    keyword_match,
    load_seed_narratives,
)
from phase_zero.core.schema import IndicatorEvent, Narrative, NarrativeLink

log = structlog.get_logger(__name__)


def tag(
    text: str,
    actor_iso3: str | None,
    *,
    narratives: list[Narrative] | None = None,
    min_confidence: float = 0.6,
) -> list[NarrativeLink]:
    """Live-ingest entry point. Returns stance-refined narrative links."""
    if not text:
        return []
    try:
        if narratives is None:
            narratives = load_seed_narratives()
        raw_links = keyword_match(text, narratives=narratives, min_confidence=min_confidence)
        return apply_stance(raw_links, actor_iso3, narratives=narratives)
    except Exception as exc:  # noqa: BLE001
        log.warning("narrative_tag.failed", actor_iso3=actor_iso3, error=str(exc))
        return []


def tag_event(
    event: IndicatorEvent,
    *,
    narratives: list[Narrative] | None = None,
    min_confidence: float = 0.6,
) -> list[NarrativeLink]:
    """Re-tag entry point used by CLI on already-stored events."""
    text = " ".join(
        s for s in (event.headline, event.summary, event.translated_summary) if s
    )
    actor_iso3 = event.actor_primary.iso3 or event.actor_primary.canonical_id
    return tag(text, actor_iso3, narratives=narratives, min_confidence=min_confidence)
