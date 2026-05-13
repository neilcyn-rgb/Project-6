"""Original / translated text toggle with machine-translation provenance.

Translation quality and provider are surfaced so analysts can judge the
fidelity of non-English source coverage. Original `raw_text` is always
retained on the event; this component never silently substitutes
machine text for the original.
"""
from __future__ import annotations

import streamlit as st

from phase_zero.core.schema import IndicatorEvent
from phase_zero.ui.theme import chip_html


def render(event: IndicatorEvent) -> None:
    """Render a 2-column original/translated layout for this event."""
    cols = st.columns(2)
    with cols[0]:
        _header("Original", lang=event.raw_language)
        st.write(event.summary or event.headline)
        if event.raw_text and event.raw_text != event.summary:
            with st.expander("Full raw text"):
                st.text(event.raw_text)
    with cols[1]:
        if event.translated_text:
            badge_html = _translated_badge(event)
            st.markdown(f"### Translated &nbsp; {badge_html}", unsafe_allow_html=True)
            st.write(event.translated_summary or event.translated_text)
        else:
            _header("Translated")
            st.caption(
                "Source language is English; no translation needed."
                if event.raw_language == "en"
                else "No translation stored. Run `phase-zero translate-batch` to populate."
            )


def _header(title: str, *, lang: str | None = None) -> None:
    suffix = f" &nbsp; {chip_html(lang)}" if lang and lang != "en" else ""
    st.markdown(f"### {title}{suffix}", unsafe_allow_html=True)


def _translated_badge(event: IndicatorEvent) -> str:
    quality_str = (
        f"q={event.translation_quality:.2f}"
        if event.translation_quality is not None
        else "q=?"
    )
    provider = event.translation_provider or "machine"
    return chip_html(f"machine-translated · {provider} · {quality_str}", bg="#ffd")
