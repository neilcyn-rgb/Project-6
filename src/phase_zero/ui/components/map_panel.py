"""Map panel: folium-based GCC AOR map with event pins.

v0.1 uses folium for ease and docs density; the v0.3 swap to pydeck is
mechanical (only this file changes; everything upstream stays the same).
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium

from phase_zero.core.config import geo_path
from phase_zero.core.schema import IndicatorEvent, PostureFact
from phase_zero.ui.components import dime_fil_chips, posture_layer
from phase_zero.ui.theme import ALIGNMENT_COLORS, THEATER_COLORS, html_escape


def render(
    events: Iterable[IndicatorEvent],
    *,
    posture_facts: Iterable[PostureFact] | None = None,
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
        color = ALIGNMENT_COLORS.get(ev.actor_alignment.value, "#7f7f7f")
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

    if posture_facts is not None:
        posture_layer.add_to(fmap, posture_facts)

    folium.LayerControl().add_to(fmap)
    return st_folium(
        fmap,
        height=height,
        use_container_width=True,
        returned_objects=["last_object_clicked"],
    )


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
                "fillColor": THEATER_COLORS.get(theater, "#cccccc"),
                "color": THEATER_COLORS.get(theater, "#aaaaaa"),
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
    chip_row = dime_fil_chips.as_html(ev.dime_fil) or "—"
    nids = ", ".join(l.narrative_id for l in ev.narrative_links) or "—"
    src_links = "<br>".join(
        f'<a href="{html_escape(s.url)}" target="_blank">{html_escape(s.name)}</a> · {s.tier.value}'
        if s.url
        else f"{html_escape(s.name)} · {s.tier.value}"
        for s in ev.sources
    )
    return (
        f"<b>{html_escape(ev.headline)}</b><br>"
        f"<i>{ev.datetime_event.strftime('%Y-%m-%d')}</i> · "
        f"<code>{ev.event_subcategory}</code> · {ev.theater.value}<br>"
        f"<small><b>Actor:</b> {html_escape(ev.actor_primary.canonical_id)} "
        f"({ev.actor_alignment.value})</small><br>"
        f"<small><b>DIME-FIL:</b></small> {chip_row}<br>"
        f"<small><b>Narratives:</b> {html_escape(nids)}</small><br>"
        f"<hr><small>{src_links}</small>"
    )
