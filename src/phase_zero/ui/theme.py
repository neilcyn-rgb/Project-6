"""Shared UI palette and small render helpers.

Centralizing here keeps the look-and-feel consistent across pages and
makes the v0.3 pydeck swap one-file (only `map_panel.py` reads the
theater colors, so swapping renderers won't fork the palette).
"""
from __future__ import annotations

from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.schema import (
    CampaignSourceStatus,
    NarrativeSourceStatus,
    NarrativeStance,
    SourceTier,
)


# GCC theater colors — mirror `config/theaters.yaml`.
THEATER_COLORS: dict[str, str] = {
    "EUCOM": "#1f77b4",
    "AFRICOM": "#8c564b",
    "CENTCOM": "#d62728",
    "INDOPACOM": "#2ca02c",
    "NORTHCOM": "#9467bd",
    "SOUTHCOM": "#ff7f0e",
    "GLOBAL": "#7f7f7f",
}


# Actor alignment colors — pin and chip fills.
ALIGNMENT_COLORS: dict[str, str] = {
    "US_ALLIED": "#1f77b4",
    "ADVERSARY": "#d62728",
    "PARTNER": "#2ca02c",
    "NEUTRAL": "#7f7f7f",
    "NONSTATE": "#ff7f0e",
}


# DIME-FIL element colors — pastel so they read as tags rather than alerts.
DIME_FIL_COLORS: dict[DimeFilElement, str] = {
    DimeFilElement.DIPLOMATIC: "#d4e6f1",
    DimeFilElement.INFORMATION: "#fad7a0",
    DimeFilElement.MILITARY: "#f5b7b1",
    DimeFilElement.ECONOMIC: "#a9dfbf",
    DimeFilElement.FINANCIAL: "#a3e4d7",
    DimeFilElement.INTELLIGENCE: "#d2b4de",
    DimeFilElement.LAW_ENFORCEMENT: "#f9e79f",
}


SOURCE_TIER_LABELS: dict[SourceTier, str] = {
    SourceTier.OFFICIAL_USG: "USG",
    SourceTier.OFFICIAL_FOREIGN: "Foreign Gov",
    SourceTier.STATE_MEDIA: "State Media",
    SourceTier.WIRE_NEWS: "Wire",
    SourceTier.OPEN_ACADEMIC: "Academic",
    SourceTier.COMMERCIAL: "Commercial",
    SourceTier.USER_UPLOAD: "Upload",
}


# Source-status badges — readable provenance markers.
NARRATIVE_STATUS_BADGES: dict[NarrativeSourceStatus, str] = {
    NarrativeSourceStatus.SEED: "🌱 SEED",
    NarrativeSourceStatus.DERIVED: "🔬 DERIVED",
    NarrativeSourceStatus.MERGED: "🔗 MERGED",
}

CAMPAIGN_STATUS_BADGES: dict[CampaignSourceStatus, str] = {
    CampaignSourceStatus.SEED: "🌱 SEED",
    CampaignSourceStatus.CONFIRMED: "✅ CONFIRMED",
    CampaignSourceStatus.SUGGESTED: "🔍 SUGGESTED",
}


STANCE_BADGES: dict[NarrativeStance, str] = {
    NarrativeStance.ADVANCES: "↑ advances",
    NarrativeStance.CONTESTS: "↓ contests",
    NarrativeStance.NEUTRAL: "· neutral",
}


def chip_html(label: str, *, bg: str = "#eee", fg: str = "#222") -> str:
    """Return an inline-block HTML chip. Caller renders with unsafe_allow_html=True."""
    return (
        f'<span style="background:{bg};color:{fg};padding:2px 8px;'
        f'border-radius:10px;font-size:0.85em;margin-right:4px;'
        f'display:inline-block;">{html_escape(label)}</span>'
    )


def html_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
