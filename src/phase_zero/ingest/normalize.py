"""ParsedItem → IndicatorEvent normalization.

Orchestrates the per-item pipeline:
  1. translate (if non-English)
  2. geocode (offline gazetteer)
  3. theater resolution (point-in-polygon or country lookup)
  4. subcategory inference (adapter suggestion if any, else heuristic)
  5. DIME-FIL tagging
  6. dedup hash
  7. narrative tagging (keyword pass)
  8. seed-campaign linkage
  9. confidence scoring
  10. build IndicatorEvent
"""
from __future__ import annotations

from typing import Any

from phase_zero.core.confidence import score as confidence_score
from phase_zero.core.dime_fil import assign as dime_fil_assign
from phase_zero.core.narratives import (
    apply_stance,
    keyword_match as narrative_keyword_match,
    load_seed_narratives,
)
from phase_zero.core.campaigns import link_event_to_seed_campaigns
from phase_zero.core.schema import (
    ActorAlignment,
    ActorRef,
    IndicatorEvent,
    SourceRef,
    SourceTier,
    TimePrecision,
)
from phase_zero.core.taxonomy import EventCategory, cameo_for, cameo_quad, category_for
from phase_zero.core.theaters import Theater, by_country, by_lat_lon
from phase_zero.core.time import now_utc
from phase_zero.ingest.base import ParsedItem
from phase_zero.ingest.dedup import hash_inputs
from phase_zero.ingest.geocode import GeoResult, OfflineGazetteerGeocoder
from phase_zero.ingest.translate import Translator


SCHEMA_FIELD_DEFAULTS: dict[str, Any] = {
    "actor_alignment": ActorAlignment.NEUTRAL,
}

# Coarse, easily-overridden alignment by ISO3. Adapters that know better
# (e.g. _commercial/) should set actor_alignment directly on the event.
_ALIGNMENT_BY_ISO3: dict[str, ActorAlignment] = {
    "USA": ActorAlignment.US_ALLIED,
    "GBR": ActorAlignment.US_ALLIED,
    "AUS": ActorAlignment.US_ALLIED,
    "JPN": ActorAlignment.US_ALLIED,
    "KOR": ActorAlignment.US_ALLIED,
    "DEU": ActorAlignment.US_ALLIED,
    "FRA": ActorAlignment.US_ALLIED,
    "ITA": ActorAlignment.US_ALLIED,
    "CAN": ActorAlignment.US_ALLIED,
    "NLD": ActorAlignment.US_ALLIED,
    "POL": ActorAlignment.US_ALLIED,
    "PHL": ActorAlignment.US_ALLIED,
    "NZL": ActorAlignment.US_ALLIED,
    "CHN": ActorAlignment.ADVERSARY,
    "RUS": ActorAlignment.ADVERSARY,
    "PRK": ActorAlignment.ADVERSARY,
    "IRN": ActorAlignment.ADVERSARY,
    "IND": ActorAlignment.PARTNER,
    "VNM": ActorAlignment.PARTNER,
    "IDN": ActorAlignment.PARTNER,
    "MYS": ActorAlignment.PARTNER,
    "TWN": ActorAlignment.PARTNER,
}


def normalize(
    item: ParsedItem,
    *,
    translator: Translator | None = None,
    geocoder: OfflineGazetteerGeocoder | None = None,
    adapter_name: str = "",
    adapter_version: str = "0.1.0",
) -> IndicatorEvent:
    # 1. Translate
    translated_text = None
    translated_summary = None
    translation_provider = None
    translation_quality = None
    if item.language != "en" and translator is not None:
        full = (item.headline + "\n\n" + item.summary).strip() if item.summary else item.headline
        result = translator.translate(full, source_lang=item.language, target_lang="en")
        if result.text:
            translated_text = result.text
            translated_summary = _shorten(result.text, 500)
            translation_provider = result.provider
            translation_quality = result.quality

    # 2. Geocode
    geo_result: GeoResult
    if geocoder is None:
        geocoder = OfflineGazetteerGeocoder()
    geo_result = geocoder.locate(item.place_name, country_iso3=item.country_iso3)

    # 3. Theater
    theater = Theater.GLOBAL
    by_iso = by_country(geo_result.country_iso3 or item.country_iso3)
    if by_iso:
        theater = by_iso
    elif geo_result.lat is not None and geo_result.lon is not None:
        t = by_lat_lon(geo_result.lat, geo_result.lon)
        if t:
            theater = t

    # 4. Subcategory
    subcategory = item.suggested_subcategory or _infer_subcategory(item)
    try:
        category = category_for(subcategory)
    except KeyError:
        category = EventCategory.DIPLOMATIC
        subcategory = "STRATEGIC_MESSAGING"

    # 5. DIME-FIL
    text_for_rules = " ".join(filter(None, [item.headline, item.summary, translated_summary]))
    dime_fil = dime_fil_assign(subcategory, text_for_rules)

    # 6. Dedup hash
    event_dt = item.published_at or now_utc()
    actor_id = item.actor_primary_iso3 or "UNKNOWN"
    target_id = item.actor_target_iso3s[0] if item.actor_target_iso3s else None
    dedup = hash_inputs(
        actor_primary_id=actor_id,
        target_id=target_id,
        subcategory=subcategory,
        event_date=event_dt,
        lat=geo_result.lat,
        lon=geo_result.lon,
    )

    # 7. Narrative tagging
    narratives = load_seed_narratives()
    text_for_narrative = " ".join(filter(None, [item.headline, item.summary, translated_summary]))
    raw_links = narrative_keyword_match(text_for_narrative, narratives=narratives)
    narrative_links = apply_stance(raw_links, item.actor_primary_iso3, narratives=narratives)

    # 8. Seed campaigns
    matched_narrative_ids = [l.narrative_id for l in narrative_links]
    campaign_ids = link_event_to_seed_campaigns(
        actor_primary_iso3=item.actor_primary_iso3,
        target_iso3s=item.actor_target_iso3s,
        theater=theater,
        event_dt=event_dt,
        matched_narrative_ids=matched_narrative_ids,
    )

    # 9. Confidence
    conf = confidence_score(item.source_tier)

    # 10. Build event
    actor_primary = ActorRef(
        canonical_id=item.actor_primary_iso3 or "UNKNOWN",
        name=item.actor_primary_iso3 or "Unknown",
        iso3=item.actor_primary_iso3,
    )
    actor_alignment = _ALIGNMENT_BY_ISO3.get(item.actor_primary_iso3 or "", ActorAlignment.NEUTRAL)
    target = (
        ActorRef(canonical_id=item.actor_target_iso3s[0], name=item.actor_target_iso3s[0], iso3=item.actor_target_iso3s[0])
        if item.actor_target_iso3s else None
    )
    cameo = cameo_for(subcategory)
    quad = cameo_quad(cameo)

    src_ref = SourceRef(
        name=item.source_name,
        url=item.source_url,
        tier=item.source_tier,
        retrieved_at=now_utc(),
        language=item.language,
        snippet_hash=item.snippet_hash,
        headline=item.headline,
        summary=item.summary,
    )

    return IndicatorEvent(
        dedup_hash=dedup,
        adapter=adapter_name,
        adapter_version=adapter_version,
        ingested_at=now_utc(),
        event_category=category,
        event_subcategory=subcategory,
        cameo_code=cameo,
        cameo_quad=quad,
        dime_fil=dime_fil,
        actor_primary=actor_primary,
        actor_secondary=[],
        target=target,
        actor_alignment=actor_alignment,
        theater=theater,
        country_iso3=geo_result.country_iso3 or item.country_iso3,
        admin1=geo_result.admin1,
        place_name=geo_result.place_name or item.place_name,
        lat=geo_result.lat,
        lon=geo_result.lon,
        geo_precision=geo_result.precision,
        is_maritime=geo_result.is_maritime,
        datetime_event=event_dt,
        datetime_event_precision=TimePrecision.DAY,
        datetime_observed=now_utc(),
        datetime_published=item.published_at,
        sources=[src_ref],
        source_tier=item.source_tier,
        language="en",
        headline=item.headline,
        summary=item.summary,
        raw_text=item.raw_text,
        raw_language=item.language,
        translated_text=translated_text,
        translated_summary=translated_summary,
        translation_provider=translation_provider,
        translation_quality=translation_quality,
        entities=[],
        narrative_links=narrative_links,
        campaign_ids=campaign_ids,
        confidence=conf,
        corroboration_count=1,
        tags=[],
    )


def _shorten(s: str, n: int) -> str:
    if len(s) <= n:
        return s
    return s[: n - 1].rsplit(" ", 1)[0] + "…"


# Heuristic subcategory inference from headline keywords. Conservative —
# returns STRATEGIC_MESSAGING (a Diplomatic catch-all) when confused.
_KEYWORD_TO_SUBCATEGORY: list[tuple[tuple[str, ...], str]] = [
    (("freedom of navigation", "fonop", "transit through the strait"), "FONOP"),
    (("adiz", "air defense identification zone"), "ADIZ_INCURSION"),
    (("foreign military sale", "fms ", "weapons sale", "arms sale"), "FMS_NOTIFICATION"),
    (("joint exercise", "bilateral exercise", "combined training"), "EXERCISE_BILATERAL"),
    (("multilateral exercise", "rimpac", "balikatan", "talisman sabre"), "EXERCISE_MULTILATERAL"),
    (("port call", "port visit"), "PORT_CALL"),
    (("mou signed", "memorandum of understanding"), "MOU_SIGNING"),
    (("treaty signed", "ratified the treaty"), "TREATY_SIGNING"),
    (("state visit", "official visit"), "STATE_VISIT"),
    (("defense ministerial", "2+2 dialogue", "two-plus-two"), "DEFENSE_MINISTERIAL"),
    (("disinformation", "false narrative"), "DISINFORMATION_CAMPAIGN"),
    (("cyber attack", "ransomware", "intrusion attempt"), "CYBER_OPS"),
    (("election interference", "influence operation against"), "ELECTION_INTERFERENCE"),
    (("sanctions", "asset freeze", "designated entity"), "TRADE_SANCTIONS"),
    (("disaster response", "humanitarian assistance", "relief mission"), "HA_DR"),
    (("medical mission", "civic action"), "MEDICAL_MISSION"),
    (("base", "basing"), "BASING_CHANGE"),
]


def _infer_subcategory(item: ParsedItem) -> str:
    text = (item.headline + " " + (item.summary or "")).lower()
    for keywords, subcat in _KEYWORD_TO_SUBCATEGORY:
        for kw in keywords:
            if kw in text:
                return subcat
    return "STRATEGIC_MESSAGING"
