"""Map page — landing view.

Folium map of geo-able events + AOR overlays + a non-geo events side
panel. Filters in the sidebar drive both populations. Posture overlay
toggle reveals current open PostureFact rows as a separate layer.
"""
from __future__ import annotations

import streamlit as st

from phase_zero.services.map_view import map_view
from phase_zero.services.posture import current as current_posture
from phase_zero.storage.base import build_repository
from phase_zero.ui.components.filters import render_sidebar, to_query
from phase_zero.ui.components.map_panel import render as render_map
from phase_zero.ui.components.non_geo_panel import render as render_non_geo


st.set_page_config(layout="wide")
st.title("Map")
st.caption(
    "Geo-located events with AOR overlays. Non-geo events (info-ops, "
    "cyber, lawfare, diplomatic readouts without a clean lat/lon) appear "
    "in the right-hand panel."
)
st.warning(
    "AOR boundaries are approximate. UCP boundaries — particularly maritime — "
    "are not published as a clean public shapefile. Treat polygon overlays "
    "as visualization aids, not authoritative cartography.",
    icon="⚠️",
)


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()
state = render_sidebar()
show_posture = st.sidebar.checkbox("Show posture overlay", value=False)

main, side = st.columns([3, 1])

with main:
    data = map_view(repo, to_query(state, geo_only=True))
    st.caption(f"{len(data.geo_events)} geo-located events in window")
    posture_facts = (
        current_posture(repo, theaters=[state.theater] if state.theater else None)
        if show_posture
        else None
    )
    render_map(data.geo_events, posture_facts=posture_facts)

with side:
    non_geo = map_view(repo, to_query(state, non_geo_only=True))
    render_non_geo(non_geo.non_geo_events)
