"""Folium posture overlay.

Builds a `FeatureGroup` of currently-open `PostureFact` rows for the
map. Toggled by a LayerControl so events and posture can be viewed
together or separately.

v0.2 will expand styling: fact-type → symbol, valid-from age → opacity.
v0.1 uses simple colored circles distinct from event pins.
"""
from __future__ import annotations

from collections.abc import Iterable

import folium

from phase_zero.core.schema import PostureFact, PostureFactType


# Distinct from event-pin alignment palette — posture is state, not events.
_FACT_TYPE_COLORS: dict[PostureFactType, str] = {
    PostureFactType.BASE_ACTIVE: "#1f77b4",
    PostureFactType.FORCES_ROTATION: "#17becf",
    PostureFactType.EXERCISE_ONGOING: "#9467bd",
    PostureFactType.AGREEMENT_IN_FORCE: "#2ca02c",
    PostureFactType.FONOP_CADENCE_30D: "#ff7f0e",
    PostureFactType.ADIZ_INCURSION_RATE: "#d62728",
    PostureFactType.DEPLOYMENT: "#8c564b",
}


def add_to(fmap: folium.Map, facts: Iterable[PostureFact], *, layer_name: str = "Posture") -> None:
    """Add open posture facts to the map as a toggleable FeatureGroup."""
    facts_list = [f for f in facts if f.valid_to is None]
    fg = folium.FeatureGroup(name=f"{layer_name} ({len(facts_list)})", show=False)
    for fact in facts_list:
        if fact.lat is None or fact.lon is None:
            continue
        color = _FACT_TYPE_COLORS.get(fact.fact_type, "#7f7f7f")
        popup = folium.Popup(html=_popup_html(fact), max_width=380)
        folium.CircleMarker(
            location=[fact.lat, fact.lon],
            radius=8,
            color=color,
            fill=True,
            fill_opacity=0.35,
            weight=2,
            popup=popup,
            tooltip=f"{fact.actor.canonical_id} · {fact.fact_type.value}",
        ).add_to(fg)
    fg.add_to(fmap)


def _popup_html(fact: PostureFact) -> str:
    value_lines = "<br>".join(f"<code>{k}</code>: {v}" for k, v in fact.value.items())
    subject = fact.subject.canonical_id if fact.subject else "—"
    return (
        f"<b>{fact.fact_type.value}</b><br>"
        f"Actor: <b>{fact.actor.canonical_id}</b> · Subject: {subject}<br>"
        f"Theater: {fact.theater.value} · Country: {fact.country_iso3 or '—'}<br>"
        f"Valid from: {fact.valid_from.strftime('%Y-%m-%d')}<br>"
        f"Confidence: {fact.confidence:.2f} · "
        f"from {len(fact.derived_from_event_ids)} event(s)"
        + (f"<hr>{value_lines}" if value_lines else "")
    )
