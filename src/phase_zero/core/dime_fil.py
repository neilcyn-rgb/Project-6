"""DIME-FIL (Diplomatic, Information, Military, Economic, Financial,
Intelligence, Law-Enforcement) cross-cut tagging.

Multi-valued: an event can carry several elements simultaneously. Rules
are conservative — over-tagging is the failure mode. Backed by
`config/dime_fil.yaml`.
"""
from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

import yaml

from phase_zero.core.config import config_path


class DimeFilElement(StrEnum):
    DIPLOMATIC = "DIPLOMATIC"
    INFORMATION = "INFORMATION"
    MILITARY = "MILITARY"
    ECONOMIC = "ECONOMIC"
    FINANCIAL = "FINANCIAL"
    INTELLIGENCE = "INTELLIGENCE"
    LAW_ENFORCEMENT = "LAW_ENFORCEMENT"


@lru_cache(maxsize=1)
def _load() -> dict:
    return yaml.safe_load(config_path("dime_fil.yaml").read_text(encoding="utf-8"))


def assign(subcategory: str, text: str = "") -> set[DimeFilElement]:
    """Return the DIME-FIL element set for an event.

    Composes:
      1. Defaults from `by_subcategory`.
      2. Additive triggers from `keyword_triggers` matching the supplied
         text (case-insensitive substring).

    Empty result is a valid answer — caller handles it however makes
    sense for the surfacing layer (typically: render no DIME-FIL chips).
    """
    cfg = _load()
    out: set[DimeFilElement] = set()

    for elt in cfg.get("by_subcategory", {}).get(subcategory, []):
        out.add(DimeFilElement(elt))

    if text:
        text_lower = text.lower()
        for trigger in cfg.get("keyword_triggers", []):
            for kw in trigger.get("keywords", []):
                if kw.lower() in text_lower:
                    for elt in trigger.get("elements", []):
                        out.add(DimeFilElement(elt))
                    break

    return out
