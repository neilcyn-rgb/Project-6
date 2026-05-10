"""Narrative library and keyword-based matching.

v0.1: keyword-only matching against seed narratives. Pass 2
(embedding-cosine) lands in v0.2 — `embedding` is already on the
`Narrative` model so the storage layer does not change.
"""
from __future__ import annotations

from functools import lru_cache

import yaml

from phase_zero.core.config import config_path
from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.schema import (
    ActorRef,
    Narrative,
    NarrativeLink,
    NarrativeSourceStatus,
    NarrativeStance,
)
from phase_zero.core.theaters import Theater


@lru_cache(maxsize=1)
def load_seed_narratives() -> list[Narrative]:
    cfg = yaml.safe_load(config_path("narratives_seed.yaml").read_text(encoding="utf-8"))
    return [_to_narrative(entry) for entry in cfg.get("narratives", [])]


def _actor(s: str) -> ActorRef:
    return ActorRef(canonical_id=s, name=s, iso3=s if len(s) == 3 and s.isalpha() else None)


def _to_narrative(entry: dict) -> Narrative:
    return Narrative(
        narrative_id=entry["narrative_id"],
        name=entry["name"],
        description=entry["description"],
        seed_keywords=list(entry.get("seed_keywords", [])),
        seed_phrases=list(entry.get("seed_phrases", [])),
        aligned_actors=[_actor(a) for a in entry.get("aligned_actors", [])],
        opposed_actors=[_actor(a) for a in entry.get("opposed_actors", [])],
        dime_fil={DimeFilElement(e) for e in entry.get("dime_fil", [])},
        theaters={Theater(t) for t in entry.get("theaters", [])},
        source_status=NarrativeSourceStatus.SEED,
    )


def keyword_match(
    text: str,
    *,
    narratives: list[Narrative] | None = None,
    min_confidence: float = 0.6,
) -> list[NarrativeLink]:
    """Return NarrativeLinks for narratives whose keywords appear in text.

    Confidence is a coverage metric (matched / total seeds) lifted by a
    floor so a single phrase hit on a multi-keyword narrative still
    surfaces. Stance is left NEUTRAL here; the caller refines it via
    actor alignment using `infer_stance`.
    """
    if narratives is None:
        narratives = load_seed_narratives()

    text_lower = text.lower()
    out: list[NarrativeLink] = []
    for n in narratives:
        seeds = (n.seed_keywords or []) + (n.seed_phrases or [])
        if not seeds:
            continue
        matched = sum(1 for s in seeds if s.lower() in text_lower)
        if matched == 0:
            continue
        coverage = matched / len(seeds)
        # A single hit on a 5-keyword narrative shouldn't dominate, but
        # shouldn't be invisible either. Apply a floor of 0.5 plus
        # coverage scaling, capped at 1.0.
        confidence = min(1.0, 0.5 + coverage * 0.5)
        if confidence < min_confidence:
            continue
        out.append(
            NarrativeLink(
                narrative_id=n.narrative_id,
                stance=NarrativeStance.NEUTRAL,
                confidence=confidence,
                matched_pass="keyword",
            )
        )
    return out


def infer_stance(actor_iso3: str | None, narrative: Narrative) -> NarrativeStance:
    """Heuristic stance: actor in aligned_actors → ADVANCES; opposed → CONTESTS."""
    if not actor_iso3:
        return NarrativeStance.NEUTRAL
    aligned = {a.canonical_id for a in narrative.aligned_actors}
    opposed = {a.canonical_id for a in narrative.opposed_actors}
    if actor_iso3 in aligned:
        return NarrativeStance.ADVANCES
    if actor_iso3 in opposed:
        return NarrativeStance.CONTESTS
    return NarrativeStance.NEUTRAL


def apply_stance(
    links: list[NarrativeLink],
    actor_iso3: str | None,
    *,
    narratives: list[Narrative] | None = None,
) -> list[NarrativeLink]:
    if narratives is None:
        narratives = load_seed_narratives()
    by_id = {n.narrative_id: n for n in narratives}
    refined = []
    for link in links:
        n = by_id.get(link.narrative_id)
        if n is None:
            refined.append(link)
            continue
        refined.append(
            link.model_copy(update={"stance": infer_stance(actor_iso3, n)})
        )
    return refined
