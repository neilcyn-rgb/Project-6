from datetime import datetime, timezone

from phase_zero.core.campaigns import link_event_to_seed_campaigns, load_seed_campaigns
from phase_zero.core.schema import CampaignSourceStatus
from phase_zero.core.theaters import Theater


def _utc(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def test_seed_campaigns_loaded() -> None:
    campaigns = load_seed_campaigns()
    assert len(campaigns) >= 5
    for c in campaigns:
        assert c.source_status == CampaignSourceStatus.SEED


def test_link_event_to_prc_taiwan_campaign() -> None:
    ids = link_event_to_seed_campaigns(
        actor_primary_iso3="CHN",
        target_iso3s=["TWN"],
        theater=Theater.INDOPACOM,
        event_dt=_utc(2025, 6, 15),
        matched_narrative_ids=["n-prc-onechina"],
    )
    assert "c-prc-taiwan-pressure-2024-2026" in ids


def test_link_skips_wrong_theater() -> None:
    ids = link_event_to_seed_campaigns(
        actor_primary_iso3="CHN",
        target_iso3s=["TWN"],
        theater=Theater.EUCOM,
        event_dt=_utc(2025, 6, 15),
        matched_narrative_ids=["n-prc-onechina"],
    )
    assert "c-prc-taiwan-pressure-2024-2026" not in ids


def test_link_skips_event_before_campaign_start() -> None:
    ids = link_event_to_seed_campaigns(
        actor_primary_iso3="CHN",
        target_iso3s=["TWN"],
        theater=Theater.INDOPACOM,
        event_dt=_utc(2020, 6, 15),
        matched_narrative_ids=["n-prc-onechina"],
    )
    assert "c-prc-taiwan-pressure-2024-2026" not in ids


def test_link_to_houthi_campaign_via_yem_actor() -> None:
    ids = link_event_to_seed_campaigns(
        actor_primary_iso3="YEM",
        target_iso3s=["USA"],
        theater=Theater.CENTCOM,
        event_dt=_utc(2024, 5, 1),
        matched_narrative_ids=["n-irn-houthi-resistance"],
    )
    assert "c-houthi-redsea-interdiction" in ids
