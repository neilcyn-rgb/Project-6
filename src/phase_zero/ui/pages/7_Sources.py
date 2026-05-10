"""Sources page — ingest health (traffic-light grid)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from phase_zero.ingest.registry import all_sources
from phase_zero.storage.base import build_repository


st.set_page_config(layout="wide")
st.title("Sources — ingest health")
st.caption(
    "Per-source last-run status. Without this view, a silently-broken "
    "scraper would degrade the dashboard for weeks before someone noticed."
)


@st.cache_resource
def _repo():
    return build_repository()


repo = _repo()

st.markdown("### Configured sources")
config_rows = []
for s in all_sources():
    config_rows.append({
        "Source": s.name,
        "Enabled": "✅" if s.enabled else "⛔",
        "Tier": s.tier.value,
        "Lang": s.language,
        "Cron": s.cron,
        "Adapter": s.adapter_module.split(".")[-1],
    })
st.dataframe(pd.DataFrame(config_rows), use_container_width=True, hide_index=True)

st.markdown("### Recent runs")
runs = repo.recent_ingest_runs(limit=200)
if not runs:
    st.info("No ingest runs yet. Run `phase-zero ingest` to populate.", icon="ℹ️")
else:
    rows = []
    for r in runs:
        ok = (r.error_summary is None) and (r.items_failed_normalize == 0) and (r.items_failed_translate == 0)
        rows.append({
            "Source": r.source,
            "Started": r.run_started.strftime("%Y-%m-%d %H:%M"),
            "Finished": r.run_finished.strftime("%Y-%m-%d %H:%M") if r.run_finished else "—",
            "Status": "🟢" if ok else ("🟡" if r.items_normalized > 0 else "🔴"),
            "Fetched": r.items_fetched,
            "Translated": r.items_translated,
            "Normalized": r.items_normalized,
            "Failed": r.items_failed_translate + r.items_failed_normalize,
            "Error": (r.error_summary or "")[:120],
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
