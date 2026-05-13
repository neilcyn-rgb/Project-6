"""Event-detail drawer.

Full event view used by:
  - Event Detail page (full-width)
  - Inline expanders on other pages (compact mode)

Compact mode trims the "full sources" and "raw text" expanders so
multiple events can sit side-by-side without dominating the viewport.
"""
from __future__ import annotations

import streamlit as st

from phase_zero.core.schema import IndicatorEvent
from phase_zero.ui.components import dime_fil_chips, translation_toggle
from phase_zero.ui.theme import STANCE_BADGES


def render(event: IndicatorEvent, *, compact: bool = False) -> None:
    st.subheader(event.headline)
    st.caption(
        f"{event.datetime_event.strftime('%Y-%m-%d')} · "
        f"`{event.event_subcategory}` · `{event.theater.value}` · "
        f"`{event.actor_alignment.value}` · `{event.geo_precision.value}` · "
        f"confidence={event.confidence:.2f} · corroboration={event.corroboration_count}"
    )

    if not compact:
        translation_toggle.render(event)
    else:
        st.write(event.summary or event.headline)

    st.markdown("### DIME-FIL")
    dime_fil_chips.render(event.dime_fil)

    st.markdown("### Narratives")
    if event.narrative_links:
        for link in event.narrative_links:
            stance = STANCE_BADGES.get(link.stance, link.stance.value)
            st.markdown(
                f"- `{link.narrative_id}` · {stance} · "
                f"confidence={link.confidence:.2f} · matched={link.matched_pass}"
            )
    else:
        st.caption("No narrative links matched.")

    st.markdown("### Campaigns")
    if event.campaign_ids:
        for cid in event.campaign_ids:
            st.markdown(f"- `{cid}`")
    else:
        st.caption("Not linked to any seed campaign.")

    st.markdown("### Sources")
    for src in event.sources:
        retrieved = src.retrieved_at.strftime("%Y-%m-%d %H:%M")
        if src.url:
            st.markdown(
                f"- [{src.name}]({src.url}) · {src.tier.value} · retrieved {retrieved}"
            )
        else:
            st.markdown(f"- {src.name} · {src.tier.value} · retrieved {retrieved}")
