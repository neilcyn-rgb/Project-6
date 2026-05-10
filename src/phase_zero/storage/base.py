"""Repository Protocol and factory.

The Protocol pins the contract every UI / service / ingest module relies
on. Switching backends is selecting an implementation by env var. No
caller imports a concrete repository — everyone goes through
`build_repository()`.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Protocol, runtime_checkable

from phase_zero.core.schema import (
    Campaign,
    IndicatorEvent,
    Narrative,
    NarrativeLink,
    PostureFact,
    Theater,
)


@dataclass(frozen=True)
class EventFilter:
    theaters: tuple[Theater, ...] | None = None
    actor_alignments: tuple[str, ...] | None = None
    subcategories: tuple[str, ...] | None = None
    dime_fil_any: tuple[str, ...] | None = None
    narrative_ids: tuple[str, ...] | None = None
    campaign_ids: tuple[str, ...] | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    geo_precision_in: tuple[str, ...] | None = None  # e.g. ("POINT", "CITY", "ADMIN1")
    text_search: str | None = None
    limit: int = 500
    offset: int = 0


@dataclass(frozen=True)
class IngestRunRecord:
    source: str
    run_started: datetime
    run_finished: datetime | None
    items_fetched: int = 0
    items_translated: int = 0
    items_normalized: int = 0
    items_failed_translate: int = 0
    items_failed_normalize: int = 0
    error_summary: str | None = None


@runtime_checkable
class Repository(Protocol):
    """Operations that the rest of the system depends on."""

    # ─── Events ─────────────────────────────────────────────────────────
    def upsert_event(self, event: IndicatorEvent) -> bool:
        """Insert or merge by dedup_hash. Return True if newly inserted."""

    def get_event(self, event_id: str) -> IndicatorEvent | None: ...

    def find_by_dedup_hash(self, dedup_hash: str) -> IndicatorEvent | None: ...

    def search_events(self, f: EventFilter) -> list[IndicatorEvent]: ...

    def update_event_translation(
        self,
        event_id: str,
        *,
        translated_text: str | None,
        translated_summary: str | None,
        translation_provider: str | None,
        translation_quality: float | None,
    ) -> None:
        """Patch translation columns on an existing event without re-upserting."""

    # ─── Narratives ─────────────────────────────────────────────────────
    def list_narratives(self) -> list[Narrative]: ...

    def upsert_narrative(self, n: Narrative) -> None: ...

    def link_event_to_narrative(
        self,
        event_id: str,
        link: NarrativeLink,
    ) -> None: ...

    # ─── Campaigns ─────────────────────────────────────────────────────
    def list_campaigns(self) -> list[Campaign]: ...

    def upsert_campaign(self, c: Campaign) -> None: ...

    def link_event_to_campaign(self, event_id: str, campaign_id: str) -> None: ...

    # ─── Posture (bitemporal) ──────────────────────────────────────────
    def record_posture_fact(self, fact: PostureFact) -> None:
        """Apply SCD-2 reconciliation: if an active fact for the same
        (actor, fact_type, theater, country) exists with valid_from earlier
        than this one, it is closed by setting valid_to."""

    def current_posture_facts(
        self,
        *,
        theaters: Iterable[Theater] | None = None,
        as_of: datetime | None = None,
    ) -> list[PostureFact]: ...

    # ─── Observability ─────────────────────────────────────────────────
    def record_ingest_run(self, run: IngestRunRecord) -> None: ...

    def recent_ingest_runs(self, *, limit: int = 100) -> list[IngestRunRecord]: ...

    # ─── Lifecycle ─────────────────────────────────────────────────────
    def healthcheck(self) -> bool: ...


def build_repository() -> Repository:
    """Construct the configured Repository implementation.

    Reads PHASE_ZERO_STORAGE (postgres | duckdb) and DATABASE_URL.
    """
    backend = os.environ.get("PHASE_ZERO_STORAGE", "postgres").lower()
    if backend == "postgres":
        from phase_zero.storage.postgis_repo import PostgisRepository

        url = os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg://phasezero:phasezero@localhost:5432/phasezero",
        )
        return PostgisRepository(url=url)
    if backend == "duckdb":
        from phase_zero.storage.duckdb_repo import DuckDBRepository

        path = os.environ.get("DUCKDB_PATH", "data/phase_zero.duckdb")
        return DuckDBRepository(path=path)
    raise ValueError(f"unknown PHASE_ZERO_STORAGE={backend!r}")
