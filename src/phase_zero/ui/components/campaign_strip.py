"""Single-campaign strip.

Renders a Campaign + its linked events as a bordered card with:
  - source-status badge (SEED / CONFIRMED / SUGGESTED)
  - description
  - event count, primary actor, targets, theaters
  - expandable list of linked events

The badge color and label matter — SUGGESTED campaigns must never read
the same as CONFIRMED ones. Falsely declaring a coordinated campaign is
a worse error than missing one.
"""
from __future__ import annotations

import streamlit as st

from phase_zero.services.campaigns import CampaignSummary
from phase_zero.ui.theme import CAMPAIGN_STATUS_BADGES


def render(summary: CampaignSummary, *, max_events_shown: int = 50) -> None:
    c = summary.campaign
    badge = CAMPAIGN_STATUS_BADGES.get(c.source_status, c.source_status.value)
    with st.container(border=True):
        st.markdown(f"### {c.name}  {badge}")
        st.caption(c.description)
        cols = st.columns(4)
        with cols[0]:
            st.metric("Events", summary.event_count)
        with cols[1]:
            st.caption("Actor:")
            st.markdown(f"**{c.actor_primary.canonical_id}**")
        with cols[2]:
            st.caption("Targets:")
            if not c.actor_targets:
                st.markdown("—")
            for t in c.actor_targets:
                st.markdown(f"- {t.canonical_id}")
        with cols[3]:
            st.caption("Theaters:")
            if not c.theaters:
                st.markdown("—")
            for theater in c.theaters:
                st.markdown(f"- {theater.value}")
        if summary.matched_events:
            with st.expander(f"Linked events ({len(summary.matched_events)})"):
                for ev in summary.matched_events[:max_events_shown]:
                    st.markdown(
                        f"- {ev.datetime_event.strftime('%Y-%m-%d')} · "
                        f"`{ev.event_subcategory}` · {ev.headline[:120]}"
                    )
