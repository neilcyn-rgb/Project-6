"""Source-tier and corroboration → event confidence."""
from __future__ import annotations

from phase_zero.core.schema import SourceTier

TIER_BASE: dict[SourceTier, float] = {
    SourceTier.OFFICIAL_USG: 0.90,
    SourceTier.OFFICIAL_FOREIGN: 0.85,
    SourceTier.OPEN_ACADEMIC: 0.80,
    SourceTier.COMMERCIAL: 0.80,
    SourceTier.WIRE_NEWS: 0.70,
    SourceTier.USER_UPLOAD: 0.60,
    SourceTier.STATE_MEDIA: 0.55,
}


def base_for_tier(tier: SourceTier) -> float:
    return TIER_BASE.get(tier, 0.5)


def score(
    primary_tier: SourceTier,
    corroboration_count: int = 1,
    distinct_tiers: int = 1,
) -> float:
    """Combine source-tier base with corroboration bonus.

    Cross-tier corroboration is worth slightly more than additional sources
    within the same tier, but the bonus saturates at +0.20 to prevent
    over-confidence from echo-chamber duplication.
    """
    base = base_for_tier(primary_tier)
    bonus = min(
        0.20,
        0.05 * max(corroboration_count - 1, 0) + 0.05 * max(distinct_tiers - 1, 0),
    )
    return min(1.0, max(0.0, base + bonus))
