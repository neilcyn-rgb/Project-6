"""Narratives page — seed narratives + per-narrative event/actor/theater counts."""
from __future__ import annotations

import streamlit as st

from phase_zero.services.events import EventQuery, search
from phase_zero.services.narratives import list_with_counts
from phase_zero.storage.base import build_repository
from phase_zero.ui.components.narrative_card import render as render_card


st.set_page_config(layout="wide")
st.title("Narratives")
st.caption(
    "**SEED** narratives are analyst-curated (config/narratives_seed.yaml). "
    "**DERIVED** narratives are produced by clustering and labeled "
    "explicitly so they're never silently treated as authoritative."
)


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()

window_days = st.sidebar.slider("Window (days)", 7, 180, 30)
recent = search(repo, EventQuery(days=window_days, limit=10_000))
summaries = list_with_counts(repo, recent)
summaries.sort(key=lambda s: s.event_count, reverse=True)

for s in summaries:
    render_card(s)
