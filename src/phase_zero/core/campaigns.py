"""Campaign linkage rules and seed loading.

v0.1: SEED campaigns from `config/campaigns_seed.yaml`, plus a simple
event→seed-campaign linkage check based on actor + theater + time + narrative
overlap. The clustering engine that produces SUGGESTED campaigns lands
in v0.2.
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache

import yaml

from phase_zero.core.config import config_path
from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.schema import (
    ActorRef,
    Campaign,
    CampaignSourceStatus,
)
from phase_zero.core.theaters import Theater


@lru_cache(maxsize=1)
def load_seed_campaigns() -> list[Campaign]:
    cfg = yaml.safe_load(config_path("campaigns_seed.yaml").read_text(encoding="utf-8"))
    return [_to_campaign(e) for e in cfg.get("campaigns", [])]


def _actor(s: str) -> ActorRef:
    return ActorRef(canonical_id=s, name=s, iso3=s if len(s) == 3 and s.isalpha() else None)


def _dt(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    s = str(value)
    if not s:
        return None
    dt = datetime.fromisoformat(s)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _to_campaign(entry: dict) -> Campaign:
    return Campaign(
        campaign_id=entry["campaign_id"],
        name=entry["name"],
        description=entry["description"],
        actor_primary=_actor(entry["actor_primary"]),
        actor_targets=[_actor(a) for a in entry.get("actor_targets", [])],
        dime_fil={DimeFilElement(e) for e in entry.get("dime_fil", [])},
        theaters={Theater(t) for t in entry.get("theaters", [])},
        start_estimated=_dt(entry.get("start_estimated")),
        end_estimated=_dt(entry.get("end_estimated")),
        narrative_ids=list(entry.get("narrative_ids", [])),
        confidence=float(entry.get("confidence", 0.5)),
        source_status=CampaignSourceStatus(entry.get("source_status", "SUGGESTED")),
    )


def link_event_to_seed_campaigns(
    *,
    actor_primary_iso3: str | None,
    target_iso3s: list[str],
    theater: Theater,
    event_dt: datetime,
    matched_narrative_ids: list[str],
) -> list[str]:
    """Return campaign_ids whose actor/theater/time/narrative profile matches.

    Conservative: every constraint that the campaign declares must match;
    constraints the campaign leaves open are passed through.
    """
    out: list[str] = []
    for c in load_seed_campaigns():
        if c.source_status not in (CampaignSourceStatus.SEED, CampaignSourceStatus.CONFIRMED):
            continue
        if c.actor_primary.canonical_id != (actor_primary_iso3 or ""):
            continue
        if c.theaters and theater not in c.theaters:
            continue
        if c.start_estimated and event_dt < c.start_estimated:
            continue
        if c.end_estimated and event_dt > c.end_estimated:
            continue
        if c.actor_targets:
            campaign_targets = {a.canonical_id for a in c.actor_targets}
            if not campaign_targets & set(target_iso3s):
                continue
        if c.narrative_ids and matched_narrative_ids:
            if not set(c.narrative_ids) & set(matched_narrative_ids):
                continue
        out.append(c.campaign_id)
    return out
