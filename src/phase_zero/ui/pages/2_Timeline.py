"""Timeline page — recent events ordered chronologically."""
from __future__ import annotations

import streamlit as st

from phase_zero.services.timeline import timeline
from phase_zero.storage.base import build_repository
from phase_zero.ui.components.filters import render_sidebar, to_query
from phase_zero.ui.components.timeline_panel import render as render_timeline


st.set_page_config(layout="wide")
st.title("Timeline")


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()
state = render_sidebar()

events = timeline(repo, to_query(state))
render_timeline(events)
