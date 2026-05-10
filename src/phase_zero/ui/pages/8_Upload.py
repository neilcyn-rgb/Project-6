"""Upload page — drag-and-drop CSV ingest."""
from __future__ import annotations

import structlog
import streamlit as st

from phase_zero.core.posture import derive_facts
from phase_zero.ingest.adapters.csv_upload import from_bytes
from phase_zero.ingest.geocode import build_geocoder
from phase_zero.ingest.translate import build_translator
from phase_zero.storage.base import build_repository

log = structlog.get_logger("ui.upload")


st.set_page_config(layout="wide")
st.title("Upload CSV")
st.caption(
    "Drop a CSV with at minimum the columns "
    "`headline`, `actor_primary_iso3`, `event_date`. Optional: "
    "`summary`, `country_iso3`, `place_name`, `target_iso3`, "
    "`suggested_subcategory`, `language`, `source_url`."
)


@st.cache_resource
def _repo():
    return build_repository()


uploaded = st.file_uploader("CSV file", type=["csv"], accept_multiple_files=False)
if uploaded is None:
    st.info("Awaiting upload.", icon="ℹ️")
    st.stop()

repo = _repo()
adapter = from_bytes(uploaded.read())

if st.button("Preview & ingest", type="primary"):
    translator = build_translator()
    geocoder = build_geocoder()

    n_normalized = 0
    n_failed = 0
    sample = []
    try:
        for raw in adapter.fetch(None):
            for parsed in adapter.parse(raw):
                try:
                    event = adapter.normalize(parsed)
                    repo.upsert_event(event)
                    for fact in derive_facts(event):
                        repo.record_posture_fact(fact)
                    n_normalized += 1
                    if len(sample) < 5:
                        sample.append(event)
                except Exception as exc:  # noqa: BLE001
                    n_failed += 1
                    log.warning("upload.normalize_failed", error=str(exc))
    except Exception as exc:  # noqa: BLE001
        st.error(f"Parse failed: {exc}")
        st.stop()

    st.success(f"Ingested {n_normalized} events. Failed: {n_failed}.")
    if sample:
        st.markdown("### Sample of ingested events")
        for ev in sample:
            st.markdown(
                f"- **{ev.headline}** — {ev.actor_primary.canonical_id} · "
                f"`{ev.event_subcategory}` · {ev.datetime_event.strftime('%Y-%m-%d')}"
            )
