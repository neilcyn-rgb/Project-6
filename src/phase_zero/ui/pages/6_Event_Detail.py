"""Event Detail page — drill-down view with translation toggle."""
from __future__ import annotations

import streamlit as st

from phase_zero.services.events import get
from phase_zero.storage.base import build_repository
from phase_zero.ui.components.detail_drawer import render as render_detail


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

render_detail(event)
