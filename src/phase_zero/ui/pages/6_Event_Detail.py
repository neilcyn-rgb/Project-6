"""Event Detail page — drill-down view with translation toggle."""
from __future__ import annotations

import streamlit as st

from phase_zero.services.events import get
from phase_zero.storage.base import build_repository


st.set_page_config(layout="wide")
st.title("Event Detail")


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()

event_id = st.text_input(
    "Event ID",
    value=st.session_state.get("selected_event_id", ""),
)
if not event_id:
    st.info("Enter an event_id (UUID) to inspect, or click an event from another page.")
    st.stop()

event = get(repo, event_id)
if event is None:
    st.warning("Event not found.")
    st.stop()

st.subheader(event.headline)
st.caption(
    f"{event.datetime_event.strftime('%Y-%m-%d')} · "
    f"`{event.event_subcategory}` · `{event.theater.value}` · "
    f"`{event.actor_alignment.value}` · `{event.geo_precision.value}` · "
    f"confidence={event.confidence:.2f} · corroboration={event.corroboration_count}"
)

cols = st.columns(2)
with cols[0]:
    st.markdown("### Original")
    st.write(event.summary or event.headline)
with cols[1]:
    if event.translated_text:
        st.markdown(
            f"### Translated  "
            f"<span style='background:#ffd; padding:2px 6px; border-radius:4px;'>"
            f"machine-translated · quality={event.translation_quality:.2f if event.translation_quality else 0.0}"
            f"</span>",
            unsafe_allow_html=True,
        )
        st.write(event.translated_summary or event.translated_text)
    else:
        st.markdown("### Translated")
        st.caption("Source language is English; no translation.")

st.markdown("### DIME-FIL")
chips = ", ".join(sorted(x.value for x in event.dime_fil)) or "—"
st.write(chips)

st.markdown("### Narratives")
if event.narrative_links:
    for link in event.narrative_links:
        st.markdown(
            f"- `{link.narrative_id}` · stance=`{link.stance.value}` · "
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
    if src.url:
        st.markdown(f"- [{src.name}]({src.url}) · {src.tier.value} · "
                    f"retrieved {src.retrieved_at.strftime('%Y-%m-%d %H:%M')}")
    else:
        st.markdown(f"- {src.name} · {src.tier.value}")
