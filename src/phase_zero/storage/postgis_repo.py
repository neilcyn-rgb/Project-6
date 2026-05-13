"""Postgres + PostGIS Repository implementation.

Default for the docker-compose dev stack and the hardened deploy. Uses
JSONB for nested structures (sources, narrative_links, ...) and
geometry(Point, 4326) with a GiST index for spatial filters.

Schema management uses Alembic in production; this module also supports
direct DDL via `metadata.create_all()` for tests and bootstrap.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Iterable
from uuid import UUID

import structlog
import sqlalchemy as sa
from sqlalchemy import (
    create_engine,
    delete,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.engine import Engine

from phase_zero.core.schema import (
    ActorRef,
    Campaign,
    CampaignSourceStatus,
    DimeFilElement,
    Entity,
    EventCategory,
    GeoPrecision,
    IndicatorEvent,
    Narrative,
    NarrativeLink,
    NarrativeSourceStatus,
    NarrativeStance,
    PostureFact,
    PostureFactType,
    SourceRef,
    SourceTier,
    Theater,
    TimePrecision,
    ActorAlignment,
    CameoQuad,
)
from phase_zero.storage.base import EventFilter, IngestRunRecord
from phase_zero.storage.tables import build_metadata

log = structlog.get_logger(__name__)


class PostgisRepository:
    def __init__(self, url: str) -> None:
        self.engine: Engine = create_engine(url, future=True, pool_pre_ping=True)
        self.metadata = build_metadata(with_postgis=True)
        self._tables = {t.name: t for t in self.metadata.tables.values()}

    # ─── lifecycle ─────────────────────────────────────────────────

    def create_all(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
            self.metadata.create_all(conn)

    def healthcheck(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:  # noqa: BLE001
            log.warning("healthcheck.failed", error=str(exc))
            return False

    # ─── events ────────────────────────────────────────────────────

    def upsert_event(self, event: IndicatorEvent) -> bool:
        events = self._tables["events"]
        sources = self._tables["events_sources"]

        with self.engine.begin() as conn:
            existing = conn.execute(
                select(events.c.event_id, events.c.corroboration_count)
                .where(events.c.dedup_hash == event.dedup_hash)
            ).first()

            if existing is None:
                conn.execute(insert(events).values(_event_row(event)))
                for idx, src in enumerate(event.sources):
                    conn.execute(insert(sources).values(_source_row(event.event_id, idx, src)))
                if event.lat is not None and event.lon is not None:
                    conn.execute(
                        text(
                            "UPDATE events SET geom = ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) "
                            "WHERE event_id = :eid"
                        ),
                        {"lon": event.lon, "lat": event.lat, "eid": str(event.event_id)},
                    )
                return True

            existing_id = existing.event_id
            new_count = (existing.corroboration_count or 1) + 1
            base_idx = conn.execute(
                select(sources.c.source_idx, sources.c.source_name).where(
                    sources.c.event_id == existing_id
                )
            ).all()
            next_idx = max((r.source_idx for r in base_idx), default=-1) + 1
            for offs, src in enumerate(event.sources):
                conn.execute(
                    insert(sources).values(
                        _source_row(existing_id, next_idx + offs, src)
                    )
                )
            # Distinct named sources = independent witnesses (Carley 2020).
            # Compute after the new rows are inserted so the count
            # includes them.
            independent = conn.execute(
                select(sa.func.count(sa.distinct(sources.c.source_name))).where(
                    sources.c.event_id == existing_id
                )
            ).scalar() or 1
            conn.execute(
                update(events)
                .where(events.c.event_id == existing_id)
                .values(
                    corroboration_count=new_count,
                    corroboration_independent_count=independent,
                    confidence=event.confidence,
                )
            )
            return False

    def get_event(self, event_id: str) -> IndicatorEvent | None:
        events = self._tables["events"]
        with self.engine.connect() as conn:
            row = conn.execute(select(events).where(events.c.event_id == str(event_id))).first()
            if row is None:
                return None
            sources = self._fetch_sources(conn, str(event_id))
            return _row_to_event(row, sources)

    def find_by_dedup_hash(self, dedup_hash: str) -> IndicatorEvent | None:
        events = self._tables["events"]
        with self.engine.connect() as conn:
            row = conn.execute(select(events).where(events.c.dedup_hash == dedup_hash)).first()
            if row is None:
                return None
            sources = self._fetch_sources(conn, row.event_id)
            return _row_to_event(row, sources)

    def search_events(self, f: EventFilter) -> list[IndicatorEvent]:
        events = self._tables["events"]
        clauses = []
        if f.theaters:
            clauses.append(events.c.theater.in_([t.value for t in f.theaters]))
        if f.actor_alignments:
            clauses.append(events.c.actor_alignment.in_(list(f.actor_alignments)))
        if f.subcategories:
            clauses.append(events.c.event_subcategory.in_(list(f.subcategories)))
        if f.geo_precision_in:
            clauses.append(events.c.geo_precision.in_(list(f.geo_precision_in)))
        if f.date_from:
            clauses.append(events.c.datetime_event >= f.date_from)
        if f.date_to:
            clauses.append(events.c.datetime_event <= f.date_to)
        if f.text_search:
            like = f"%{f.text_search}%"
            clauses.append(
                events.c.headline.ilike(like) | events.c.summary.ilike(like)
            )

        stmt = select(events).order_by(events.c.datetime_event.desc()).limit(f.limit).offset(f.offset)
        for c in clauses:
            stmt = stmt.where(c)

        results: list[IndicatorEvent] = []
        with self.engine.connect() as conn:
            rows = conn.execute(stmt).all()
            for row in rows:
                sources = self._fetch_sources(conn, row.event_id)
                results.append(_row_to_event(row, sources))

        # JSON-side filters that aren't trivially indexed:
        if f.dime_fil_any:
            wanted = set(f.dime_fil_any)
            results = [e for e in results if wanted & {x.value for x in e.dime_fil}]
        if f.narrative_ids:
            wanted = set(f.narrative_ids)
            results = [
                e for e in results
                if wanted & {l.narrative_id for l in e.narrative_links}
            ]
        if f.campaign_ids:
            wanted = set(f.campaign_ids)
            results = [e for e in results if wanted & set(e.campaign_ids)]

        return results

    def update_event_translation(
        self,
        event_id: str,
        *,
        translated_text: str | None,
        translated_summary: str | None,
        translation_provider: str | None,
        translation_quality: float | None,
    ) -> None:
        events = self._tables["events"]
        with self.engine.begin() as conn:
            conn.execute(
                update(events).where(events.c.event_id == str(event_id)).values(
                    translated_text=translated_text,
                    translated_summary=translated_summary,
                    translation_provider=translation_provider,
                    translation_quality=translation_quality,
                )
            )

    def _fetch_sources(self, conn, event_id: str) -> list[SourceRef]:
        sources = self._tables["events_sources"]
        rows = conn.execute(
            select(sources)
            .where(sources.c.event_id == str(event_id))
            .order_by(sources.c.source_idx)
        ).all()
        return [
            SourceRef(
                name=r.source_name,
                url=r.url,
                tier=SourceTier(r.tier),
                retrieved_at=r.retrieved_at,
                language=r.language,
                snippet_hash=r.snippet_hash,
                headline=r.headline,
                summary=r.summary,
            )
            for r in rows
        ]

    # ─── narratives ────────────────────────────────────────────────

    def list_narratives(self) -> list[Narrative]:
        narratives = self._tables["narratives"]
        with self.engine.connect() as conn:
            rows = conn.execute(select(narratives)).all()
            return [_row_to_narrative(r) for r in rows]

    def upsert_narrative(self, n: Narrative) -> None:
        narratives = self._tables["narratives"]
        row = _narrative_row(n)
        with self.engine.begin() as conn:
            existing = conn.execute(
                select(narratives.c.narrative_id).where(narratives.c.narrative_id == n.narrative_id)
            ).first()
            if existing:
                conn.execute(
                    update(narratives).where(narratives.c.narrative_id == n.narrative_id).values(row)
                )
            else:
                conn.execute(insert(narratives).values(row))

    def link_event_to_narrative(self, event_id: str, link: NarrativeLink) -> None:
        ev_narr = self._tables["event_narratives"]
        with self.engine.begin() as conn:
            conn.execute(delete(ev_narr).where(
                (ev_narr.c.event_id == str(event_id)) & (ev_narr.c.narrative_id == link.narrative_id)
            ))
            conn.execute(insert(ev_narr).values(
                event_id=str(event_id),
                narrative_id=link.narrative_id,
                stance=link.stance.value,
                confidence=link.confidence,
                matched_pass=link.matched_pass,
            ))

    # ─── campaigns ─────────────────────────────────────────────────

    def list_campaigns(self) -> list[Campaign]:
        campaigns = self._tables["campaigns"]
        with self.engine.connect() as conn:
            rows = conn.execute(select(campaigns)).all()
            return [_row_to_campaign(r) for r in rows]

    def upsert_campaign(self, c: Campaign) -> None:
        campaigns = self._tables["campaigns"]
        row = _campaign_row(c)
        with self.engine.begin() as conn:
            existing = conn.execute(
                select(campaigns.c.campaign_id).where(campaigns.c.campaign_id == c.campaign_id)
            ).first()
            if existing:
                conn.execute(
                    update(campaigns).where(campaigns.c.campaign_id == c.campaign_id).values(row)
                )
            else:
                conn.execute(insert(campaigns).values(row))

    def link_event_to_campaign(self, event_id: str, campaign_id: str) -> None:
        ev_camp = self._tables["event_campaigns"]
        with self.engine.begin() as conn:
            conn.execute(delete(ev_camp).where(
                (ev_camp.c.event_id == str(event_id)) & (ev_camp.c.campaign_id == campaign_id)
            ))
            conn.execute(insert(ev_camp).values(event_id=str(event_id), campaign_id=campaign_id))

    # ─── posture (bitemporal SCD-2) ────────────────────────────────

    def record_posture_fact(self, fact: PostureFact) -> None:
        posture = self._tables["posture_facts"]
        with self.engine.begin() as conn:
            # Find an open fact for the same key tuple.
            actor_id = fact.actor.canonical_id
            existing = conn.execute(
                select(posture).where(
                    (posture.c.fact_type == fact.fact_type.value)
                    & (posture.c.theater == fact.theater.value)
                    & (posture.c.valid_to.is_(None))
                )
            ).all()

            for row in existing:
                row_actor = row.actor or {}
                if row_actor.get("canonical_id") != actor_id:
                    continue
                row_country = row.country_iso3
                if row_country and fact.country_iso3 and row_country != fact.country_iso3:
                    continue
                # Close it at the new fact's valid_from
                conn.execute(
                    update(posture).where(posture.c.fact_id == row.fact_id).values(
                        valid_to=fact.valid_from,
                    )
                )

            conn.execute(insert(posture).values(_posture_row(fact)))

    def current_posture_facts(
        self,
        *,
        theaters: Iterable[Theater] | None = None,
        as_of: datetime | None = None,
    ) -> list[PostureFact]:
        posture = self._tables["posture_facts"]
        stmt = select(posture)
        if as_of is None:
            stmt = stmt.where(posture.c.valid_to.is_(None))
        else:
            stmt = stmt.where(
                (posture.c.valid_from <= as_of)
                & ((posture.c.valid_to.is_(None)) | (posture.c.valid_to > as_of))
            )
        if theaters:
            stmt = stmt.where(posture.c.theater.in_([t.value for t in theaters]))
        with self.engine.connect() as conn:
            return [_row_to_posture(r) for r in conn.execute(stmt).all()]

    # ─── observability ─────────────────────────────────────────────

    def record_ingest_run(self, run: IngestRunRecord) -> None:
        runs = self._tables["ingest_runs"]
        with self.engine.begin() as conn:
            conn.execute(insert(runs).values(
                source=run.source,
                run_started=run.run_started,
                run_finished=run.run_finished,
                items_fetched=run.items_fetched,
                items_translated=run.items_translated,
                items_normalized=run.items_normalized,
                items_failed_translate=run.items_failed_translate,
                items_failed_normalize=run.items_failed_normalize,
                error_summary=run.error_summary,
            ))

    def recent_ingest_runs(self, *, limit: int = 100) -> list[IngestRunRecord]:
        runs = self._tables["ingest_runs"]
        with self.engine.connect() as conn:
            rows = conn.execute(
                select(runs).order_by(runs.c.run_started.desc()).limit(limit)
            ).all()
            return [
                IngestRunRecord(
                    source=r.source,
                    run_started=r.run_started,
                    run_finished=r.run_finished,
                    items_fetched=r.items_fetched,
                    items_translated=r.items_translated,
                    items_normalized=r.items_normalized,
                    items_failed_translate=r.items_failed_translate,
                    items_failed_normalize=r.items_failed_normalize,
                    error_summary=r.error_summary,
                )
                for r in rows
            ]


# ─── row mappers ────────────────────────────────────────────────────


def _event_row(e: IndicatorEvent) -> dict:
    return {
        "event_id": str(e.event_id),
        "dedup_hash": e.dedup_hash,
        "schema_version": e.schema_version,
        "adapter": e.adapter,
        "adapter_version": e.adapter_version,
        "ingested_at": e.ingested_at,
        "event_category": e.event_category.value,
        "event_subcategory": e.event_subcategory,
        "cameo_code": e.cameo_code,
        "cameo_quad": e.cameo_quad.value if e.cameo_quad else None,
        "dime_fil": [x.value for x in e.dime_fil],
        "actor_primary": e.actor_primary.model_dump(),
        "actor_secondary": [a.model_dump() for a in e.actor_secondary],
        "target": e.target.model_dump() if e.target else None,
        "actor_alignment": e.actor_alignment.value,
        "theater": e.theater.value,
        "country_iso3": e.country_iso3,
        "admin1": e.admin1,
        "place_name": e.place_name,
        "lat": e.lat,
        "lon": e.lon,
        "geo_precision": e.geo_precision.value,
        "is_maritime": e.is_maritime,
        "datetime_event": e.datetime_event,
        "datetime_event_precision": e.datetime_event_precision.value,
        "datetime_observed": e.datetime_observed,
        "datetime_published": e.datetime_published,
        "source_tier": e.source_tier.value,
        "language": e.language,
        "headline": e.headline,
        "summary": e.summary,
        "raw_text": e.raw_text,
        "raw_language": e.raw_language,
        "translated_text": e.translated_text,
        "translated_summary": e.translated_summary,
        "translation_provider": e.translation_provider,
        "translation_quality": e.translation_quality,
        "entities": [ent.model_dump() for ent in e.entities],
        "narrative_links": [l.model_dump(mode="json") for l in e.narrative_links],
        "campaign_ids": list(e.campaign_ids),
        "confidence": e.confidence,
        "corroboration_count": e.corroboration_count,
        "corroboration_independent_count": e.corroboration_independent_count,
        "tags": list(e.tags),
    }


def _source_row(event_id: UUID | str, idx: int, s: SourceRef) -> dict:
    return {
        "event_id": str(event_id),
        "source_idx": idx,
        "source_name": s.name,
        "url": s.url,
        "tier": s.tier.value,
        "retrieved_at": s.retrieved_at,
        "language": s.language,
        "snippet_hash": s.snippet_hash,
        "headline": s.headline,
        "summary": s.summary,
    }


def _narrative_row(n: Narrative) -> dict:
    return {
        "narrative_id": n.narrative_id,
        "name": n.name,
        "description": n.description,
        "seed_keywords": list(n.seed_keywords),
        "seed_phrases": list(n.seed_phrases),
        "embedding": n.embedding,
        "aligned_actors": [a.model_dump() for a in n.aligned_actors],
        "opposed_actors": [a.model_dump() for a in n.opposed_actors],
        "dime_fil": [x.value for x in n.dime_fil],
        "theaters": [t.value for t in n.theaters],
        "first_observed": n.first_observed,
        "last_observed": n.last_observed,
        "event_count": n.event_count,
        "prevalence_30d": n.prevalence_30d,
        "source_status": n.source_status.value,
        "notes": n.notes,
    }


def _campaign_row(c: Campaign) -> dict:
    return {
        "campaign_id": c.campaign_id,
        "name": c.name,
        "description": c.description,
        "actor_primary": c.actor_primary.model_dump(),
        "actor_targets": [a.model_dump() for a in c.actor_targets],
        "dime_fil": [x.value for x in c.dime_fil],
        "theaters": [t.value for t in c.theaters],
        "start_estimated": c.start_estimated,
        "end_estimated": c.end_estimated,
        "event_count": c.event_count,
        "narrative_ids": list(c.narrative_ids),
        "confidence": c.confidence,
        "source_status": c.source_status.value,
        "notes": c.notes,
    }


def _posture_row(f: PostureFact) -> dict:
    return {
        "fact_id": str(f.fact_id),
        "actor": f.actor.model_dump(),
        "subject": f.subject.model_dump() if f.subject else None,
        "fact_type": f.fact_type.value,
        "theater": f.theater.value,
        "country_iso3": f.country_iso3,
        "lat": f.lat,
        "lon": f.lon,
        "geo_precision": f.geo_precision.value,
        "value": f.value,
        "valid_from": f.valid_from,
        "valid_to": f.valid_to,
        "recorded_at": f.recorded_at,
        "derived_from_event_ids": [str(x) for x in f.derived_from_event_ids],
        "confidence": f.confidence,
    }


def _row_to_event(row, sources: list[SourceRef]) -> IndicatorEvent:
    def _as(value, default):
        return value if value is not None else default

    return IndicatorEvent(
        event_id=UUID(row.event_id),
        dedup_hash=row.dedup_hash,
        schema_version=row.schema_version,
        adapter=row.adapter,
        adapter_version=row.adapter_version,
        ingested_at=row.ingested_at,
        event_category=EventCategory(row.event_category),
        event_subcategory=row.event_subcategory,
        cameo_code=row.cameo_code,
        cameo_quad=CameoQuad(row.cameo_quad) if row.cameo_quad else None,
        dime_fil={DimeFilElement(x) for x in (row.dime_fil or [])},
        actor_primary=ActorRef(**row.actor_primary),
        actor_secondary=[ActorRef(**a) for a in _as(row.actor_secondary, [])],
        target=ActorRef(**row.target) if row.target else None,
        actor_alignment=ActorAlignment(row.actor_alignment),
        theater=Theater(row.theater),
        country_iso3=row.country_iso3,
        admin1=row.admin1,
        place_name=row.place_name,
        lat=row.lat,
        lon=row.lon,
        geo_precision=GeoPrecision(row.geo_precision),
        is_maritime=bool(row.is_maritime),
        datetime_event=row.datetime_event,
        datetime_event_precision=TimePrecision(row.datetime_event_precision),
        datetime_observed=row.datetime_observed,
        datetime_published=row.datetime_published,
        sources=sources,
        source_tier=SourceTier(row.source_tier),
        language=row.language,
        headline=row.headline,
        summary=row.summary,
        raw_text=row.raw_text,
        raw_language=row.raw_language,
        translated_text=row.translated_text,
        translated_summary=row.translated_summary,
        translation_provider=row.translation_provider,
        translation_quality=row.translation_quality,
        entities=[Entity(**ent) for ent in _as(row.entities, [])],
        narrative_links=[NarrativeLink(**l) for l in _as(row.narrative_links, [])],
        campaign_ids=list(_as(row.campaign_ids, [])),
        confidence=row.confidence,
        corroboration_count=row.corroboration_count,
        corroboration_independent_count=getattr(
            row, "corroboration_independent_count", row.corroboration_count
        ),
        tags=list(_as(row.tags, [])),
    )


def _row_to_narrative(row) -> Narrative:
    def _as(value, default):
        return value if value is not None else default

    return Narrative(
        narrative_id=row.narrative_id,
        name=row.name,
        description=row.description,
        seed_keywords=list(_as(row.seed_keywords, [])),
        seed_phrases=list(_as(row.seed_phrases, [])),
        embedding=row.embedding,
        aligned_actors=[ActorRef(**a) for a in _as(row.aligned_actors, [])],
        opposed_actors=[ActorRef(**a) for a in _as(row.opposed_actors, [])],
        dime_fil={DimeFilElement(x) for x in _as(row.dime_fil, [])},
        theaters={Theater(t) for t in _as(row.theaters, [])},
        first_observed=row.first_observed,
        last_observed=row.last_observed,
        event_count=row.event_count,
        prevalence_30d=row.prevalence_30d,
        source_status=NarrativeSourceStatus(row.source_status),
        notes=row.notes,
    )


def _row_to_campaign(row) -> Campaign:
    def _as(value, default):
        return value if value is not None else default

    return Campaign(
        campaign_id=row.campaign_id,
        name=row.name,
        description=row.description,
        actor_primary=ActorRef(**row.actor_primary),
        actor_targets=[ActorRef(**a) for a in _as(row.actor_targets, [])],
        dime_fil={DimeFilElement(x) for x in _as(row.dime_fil, [])},
        theaters={Theater(t) for t in _as(row.theaters, [])},
        start_estimated=row.start_estimated,
        end_estimated=row.end_estimated,
        event_count=row.event_count,
        narrative_ids=list(_as(row.narrative_ids, [])),
        confidence=row.confidence,
        source_status=CampaignSourceStatus(row.source_status),
        notes=row.notes,
    )


def _row_to_posture(row) -> PostureFact:
    def _as(value, default):
        return value if value is not None else default

    return PostureFact(
        fact_id=UUID(row.fact_id),
        actor=ActorRef(**row.actor),
        subject=ActorRef(**row.subject) if row.subject else None,
        fact_type=PostureFactType(row.fact_type),
        theater=Theater(row.theater),
        country_iso3=row.country_iso3,
        lat=row.lat,
        lon=row.lon,
        geo_precision=GeoPrecision(row.geo_precision),
        value=row.value or {},
        valid_from=row.valid_from,
        valid_to=row.valid_to,
        recorded_at=row.recorded_at,
        derived_from_event_ids=[UUID(x) for x in _as(row.derived_from_event_ids, [])],
        confidence=row.confidence,
    )
