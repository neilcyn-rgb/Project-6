"""Campaign-level queries."""
from __future__ import annotations

from dataclasses import dataclass

from phase_zero.core.schema import Campaign, IndicatorEvent
from phase_zero.storage.base import Repository


@dataclass(frozen=True)
class CampaignSummary:
    campaign: Campaign
    event_count: int
    matched_events: list[IndicatorEvent]


def list_with_events(
    repo: Repository,
    recent_events: list[IndicatorEvent],
) -> list[CampaignSummary]:
    """Return campaigns + the events linked to each, drawn from a window."""
    campaigns = repo.list_campaigns()
    by_campaign: dict[str, list[IndicatorEvent]] = {}
    for ev in recent_events:
        for cid in ev.campaign_ids:
            by_campaign.setdefault(cid, []).append(ev)
    return [
        CampaignSummary(
            campaign=c,
            event_count=len(by_campaign.get(c.campaign_id, [])),
            matched_events=by_campaign.get(c.campaign_id, []),
        )
        for c in campaigns
    ]
