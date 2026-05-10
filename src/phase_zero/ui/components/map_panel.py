"""Map panel: folium-based GCC AOR map with event pins.

v0.1 uses folium for ease and docs density; the v0.3 swap to pydeck is
mechanical (only this file changes; everything upstream stays the same).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import folium
import streamlit as st
from streamlit_folium import st_folium

from phase_zero.core.config import geo_path
from phase_zero.core.schema import IndicatorEvent
from phase_zero.core.theaters import Theater


# Theater color hints (matches config/theaters.yaml).
_THEATER_COLORS = {
    "EUCOM": "#1f77b4",
    "AFRICOM": "#8c564b",
    "CENTCOM": "#d62728",
    "INDOPACOM": "#2ca02c",
    "NORTHCOM": "#9467bd",
    "SOUTHCOM": "#ff7f0e",
}

_ALIGNMENT_COLORS = {
    "US_ALLIED": "#1f77b4",
    "ADVERSARY": "#d62728",
    "PARTNER": "#2ca02c",
    "NEUTRAL": "#7f7f7f",
    "NONSTATE": "#ff7f0e",
}


def render(
    events: Iterable[IndicatorEvent],
    *,
    height: int = 600,
    show_aor_overlay: bool = True,
) -> dict | None:
    events_list = list(events)
    fmap = folium.Map(location=[20.0, 0.0], zoom_start=2, tiles="cartodbpositron")

    if show_aor_overlay:
        _add_aor_overlay(fmap)

    cluster = folium.plugins.MarkerCluster(name="events").add_to(fmap)

    for ev in events_list:
        if ev.lat is None or ev.lon is None:
            continue
        color = _ALIGNMENT_COLORS.get(ev.actor_alignment.value, "#7f7f7f")
        popup = folium.Popup(
            html=_popup_html(ev),
            max_width=420,
        )
        folium.CircleMarker(
            location=[ev.lat, ev.lon],
            radius=6,
            color=color,
            fill=True,
            fill_opacity=0.7,
            popup=popup,
            tooltip=ev.headline[:120],
        ).add_to(cluster)

    folium.LayerControl().add_to(fmap)
    return st_folium(fmap, height=height, use_container_width=True, returned_objects=["last_object_clicked"])


def _add_aor_overlay(fmap: folium.Map) -> None:
    for fname in ("gcc_aor_land.geojson", "gcc_aor_maritime.geojson"):
        path: Path = geo_path(fname)
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue

        def _style(feat):
            theater = (feat.get("properties") or {}).get("theater") or "GLOBAL"
            return {
                "fillColor": _THEATER_COLORS.get(theater, "#cccccc"),
                "color": _THEATER_COLORS.get(theater, "#aaaaaa"),
                "weight": 1,
                "fillOpacity": 0.08,
            }

        folium.GeoJson(
            data,
            name=f"AOR ({fname.replace('.geojson','')})",
            style_function=_style,
            tooltip=folium.GeoJsonTooltip(fields=["theater"]) if data.get("features") else None,
        ).add_to(fmap)


def _popup_html(ev: IndicatorEvent) -> str:
    chips = ", ".join(sorted(x.value for x in ev.dime_fil)) or "—"
    nids = ", ".join(l.narrative_id for l in ev.narrative_links) or "—"
    src_links = "<br>".join(
        f'<a href="{s.url}" target="_blank">{s.name}</a> · {s.tier.value}' if s.url
        else f"{s.name} · {s.tier.value}"
        for s in ev.sources
    )
    return (
        f"<b>{_html_escape(ev.headline)}</b><br>"
        f"<i>{ev.datetime_event.strftime('%Y-%m-%d')}</i> · "
        f"<code>{ev.event_subcategory}</code> · {ev.theater.value}<br>"
        f"<small><b>Actor:</b> {ev.actor_primary.canonical_id} "
        f"({ev.actor_alignment.value})</small><br>"
        f"<small><b>DIME-FIL:</b> {chips}</small><br>"
        f"<small><b>Narratives:</b> {nids}</small><br>"
        f"<hr><small>{src_links}</small>"
    )


def _html_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
