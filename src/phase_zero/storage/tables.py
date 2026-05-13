"""SQLAlchemy Core table definitions.

Geometry handling is dialect-aware:
  - PostGIS: real `geometry(Point, 4326)` column with GiST index.
  - DuckDB: omitted; lat/lon stored as Float columns.
The Repository implementations construct the metadata appropriately.
"""
from __future__ import annotations

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
)


def build_metadata(*, with_postgis: bool) -> MetaData:
    md = MetaData()

    geom_col = []
    if with_postgis:
        # geoalchemy2 is optional; only imported when actually needed so
        # the DuckDB path doesn't pay the cost.
        from geoalchemy2 import Geometry  # type: ignore

        geom_col = [Column("geom", Geometry("POINT", srid=4326))]

    events = Table(
        "events",
        md,
        Column("event_id", String(36), primary_key=True),
        Column("dedup_hash", String(64), nullable=False, unique=True, index=True),
        Column("schema_version", String(16), nullable=False),
        Column("adapter", String(64), nullable=False),
        Column("adapter_version", String(32), nullable=False),
        Column("ingested_at", DateTime(timezone=True), nullable=False),
        Column("event_category", String(16), nullable=False, index=True),
        Column("event_subcategory", String(64), nullable=False, index=True),
        Column("cameo_code", String(8)),
        Column("cameo_quad", String(24)),
        Column("dime_fil", JSON, nullable=False),                  # list[str]
        Column("actor_primary", JSON, nullable=False),             # ActorRef
        Column("actor_secondary", JSON, nullable=False),           # list[ActorRef]
        Column("target", JSON),                                    # ActorRef | None
        Column("actor_alignment", String(16), nullable=False, index=True),
        Column("theater", String(16), nullable=False, index=True),
        Column("country_iso3", String(3), index=True),
        Column("admin1", String(64)),
        Column("place_name", String(256)),
        Column("lat", Float),
        Column("lon", Float),
        *geom_col,
        Column("geo_precision", String(16), nullable=False, index=True),
        Column("is_maritime", Boolean, nullable=False, default=False),
        Column("datetime_event", DateTime(timezone=True), nullable=False, index=True),
        Column("datetime_event_precision", String(16), nullable=False),
        Column("datetime_observed", DateTime(timezone=True), nullable=False),
        Column("datetime_published", DateTime(timezone=True)),
        Column("source_tier", String(24), nullable=False, index=True),
        Column("language", String(8), nullable=False, default="en"),
        Column("headline", Text, nullable=False),
        Column("summary", Text, nullable=False),
        Column("raw_text", Text, nullable=False),
        Column("raw_language", String(8), nullable=False, default="en"),
        Column("translated_text", Text),
        Column("translated_summary", Text),
        Column("translation_provider", String(32)),
        Column("translation_quality", Float),
        Column("entities", JSON, nullable=False),                  # list[Entity]
        Column("narrative_links", JSON, nullable=False),           # cached list[NarrativeLink]
        Column("campaign_ids", JSON, nullable=False),              # list[str]
        Column("confidence", Float, nullable=False, default=0.5),
        Column("corroboration_count", Integer, nullable=False, default=1),
        Column("corroboration_independent_count", Integer, nullable=False, default=1),
        Column("tags", JSON, nullable=False),
    )

    Index("ix_events_theater_event_dt", events.c.theater, events.c.datetime_event)

    Table(
        "events_sources",
        md,
        Column("event_id", String(36), ForeignKey("events.event_id", ondelete="CASCADE"), primary_key=True),
        Column("source_idx", Integer, primary_key=True),
        Column("source_name", String(64), nullable=False),
        Column("url", Text),
        Column("tier", String(24), nullable=False),
        Column("retrieved_at", DateTime(timezone=True), nullable=False),
        Column("language", String(8), nullable=False, default="en"),
        Column("snippet_hash", String(64)),
        Column("headline", Text),
        Column("summary", Text),
    )

    Table(
        "narratives",
        md,
        Column("narrative_id", String(64), primary_key=True),
        Column("name", String(256), nullable=False),
        Column("description", Text, nullable=False),
        Column("seed_keywords", JSON, nullable=False),
        Column("seed_phrases", JSON, nullable=False),
        Column("embedding", JSON),                                  # vec stored as float array
        Column("aligned_actors", JSON, nullable=False),
        Column("opposed_actors", JSON, nullable=False),
        Column("dime_fil", JSON, nullable=False),
        Column("theaters", JSON, nullable=False),
        Column("first_observed", DateTime(timezone=True)),
        Column("last_observed", DateTime(timezone=True)),
        Column("event_count", Integer, nullable=False, default=0),
        Column("prevalence_30d", Float, nullable=False, default=0.0),
        Column("source_status", String(16), nullable=False, default="DERIVED"),
        Column("notes", Text),
    )

    Table(
        "event_narratives",
        md,
        Column("event_id", String(36), ForeignKey("events.event_id", ondelete="CASCADE"), primary_key=True),
        Column("narrative_id", String(64), ForeignKey("narratives.narrative_id", ondelete="CASCADE"), primary_key=True),
        Column("stance", String(16), nullable=False),
        Column("confidence", Float, nullable=False, default=0.5),
        Column("matched_pass", String(16), nullable=False, default="keyword"),
    )

    Table(
        "campaigns",
        md,
        Column("campaign_id", String(64), primary_key=True),
        Column("name", String(256), nullable=False),
        Column("description", Text, nullable=False),
        Column("actor_primary", JSON, nullable=False),
        Column("actor_targets", JSON, nullable=False),
        Column("dime_fil", JSON, nullable=False),
        Column("theaters", JSON, nullable=False),
        Column("start_estimated", DateTime(timezone=True)),
        Column("end_estimated", DateTime(timezone=True)),
        Column("event_count", Integer, nullable=False, default=0),
        Column("narrative_ids", JSON, nullable=False),
        Column("confidence", Float, nullable=False, default=0.5),
        Column("source_status", String(16), nullable=False, default="SUGGESTED"),
        Column("notes", Text),
    )

    Table(
        "event_campaigns",
        md,
        Column("event_id", String(36), ForeignKey("events.event_id", ondelete="CASCADE"), primary_key=True),
        Column("campaign_id", String(64), ForeignKey("campaigns.campaign_id", ondelete="CASCADE"), primary_key=True),
    )

    Table(
        "narrative_campaigns",
        md,
        Column("narrative_id", String(64), ForeignKey("narratives.narrative_id", ondelete="CASCADE"), primary_key=True),
        Column("campaign_id", String(64), ForeignKey("campaigns.campaign_id", ondelete="CASCADE"), primary_key=True),
    )

    posture_facts = Table(
        "posture_facts",
        md,
        Column("fact_id", String(36), primary_key=True),
        Column("actor", JSON, nullable=False),
        Column("subject", JSON),
        Column("fact_type", String(32), nullable=False, index=True),
        Column("theater", String(16), nullable=False, index=True),
        Column("country_iso3", String(3), index=True),
        Column("lat", Float),
        Column("lon", Float),
        Column("geo_precision", String(16), nullable=False),
        Column("value", JSON, nullable=False),
        Column("valid_from", DateTime(timezone=True), nullable=False),
        Column("valid_to", DateTime(timezone=True)),                 # NULL means current
        Column("recorded_at", DateTime(timezone=True), nullable=False),
        Column("derived_from_event_ids", JSON, nullable=False),
        Column("confidence", Float, nullable=False, default=0.5),
    )
    Index(
        "ix_posture_current",
        posture_facts.c.fact_type,
        posture_facts.c.theater,
        posture_facts.c.valid_to,
    )

    Table(
        "posture_fact_events",
        md,
        Column("fact_id", String(36), ForeignKey("posture_facts.fact_id", ondelete="CASCADE"), primary_key=True),
        Column("event_id", String(36), ForeignKey("events.event_id", ondelete="CASCADE"), primary_key=True),
    )

    Table(
        "ingest_runs",
        md,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("source", String(64), nullable=False, index=True),
        Column("run_started", DateTime(timezone=True), nullable=False),
        Column("run_finished", DateTime(timezone=True)),
        Column("items_fetched", Integer, nullable=False, default=0),
        Column("items_translated", Integer, nullable=False, default=0),
        Column("items_normalized", Integer, nullable=False, default=0),
        Column("items_failed_translate", Integer, nullable=False, default=0),
        Column("items_failed_normalize", Integer, nullable=False, default=0),
        Column("error_summary", Text),
    )

    Table(
        "dedup_review",
        md,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("event_a_id", String(36), ForeignKey("events.event_id", ondelete="CASCADE"), nullable=False),
        Column("event_b_id", String(36), ForeignKey("events.event_id", ondelete="CASCADE"), nullable=False),
        Column("similarity", Float, nullable=False),
        Column("matched_at", DateTime(timezone=True), nullable=False),
        Column("decided", String(16), nullable=False, default="pending"),  # pending|merge|keep
    )

    Table(
        "campaign_review",
        md,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("name", String(256), nullable=False),
        Column("rationale", Text),
        Column("event_ids", JSON, nullable=False),
        Column("narrative_ids", JSON, nullable=False),
        Column("confidence", Float, nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("decided", String(16), nullable=False, default="pending"),  # pending|confirm|reject
    )

    return md
