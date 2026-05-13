"""Canonical pydantic models — IndicatorEvent, Narrative, Campaign, PostureFact.

These contracts are the foundation; every adapter, storage backend, and UI
component agrees on them. Bumping `SCHEMA_VERSION` is meaningful — it
implies a possibly-breaking change that callers should handle.
"""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from phase_zero.core.dime_fil import DimeFilElement
from phase_zero.core.taxonomy import CameoQuad, EventCategory
from phase_zero.core.theaters import Theater

SCHEMA_VERSION = "0.1.0"


# ─── Enumerations ────────────────────────────────────────────────────────


class SourceTier(StrEnum):
    OFFICIAL_USG = "OFFICIAL_USG"
    OFFICIAL_FOREIGN = "OFFICIAL_FOREIGN"
    STATE_MEDIA = "STATE_MEDIA"
    WIRE_NEWS = "WIRE_NEWS"
    OPEN_ACADEMIC = "OPEN_ACADEMIC"
    COMMERCIAL = "COMMERCIAL"
    USER_UPLOAD = "USER_UPLOAD"


class ActorAlignment(StrEnum):
    US_ALLIED = "US_ALLIED"
    ADVERSARY = "ADVERSARY"
    PARTNER = "PARTNER"
    NEUTRAL = "NEUTRAL"
    NONSTATE = "NONSTATE"


class GeoPrecision(StrEnum):
    POINT = "POINT"
    CITY = "CITY"
    ADMIN1 = "ADMIN1"
    COUNTRY = "COUNTRY"
    REGION = "REGION"
    UNKNOWN = "UNKNOWN"


class TimePrecision(StrEnum):
    EXACT = "EXACT"
    DAY = "DAY"
    WEEK = "WEEK"
    MONTH = "MONTH"
    QUARTER = "QUARTER"


class NarrativeStance(StrEnum):
    ADVANCES = "ADVANCES"
    CONTESTS = "CONTESTS"
    NEUTRAL = "NEUTRAL"


class BendManeuver(StrEnum):
    """Communication-objective maneuvers from Carley 2020 (BEND framework).

    Sixteen maneuvers split across two axes:
      - **Narrative** (what is being said): Engage / Explain / Excite / Enhance
        (positive) and Dismiss / Distort / Dismay / Distract (negative).
      - **Network** (who is talking to whom): Back / Build / Bridge / Boost
        (positive) and Neutralize / Nuke / Narrow / Neglect (negative).

    The familiar "4 Ds" (distract/distort/dismay/disrupt) are a subset of
    BEND's negative-narrative quadrant. Most influence campaigns combine
    positive and negative maneuvers — labeling only the negative half
    misses how communities are built up to be manipulated.
    """

    # Narrative — positive
    ENGAGE = "ENGAGE"
    EXPLAIN = "EXPLAIN"
    EXCITE = "EXCITE"
    ENHANCE = "ENHANCE"
    # Narrative — negative
    DISMISS = "DISMISS"
    DISTORT = "DISTORT"
    DISMAY = "DISMAY"
    DISTRACT = "DISTRACT"
    # Network — positive
    BACK = "BACK"
    BUILD = "BUILD"
    BRIDGE = "BRIDGE"
    BOOST = "BOOST"
    # Network — negative
    NEUTRALIZE = "NEUTRALIZE"
    NUKE = "NUKE"
    NARROW = "NARROW"
    NEGLECT = "NEGLECT"


class ActorType(StrEnum):
    """Actor sophistication beyond state/non-state.

    Drawn from Carley 2020. The taxonomy matters because the same content
    sent by a state news agency, a bot, and a celebrity has very
    different propagation dynamics and corroboration value.

    SUPER_FRIEND = high reciprocated-tie count; SUPER_SPREADER = high
    one-way reach (large follower count). UNKNOWN is the default until
    classification confirms a type.
    """

    HUMAN = "HUMAN"
    BOT = "BOT"
    TROLL = "TROLL"
    CYBORG = "CYBORG"
    NEWS_AGENCY = "NEWS_AGENCY"
    GOVERNMENT = "GOVERNMENT"
    CELEBRITY = "CELEBRITY"
    SUPER_FRIEND = "SUPER_FRIEND"
    SUPER_SPREADER = "SUPER_SPREADER"
    UNKNOWN = "UNKNOWN"


class NarrativeSourceStatus(StrEnum):
    SEED = "SEED"
    DERIVED = "DERIVED"
    MERGED = "MERGED"


class CampaignSourceStatus(StrEnum):
    SEED = "SEED"
    SUGGESTED = "SUGGESTED"
    CONFIRMED = "CONFIRMED"


class PostureFactType(StrEnum):
    BASE_ACTIVE = "BASE_ACTIVE"
    FORCES_ROTATION = "FORCES_ROTATION"
    EXERCISE_ONGOING = "EXERCISE_ONGOING"
    AGREEMENT_IN_FORCE = "AGREEMENT_IN_FORCE"
    FONOP_CADENCE_30D = "FONOP_CADENCE_30D"
    ADIZ_INCURSION_RATE = "ADIZ_INCURSION_RATE"
    DEPLOYMENT = "DEPLOYMENT"


# ─── Compound types ──────────────────────────────────────────────────────


class ActorRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_id: str
    name: str
    iso3: str | None = None
    is_nonstate: bool = False
    # Classification beyond state/non-state. Optional; v0.1 leaves this
    # at UNKNOWN unless an adapter or analyst sets it explicitly. Drives
    # how heavily we weight a source in corroboration logic.
    actor_type: ActorType = ActorType.UNKNOWN


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    url: str | None = None
    tier: SourceTier
    retrieved_at: datetime
    language: str = "en"
    snippet_hash: str | None = None
    headline: str | None = None
    summary: str | None = None


class NarrativeLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    narrative_id: str
    stance: NarrativeStance = NarrativeStance.NEUTRAL
    confidence: float = 0.5
    matched_pass: str = "keyword"
    # BEND maneuver this event represents toward the narrative. Optional
    # — v0.1 doesn't classify; the field exists so v0.2+ tagging can
    # populate it without a schema bump.
    bend_maneuver: BendManeuver | None = None


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    type: str
    canonical_id: str | None = None


# ─── Top-level models ────────────────────────────────────────────────────


class IndicatorEvent(BaseModel):
    """Normalized cross-source indication of a Phase Zero activity."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    dedup_hash: str
    schema_version: str = SCHEMA_VERSION
    adapter: str
    adapter_version: str
    ingested_at: datetime

    event_category: EventCategory
    event_subcategory: str
    cameo_code: str | None = None
    cameo_quad: CameoQuad | None = None

    dime_fil: set[DimeFilElement] = Field(default_factory=set)

    actor_primary: ActorRef
    actor_secondary: list[ActorRef] = Field(default_factory=list)
    target: ActorRef | None = None
    actor_alignment: ActorAlignment = ActorAlignment.NEUTRAL

    theater: Theater = Theater.GLOBAL
    country_iso3: str | None = None
    admin1: str | None = None
    place_name: str | None = None
    lat: float | None = None
    lon: float | None = None
    geo_precision: GeoPrecision = GeoPrecision.UNKNOWN
    is_maritime: bool = False

    datetime_event: datetime
    datetime_event_precision: TimePrecision = TimePrecision.DAY
    datetime_observed: datetime
    datetime_published: datetime | None = None

    sources: list[SourceRef]
    source_tier: SourceTier
    language: str = "en"

    headline: str
    summary: str
    raw_text: str
    raw_language: str = "en"
    translated_text: str | None = None
    translated_summary: str | None = None
    translation_provider: str | None = None
    translation_quality: float | None = None
    entities: list[Entity] = Field(default_factory=list)

    narrative_links: list[NarrativeLink] = Field(default_factory=list)
    campaign_ids: list[str] = Field(default_factory=list)

    confidence: float = 0.5
    # Total sources attached to this event — bumps every time a duplicate
    # is ingested. Raw count; can over-count when one upstream story is
    # republished or amplified across many outlets.
    corroboration_count: int = 1
    # Distinct-named sources attached — closer to "independent witnesses"
    # in the Carley 2020 sense. Same source republishing under multiple
    # platforms counts once.
    corroboration_independent_count: int = 1
    tags: list[str] = Field(default_factory=list)


class Narrative(BaseModel):
    """A recurring talking point or frame.

    SEED narratives come from `config/narratives_seed.yaml` and are the
    audit trail. DERIVED narratives are produced by clustering and must
    be labeled as such in the UI; never silently elevate one to SEED.
    """

    model_config = ConfigDict(extra="forbid")

    narrative_id: str
    name: str
    description: str
    seed_keywords: list[str] = Field(default_factory=list)
    seed_phrases: list[str] = Field(default_factory=list)
    embedding: list[float] | None = None
    aligned_actors: list[ActorRef] = Field(default_factory=list)
    opposed_actors: list[ActorRef] = Field(default_factory=list)
    dime_fil: set[DimeFilElement] = Field(default_factory=set)
    theaters: set[Theater] = Field(default_factory=set)
    first_observed: datetime | None = None
    last_observed: datetime | None = None
    event_count: int = 0
    prevalence_30d: float = 0.0
    source_status: NarrativeSourceStatus = NarrativeSourceStatus.DERIVED
    notes: str | None = None


class Campaign(BaseModel):
    """A coordinated bundle of events and narratives.

    SEED → analyst-asserted from `config/campaigns_seed.yaml`.
    SUGGESTED → produced by ingest-side clustering; lives in
    `campaign_review` queue until an analyst confirms or rejects.
    CONFIRMED → analyst-approved; surfaces in the main UI.
    """

    model_config = ConfigDict(extra="forbid")

    campaign_id: str
    name: str
    description: str
    actor_primary: ActorRef
    actor_targets: list[ActorRef] = Field(default_factory=list)
    dime_fil: set[DimeFilElement] = Field(default_factory=set)
    theaters: set[Theater] = Field(default_factory=set)
    start_estimated: datetime | None = None
    end_estimated: datetime | None = None
    event_count: int = 0
    narrative_ids: list[str] = Field(default_factory=list)
    confidence: float = 0.5
    source_status: CampaignSourceStatus = CampaignSourceStatus.SUGGESTED
    notes: str | None = None


class PostureFact(BaseModel):
    """Bitemporal posture row.

    `valid_from` / `valid_to` are event-time (when the fact was true in
    the world). `recorded_at` is transaction-time (when we wrote it).
    Re-derivation may close existing rows by setting `valid_to` and
    open new rows with corrected `valid_from`; existing rows are never
    silently mutated.
    """

    model_config = ConfigDict(extra="forbid")

    fact_id: UUID = Field(default_factory=uuid4)
    actor: ActorRef
    subject: ActorRef | None = None
    fact_type: PostureFactType
    theater: Theater = Theater.GLOBAL
    country_iso3: str | None = None
    lat: float | None = None
    lon: float | None = None
    geo_precision: GeoPrecision = GeoPrecision.UNKNOWN
    value: dict[str, Any] = Field(default_factory=dict)
    valid_from: datetime
    valid_to: datetime | None = None
    recorded_at: datetime
    derived_from_event_ids: list[UUID] = Field(default_factory=list)
    confidence: float = 0.5
