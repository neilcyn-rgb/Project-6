from phase_zero.core.theaters import Theater, by_country, resolve


def test_by_country_known_iso3s() -> None:
    assert by_country("USA") == Theater.NORTHCOM
    assert by_country("JPN") == Theater.INDOPACOM
    assert by_country("DEU") == Theater.EUCOM
    assert by_country("EGY") == Theater.AFRICOM
    assert by_country("IRN") == Theater.CENTCOM
    assert by_country("BRA") == Theater.SOUTHCOM


def test_by_country_unknown_returns_none() -> None:
    assert by_country("ZZZ") is None
    assert by_country(None) is None


def test_resolve_falls_back_to_global() -> None:
    assert resolve(iso3=None, lat=None, lon=None) == Theater.GLOBAL


def test_resolve_uses_country_first() -> None:
    assert resolve(iso3="JPN", lat=0.0, lon=0.0) == Theater.INDOPACOM
