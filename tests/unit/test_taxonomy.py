from phase_zero.core.taxonomy import (
    CameoQuad,
    EventCategory,
    cameo_for,
    cameo_quad,
    category_for,
    subcategories,
)


def test_subcategories_loaded_from_yaml() -> None:
    subs = subcategories()
    assert "FONOP" in subs
    assert "ADIZ_INCURSION" in subs
    assert "KLE" in subs


def test_category_for_known_subcategory() -> None:
    assert category_for("FONOP") == EventCategory.POSTURE
    assert category_for("FMS_NOTIFICATION") == EventCategory.SECCOOP
    assert category_for("INFLUENCE_OPS") == EventCategory.GRAYZONE
    assert category_for("KLE") == EventCategory.DIPLOMATIC


def test_cameo_for_known_subcategory() -> None:
    assert cameo_for("FONOP") == "1903"
    assert cameo_for("TREATY_SIGNING") == "057"


def test_cameo_quad_classification() -> None:
    assert cameo_quad("1903") == CameoQuad.MATERIAL_CONFLICT
    assert cameo_quad("057") == CameoQuad.MATERIAL_COOP
    assert cameo_quad("030") == CameoQuad.VERBAL_COOP
    assert cameo_quad(None) is None
    assert cameo_quad("") is None
