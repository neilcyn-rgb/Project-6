"""Narratives page — seed narratives + per-narrative event/actor/theater counts."""
from __future__ import annotations

import streamlit as st

from phase_zero.core.schema import NarrativeSourceStatus
from phase_zero.services.events import EventQuery, search
from phase_zero.services.narratives import list_with_counts
from phase_zero.storage.base import build_repository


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
    n = s.narrative
    badge = "🌱 SEED" if n.source_status == NarrativeSourceStatus.SEED else "🔬 DERIVED"
    with st.container(border=True):
        st.markdown(f"### {n.name}  {badge}")
        st.caption(n.description)
        cols = st.columns(4)
        with cols[0]:
            st.metric("Events", s.event_count)
        with cols[1]:
            top = sorted(s.actor_iso3_counts.items(), key=lambda x: x[1], reverse=True)[:3]
            st.caption("Top actors:")
            for iso, count in top:
                st.markdown(f"- {iso}: {count}")
        with cols[2]:
            top_t = sorted(s.theater_counts.items(), key=lambda x: x[1], reverse=True)[:3]
            st.caption("Top theaters:")
            for t, count in top_t:
                st.markdown(f"- {t}: {count}")
        with cols[3]:
            st.caption("Aligned actors:")
            for a in n.aligned_actors[:5]:
                st.markdown(f"- {a.canonical_id}")
