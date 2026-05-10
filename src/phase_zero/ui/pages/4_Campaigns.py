"""Campaigns page — SEED + CONFIRMED campaigns and their linked events.

The SUGGESTED-campaign review queue is a v0.2 feature; the page shows a
placeholder tab so the affordance is visible even before clustering
ships.
"""
from __future__ import annotations

import streamlit as st

from phase_zero.core.schema import CampaignSourceStatus
from phase_zero.services.campaigns import list_with_events
from phase_zero.services.events import EventQuery, search
from phase_zero.storage.base import build_repository


st.set_page_config(layout="wide")
st.title("Campaigns")
st.caption(
    "**SEED** campaigns are analyst-asserted (config/campaigns_seed.yaml). "
    "**CONFIRMED** campaigns originated as SUGGESTED and were approved. "
    "Auto-suggested campaigns sit in the review queue until confirmed."
)


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()

confirmed_tab, queue_tab = st.tabs(["Active campaigns", "Review queue (v0.2)"])

with confirmed_tab:
    window_days = st.slider("Window (days)", 7, 365, 90)
    recent = search(repo, EventQuery(days=window_days, limit=10_000))
    summaries = list_with_events(repo, recent)
    for s in summaries:
        c = s.campaign
        if c.source_status not in (CampaignSourceStatus.SEED, CampaignSourceStatus.CONFIRMED):
            continue
        with st.container(border=True):
            st.markdown(f"### {c.name}  ({c.source_status.value})")
            st.caption(c.description)
            cols = st.columns(4)
            with cols[0]:
                st.metric("Events", s.event_count)
            with cols[1]:
                st.caption("Actor:")
                st.markdown(f"**{c.actor_primary.canonical_id}**")
            with cols[2]:
                st.caption("Targets:")
                for t in c.actor_targets:
                    st.markdown(f"- {t.canonical_id}")
            with cols[3]:
                st.caption("Theaters:")
                for t in c.theaters:
                    st.markdown(f"- {t.value}")
            if s.matched_events:
                with st.expander(f"Linked events ({len(s.matched_events)})"):
                    for ev in s.matched_events[:50]:
                        st.markdown(
                            f"- {ev.datetime_event.strftime('%Y-%m-%d')} · "
                            f"`{ev.event_subcategory}` · {ev.headline[:120]}"
                        )

with queue_tab:
    st.info(
        "Auto-suggested campaigns produced by ingest-side clustering "
        "land here for analyst review before being CONFIRMED. The "
        "clustering engine ships in v0.2.",
        icon="ℹ️",
    )
