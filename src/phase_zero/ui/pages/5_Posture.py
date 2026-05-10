"""Posture page — current open posture facts grouped by actor + theater."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from phase_zero.services.posture import by_actor_and_theater, current
from phase_zero.storage.base import build_repository


st.set_page_config(layout="wide")
st.title("Posture")
st.caption(
    "Open-source-observed posture, derived from the event stream. "
    "Imagery and AIS adapters (scaffolded in `_imagery/` and `_ais/`) "
    "extend this layer in v0.4+. Treat absent posture as 'not observed', "
    "not 'absent'."
)


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()

facts = current(repo)
if not facts:
    st.info(
        "No open posture facts yet. Run `phase-zero ingest` and "
        "`phase-zero posture-rebuild` to populate.",
        icon="ℹ️",
    )
else:
    rows = []
    for f in facts:
        rows.append(
            {
                "Actor": f.actor.canonical_id,
                "Theater": f.theater.value,
                "Fact type": f.fact_type.value,
                "Country": f.country_iso3 or "—",
                "Valid from": f.valid_from.strftime("%Y-%m-%d"),
                "Confidence": f"{f.confidence:.2f}",
                "Source events": len(f.derived_from_event_ids),
            }
        )
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    grouped = by_actor_and_theater(facts)
    st.markdown("### By actor / theater")
    for (actor, theater), facts_in_group in sorted(grouped.items()):
        with st.expander(f"{actor} / {theater} — {len(facts_in_group)} facts"):
            for f in facts_in_group:
                st.markdown(
                    f"- **{f.fact_type.value}** "
                    f"`since {f.valid_from.strftime('%Y-%m-%d')}` "
                    f"value=`{f.value}`"
                )
