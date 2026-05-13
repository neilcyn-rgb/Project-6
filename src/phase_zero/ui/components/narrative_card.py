"""Single-narrative card.

Renders a Narrative + its rolling counts as a bordered card with:
  - source-status badge (SEED / DERIVED / MERGED)
  - description
  - event count, top actors, top theaters, aligned actors

Caller iterates a list of `NarrativeSummary` from
`services.narratives.list_with_counts`.
"""
from __future__ import annotations

import streamlit as st

from phase_zero.services.narratives import NarrativeSummary
from phase_zero.ui.theme import NARRATIVE_STATUS_BADGES


def render(summary: NarrativeSummary, *, top_n: int = 3) -> None:
    n = summary.narrative
    badge = NARRATIVE_STATUS_BADGES.get(n.source_status, n.source_status.value)
    with st.container(border=True):
        st.markdown(f"### {n.name}  {badge}")
        st.caption(n.description)
        cols = st.columns(4)
        with cols[0]:
            st.metric("Events", summary.event_count)
        with cols[1]:
            st.caption("Top actors:")
            top_actors = sorted(
                summary.actor_iso3_counts.items(), key=lambda x: x[1], reverse=True
            )[:top_n]
            if not top_actors:
                st.markdown("—")
            for iso, count in top_actors:
                st.markdown(f"- {iso}: {count}")
        with cols[2]:
            st.caption("Top theaters:")
            top_theaters = sorted(
                summary.theater_counts.items(), key=lambda x: x[1], reverse=True
            )[:top_n]
            if not top_theaters:
                st.markdown("—")
            for theater, count in top_theaters:
                st.markdown(f"- {theater}: {count}")
        with cols[3]:
            st.caption("Aligned actors:")
            if not n.aligned_actors:
                st.markdown("—")
            for a in n.aligned_actors[:5]:
                st.markdown(f"- {a.canonical_id}")
