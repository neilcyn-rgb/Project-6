"""DuckDB Repository — local-file fallback / portability forcing function.

v0.1 status: STUB. The Repository Protocol is satisfied (every method is
present and raises a clear `NotImplementedError`) so the dependency graph
compiles and tests can import this module. Filling in the DuckDB
backend is a v0.2 task tracked in PLAN.md.

Why we ship the stub now: to keep the swap-by-config promise honest.
The day Postgres-specific SQL leaks into `services/`, the duckdb path's
parity tests will fail loudly even before a full DuckDB implementation
exists.
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from phase_zero.core.schema import (
    Campaign,
    IndicatorEvent,
    Narrative,
    NarrativeLink,
    PostureFact,
    Theater,
)
from phase_zero.storage.base import EventFilter, IngestRunRecord


class DuckDBRepository:
    """v0.1 stub. All methods raise NotImplementedError; see module docstring."""

    def __init__(self, path: str) -> None:
        self.path = path

    def create_all(self) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def healthcheck(self) -> bool:
        return False

    def upsert_event(self, event: IndicatorEvent) -> bool:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def get_event(self, event_id: str) -> IndicatorEvent | None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def find_by_dedup_hash(self, dedup_hash: str) -> IndicatorEvent | None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def search_events(self, f: EventFilter) -> list[IndicatorEvent]:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def update_event_translation(
        self,
        event_id: str,
        *,
        translated_text: str | None,
        translated_summary: str | None,
        translation_provider: str | None,
        translation_quality: float | None,
    ) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def list_narratives(self) -> list[Narrative]:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def upsert_narrative(self, n: Narrative) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def link_event_to_narrative(self, event_id: str, link: NarrativeLink) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def list_campaigns(self) -> list[Campaign]:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def upsert_campaign(self, c: Campaign) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def link_event_to_campaign(self, event_id: str, campaign_id: str) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def record_posture_fact(self, fact: PostureFact) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def current_posture_facts(
        self,
        *,
        theaters: Iterable[Theater] | None = None,
        as_of: datetime | None = None,
    ) -> list[PostureFact]:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def record_ingest_run(self, run: IngestRunRecord) -> None:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")

    def recent_ingest_runs(self, *, limit: int = 100) -> list[IngestRunRecord]:
        raise NotImplementedError("DuckDB backend not implemented in v0.1")
