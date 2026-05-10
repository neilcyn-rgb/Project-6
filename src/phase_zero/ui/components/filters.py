"""Sidebar filter widgets shared across pages."""
from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.taxonomy import all_subcategories
from phase_zero.core.theaters import Theater
from phase_zero.services.events import EventQuery


@dataclass(frozen=True)
class FilterState:
    theater: Theater | None
    actor_alignments: tuple[str, ...]
    subcategories: tuple[str, ...]
    dime_fil_any: tuple[str, ...]
    days: int
    text_search: str | None


def render_sidebar(*, default_days: int = 30) -> FilterState:
    st.sidebar.header("Filters")

    theater_options = ["(any)"] + [t.value for t in Theater if t != Theater.GLOBAL]
    theater_str = st.sidebar.selectbox("Theater", theater_options, index=0)
    theater = Theater(theater_str) if theater_str != "(any)" else None

    alignment_options = ["US_ALLIED", "ADVERSARY", "PARTNER", "NEUTRAL", "NONSTATE"]
    alignments = tuple(
        st.sidebar.multiselect("Actor alignment", alignment_options, default=[])
    )

    subcategories = tuple(
        st.sidebar.multiselect("Event subcategory", all_subcategories(), default=[])
    )

    dime_fil_any = tuple(
        st.sidebar.multiselect(
            "DIME-FIL element (any)",
            [e.value for e in DimeFilElement],
            default=[],
        )
    )

    days = st.sidebar.slider("Window (days)", min_value=1, max_value=180, value=default_days)
    text_search = st.sidebar.text_input("Text search", value="").strip() or None

    return FilterState(
        theater=theater,
        actor_alignments=alignments,
        subcategories=subcategories,
        dime_fil_any=dime_fil_any,
        days=days,
        text_search=text_search,
    )


def to_query(state: FilterState, *, geo_only: bool = False, non_geo_only: bool = False, limit: int = 1000) -> EventQuery:
    return EventQuery(
        theater=state.theater,
        actor_alignments=state.actor_alignments or None,
        subcategories=state.subcategories or None,
        dime_fil_any=state.dime_fil_any or None,
        days=state.days,
        text_search=state.text_search,
        limit=limit,
        geo_only=geo_only,
        non_geo_only=non_geo_only,
    )
