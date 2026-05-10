"""Non-geo events side panel.

Renders events whose `geo_precision` is UNKNOWN/REGION/COUNTRY — info-ops,
cyber, lawfare, and diplomatic-readout events that don't have a clean
lat/lon. Without this panel they're invisible on a map-first page;
with it, they're explicitly visible without faking pin precision.
"""
from __future__ import annotations

from typing import Iterable

import streamlit as st

from phase_zero.core.schema import IndicatorEvent


def render(events: Iterable[IndicatorEvent], *, title: str = "Non-geo events") -> None:
    events_list = list(events)
    st.subheader(f"{title} ({len(events_list)})")
    if not events_list:
        st.caption("No matching non-geo events in this filter window.")
        return
    for ev in events_list[:50]:
        with st.expander(f"{ev.headline[:120]} — {ev.actor_primary.canonical_id}"):
            st.markdown(f"**Date:** {ev.datetime_event.strftime('%Y-%m-%d')}")
            st.markdown(f"**Subcategory:** `{ev.event_subcategory}`")
            st.markdown(f"**Theater:** `{ev.theater.value}`")
            st.markdown(f"**Geo precision:** `{ev.geo_precision.value}`")
            chips = ", ".join(sorted(x.value for x in ev.dime_fil)) or "—"
            st.markdown(f"**DIME-FIL:** {chips}")
            if ev.narrative_links:
                nids = ", ".join(l.narrative_id for l in ev.narrative_links)
                st.markdown(f"**Narratives:** {nids}")
            st.write(ev.summary or ev.headline)
            for src in ev.sources:
                if src.url:
                    st.markdown(f"- [{src.name}]({src.url}) — {src.tier.value}")
                else:
                    st.markdown(f"- {src.name} — {src.tier.value}")
