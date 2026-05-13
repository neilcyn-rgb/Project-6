"""Timeline panel: chronologically-ordered event list.

Sets state so a click on an event jumps to the Event Detail page with
`selected_event_id` preset.
"""
from __future__ import annotations

from collections.abc import Iterable

import streamlit as st

from phase_zero.core.schema import IndicatorEvent
from phase_zero.ui.components import dime_fil_chips


def render(events: Iterable[IndicatorEvent], *, limit: int = 200) -> None:
    events_list = list(events)
    st.caption(f"{len(events_list)} events in window")
    for ev in events_list[:limit]:
        with st.container(border=True):
            st.markdown(
                f"**{ev.datetime_event.strftime('%Y-%m-%d')}** · "
                f"`{ev.event_subcategory}` · `{ev.theater.value}` · "
                f"`{ev.actor_alignment.value}`"
            )
            st.markdown(f"### {ev.headline}")
            if ev.summary:
                st.write(ev.summary[:600])
            row1, row2 = st.columns([2, 1])
            with row1:
                dime_fil_chips.render(ev.dime_fil)
            with row2:
                st.caption(f"Actor: {ev.actor_primary.canonical_id}")
            if ev.narrative_links:
                st.caption(
                    "Narratives: " + ", ".join(l.narrative_id for l in ev.narrative_links)
                )
