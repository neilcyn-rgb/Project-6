from phase_zero.core.confidence import base_for_tier, score
from phase_zero.core.schema import SourceTier


def test_base_for_tier_orders_official_above_state_media() -> None:
    assert base_for_tier(SourceTier.OFFICIAL_USG) > base_for_tier(SourceTier.STATE_MEDIA)
    assert base_for_tier(SourceTier.OFFICIAL_USG) > base_for_tier(SourceTier.WIRE_NEWS)


def test_score_with_no_corroboration_returns_base() -> None:
    assert score(SourceTier.OFFICIAL_USG, corroboration_count=1, distinct_tiers=1) == base_for_tier(SourceTier.OFFICIAL_USG)


def test_score_caps_at_one() -> None:
    s = score(SourceTier.OFFICIAL_USG, corroboration_count=50, distinct_tiers=10)
    assert s <= 1.0


def test_score_bonus_saturates() -> None:
    s_low = score(SourceTier.OFFICIAL_USG, corroboration_count=2, distinct_tiers=2)
    s_high = score(SourceTier.OFFICIAL_USG, corroboration_count=20, distinct_tiers=10)
    # Difference must be bounded by the bonus saturation cap (+0.20).
    assert s_high - s_low <= 0.20
