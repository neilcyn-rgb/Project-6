from phase_zero.core.schema import GeoPrecision
from phase_zero.ingest.geocode import OfflineGazetteerGeocoder


def test_locate_with_no_place_and_no_country_returns_unknown() -> None:
    gc = OfflineGazetteerGeocoder()
    r = gc.locate(None)
    assert r.precision == GeoPrecision.UNKNOWN
    assert r.lat is None and r.lon is None
    assert r.is_maritime is False


def test_locate_with_country_only_falls_back_to_country() -> None:
    gc = OfflineGazetteerGeocoder()
    r = gc.locate(None, country_iso3="JPN")
    assert r.precision == GeoPrecision.COUNTRY
    assert r.country_iso3 == "JPN"


def test_locate_maritime_feature_taiwan_strait() -> None:
    gc = OfflineGazetteerGeocoder()
    r = gc.locate("Taiwan Strait")
    assert r.is_maritime is True
    assert r.precision == GeoPrecision.REGION
    assert r.lat is not None and r.lon is not None


def test_locate_maritime_feature_alias_match() -> None:
    gc = OfflineGazetteerGeocoder()
    r = gc.locate("Bab al-Mandab")
    assert r.is_maritime is True
    assert r.precision == GeoPrecision.REGION


def test_locate_unknown_place_with_country_falls_back() -> None:
    gc = OfflineGazetteerGeocoder()
    # No gazetteer present in test env, so this should fall back to country
    r = gc.locate("Unmappable place name nobody recognizes 12345", country_iso3="JPN")
    assert r.country_iso3 == "JPN"
    assert r.precision in (GeoPrecision.COUNTRY, GeoPrecision.CITY)
