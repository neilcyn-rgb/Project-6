from phase_zero.core.hashing import canonical_dedup_hash, round_geo


def test_round_geo_handles_none() -> None:
    assert round_geo(None, None, 1) == ""
    assert round_geo(24.4, None, 1) == ""


def test_round_geo_buckets_at_decimals() -> None:
    assert round_geo(24.41, 120.59, 1) == "24.4,120.6"
    assert round_geo(24.49, 120.51, 1) == "24.5,120.5"


def test_dedup_hash_is_deterministic_for_same_inputs() -> None:
    a = canonical_dedup_hash(
        actor_primary_id="USA", target_id="CHN", subcategory="FONOP",
        event_date="2026-05-01", lat=24.4, lon=120.6,
    )
    b = canonical_dedup_hash(
        actor_primary_id="usa ", target_id="chn", subcategory="fonop",
        event_date="2026-05-01", lat=24.41, lon=120.59,
    )
    # case + whitespace + sub-bucket lat differences should still collapse
    assert a == b


def test_dedup_hash_changes_with_subcategory() -> None:
    a = canonical_dedup_hash(
        actor_primary_id="USA", target_id="CHN", subcategory="FONOP",
        event_date="2026-05-01", lat=24.4, lon=120.6,
    )
    b = canonical_dedup_hash(
        actor_primary_id="USA", target_id="CHN", subcategory="ADIZ_INCURSION",
        event_date="2026-05-01", lat=24.4, lon=120.6,
    )
    assert a != b
