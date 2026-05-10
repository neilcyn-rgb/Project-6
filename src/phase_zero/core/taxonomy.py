"""Phase Zero indicator taxonomy.

Four-bucket event categories + controlled-vocabulary subcategories,
backed by `config/taxonomy.yaml`.
"""
from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

import yaml

from phase_zero.core.config import config_path


class EventCategory(StrEnum):
    POSTURE = "POSTURE"
    SECCOOP = "SECCOOP"
    GRAYZONE = "GRAYZONE"
    DIPLOMATIC = "DIPLOMATIC"


class CameoQuad(StrEnum):
    VERBAL_COOP = "VERBAL_COOP"
    MATERIAL_COOP = "MATERIAL_COOP"
    VERBAL_CONFLICT = "VERBAL_CONFLICT"
    MATERIAL_CONFLICT = "MATERIAL_CONFLICT"


@lru_cache(maxsize=1)
def _load() -> dict:
    return yaml.safe_load(config_path("taxonomy.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def subcategories() -> dict[str, dict]:
    return _load().get("subcategories", {})


def all_subcategories() -> list[str]:
    return list(subcategories().keys())


def category_for(subcategory: str) -> EventCategory:
    entry = subcategories().get(subcategory)
    if entry is None:
        raise KeyError(f"unknown subcategory {subcategory!r}")
    return EventCategory(entry["category"])


def cameo_for(subcategory: str) -> str | None:
    return subcategories().get(subcategory, {}).get("cameo")


def cameo_quad(cameo_code: str | None) -> CameoQuad | None:
    """Map a CAMEO root (first 2 digits) to its cooperation/conflict quad."""
    if not cameo_code:
        return None
    try:
        n = int(cameo_code[:2])
    except (ValueError, TypeError):
        return None
    if n in {1, 2, 3}:
        return CameoQuad.VERBAL_COOP
    if n in {6, 7, 8, 9}:
        return CameoQuad.MATERIAL_COOP
    if n in {10, 11, 12, 13}:
        return CameoQuad.VERBAL_CONFLICT
    if n in {17, 18, 19, 20}:
        return CameoQuad.MATERIAL_CONFLICT
    return None
