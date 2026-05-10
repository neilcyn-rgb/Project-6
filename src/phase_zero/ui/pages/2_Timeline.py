"""Timeline page — recent events ordered chronologically."""
from __future__ import annotations

import streamlit as st

from phase_zero.services.timeline import timeline
from phase_zero.storage.base import build_repository
from phase_zero.ui.components.filters import render_sidebar, to_query


st.set_page_config(layout="wide")
st.title("Timeline")


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()
state = render_sidebar()

events = timeline(repo, to_query(state))
st.caption(f"{len(events)} events in window")

for ev in events[:200]:
    chips = " · ".join(sorted(x.value for x in ev.dime_fil)) or "—"
    nids = " · ".join(l.narrative_id for l in ev.narrative_links) or "—"
    with st.container(border=True):
        st.markdown(
            f"**{ev.datetime_event.strftime('%Y-%m-%d')}** · "
            f"`{ev.event_subcategory}` · `{ev.theater.value}` · "
            f"`{ev.actor_alignment.value}`"
        )
        st.markdown(f"### {ev.headline}")
        if ev.summary:
            st.write(ev.summary[:600])
        st.caption(f"DIME-FIL: {chips}  ·  Narratives: {nids}  ·  Actor: {ev.actor_primary.canonical_id}")
