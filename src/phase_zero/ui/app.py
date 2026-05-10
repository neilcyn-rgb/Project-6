"""Streamlit app entrypoint.

Run with:
    streamlit run src/phase_zero/ui/app.py

Other pages live under `ui/pages/` and are auto-discovered by Streamlit's
multipage convention.
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Phase Zero Indications",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)


def _render_landing() -> None:
    st.title("Phase Zero Indications & Narrative-Mapping")
    st.markdown(
        """
        Open-source tracking of "Phase Zero" shaping operations across all
        six geographic combatant command (GCC) AORs. All-actor coverage:
        US/allied, adversary, partner.

        ### Pages
        - **Map** — geo-located events with theater filtering and a
          parallel non-geo events panel.
        - **Timeline** — recent activity ordered chronologically.
        - **Narratives** — recurring talking points; seed-curated and
          data-derived clusters distinguished.
        - **Campaigns** — coordinated event bundles; SEED + CONFIRMED
          surface here, SUGGESTED lives in the review queue.
        - **Posture** — current state by actor + theater (bitemporal).
        - **Sources** — ingest health grid.
        - **Upload** — drag-and-drop CSV.

        ### Honesty
        - Narratives, campaigns, and AOR boundaries are labeled as
          **seed**, **derived**, **suggested**, or **approximate**
          where relevant. Don't treat clustering or polygon
          approximations as authoritative.
        - Translated text is always shown alongside an
          original-language toggle on event detail.
        """
    )

    cols = st.columns(3)
    with cols[0]:
        st.metric("Schema version", _schema_version())
    with cols[1]:
        st.metric("Storage", _storage_backend())
    with cols[2]:
        st.metric("Translator", _translator_backend())


def _schema_version() -> str:
    from phase_zero.core.schema import SCHEMA_VERSION
    return SCHEMA_VERSION


def _storage_backend() -> str:
    import os
    return os.environ.get("PHASE_ZERO_STORAGE", "postgres")


def _translator_backend() -> str:
    import os
    return os.environ.get("PHASE_ZERO_TRANSLATOR", "argos")


_render_landing()
