"""DIME-FIL chip row.

Renders a set of DIME-FIL elements as inline pastel chips. Used in
event-detail panels, timeline cards, and (optionally) the non-geo
events panel.
"""
from __future__ import annotations

from collections.abc import Iterable

import streamlit as st

from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.ui.theme import DIME_FIL_COLORS, chip_html


def render(elements: Iterable[DimeFilElement], *, empty_label: str = "—") -> None:
    """Render chips inline. Caller is responsible for any surrounding label."""
    elements_sorted = sorted(set(elements), key=lambda e: e.value)
    if not elements_sorted:
        st.markdown(empty_label)
        return
    chips = "".join(
        chip_html(e.value, bg=DIME_FIL_COLORS.get(e, "#eee")) for e in elements_sorted
    )
    st.markdown(chips, unsafe_allow_html=True)


def as_html(elements: Iterable[DimeFilElement]) -> str:
    """Return chip HTML for embedding inside popups or other HTML contexts."""
    elements_sorted = sorted(set(elements), key=lambda e: e.value)
    if not elements_sorted:
        return ""
    return "".join(chip_html(e.value, bg=DIME_FIL_COLORS.get(e, "#eee")) for e in elements_sorted)
