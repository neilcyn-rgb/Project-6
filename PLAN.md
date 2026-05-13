# Phase Zero Indications & Narrative-Mapping Dashboard — Implementation Plan

## Context

Greenfield build at `C:\Users\CN\.claude\Project1` (now a fresh empty git repo). The user's previous iteration lives at `https://github.com/neilcyn-rgb/Project-6` and contains nothing but a one-line README — *"Project-6: Narrative mapping system in development."* That framing is the only artifact to inherit, and it materially shapes this plan.

The user wants a Streamlit dashboard that aggregates open-source **indications of "Phase Zero" operations** (US joint-doctrine shaping activity short of armed conflict) globally across all six geographic combatant command (GCC) AORs, covering US/allied, adversary, and partner activity. After review, the user explicitly elevated four complexity dimensions beyond simple event tracking:

- **Narratives and Campaigns are first-class objects**, not derived. A `Narrative` is a recurring talking point or frame (e.g., "NATO encirclement," "Taiwan is a domestic matter"); a `Campaign` is a coordinated bundle of events plus narratives. Events get tagged with the narratives they advance, contest, or are neutral toward. This honors the prior iteration's framing.
- **DIME-FIL** (Diplomatic, Information, Military, Economic, Financial, Intelligence, Law-enforcement) is added as a parallel cross-cut tag on every event, narrative, and campaign — alongside the existing four phase-zero taxonomy buckets.
- **Posture / order-of-battle is tracked as continuous state**, not just discrete events. A `PostureFact` model with bitemporal validity captures "what is true now" (forces present, agreements in force, FONOP cadence) so the map can show current footprint, not just yesterday's events.
- **Source ambition expanded** beyond free OSINT to include: a translation pipeline for non-English state media; pluggable (disabled-by-default) satellite + AIS connectors; pluggable (disabled-by-default) social-media / influence-ops scrapers.

Other user-confirmed constraints (unchanged from initial plan):

- Stack is Python + Streamlit. No manual analyst entry — ingest only.
- **Hardening upgrade path is a hard requirement** — every external concern (storage, auth, secrets, geocoding, map tiles, translation, OCR/imagery) sits behind a Protocol so it can be swapped by config, not by rewrite.
- ACLED dropped entirely (license).
- v0.1 storage is Docker + Postgres + PostGIS; both `PostgisRepository` and `DuckDBRepository` exist as Repository implementations.
- v0.1 ingest scope is aggressive: full free-OSINT feed set across all six GCCs, all-actor.
- v0.1 map uses folium; pydeck swap planned for v0.3.
- v0.1 includes a **non-geo events side panel** so info-ops/cyber events without lat/lon are visible.

Realistic v0.1 timeline given the scope: **3–4 weeks of focused work**. The narrative-mapping additions and translation pipeline are not free.

---

## Theoretical Foundation

Narrative + Campaign as first-class objects is not an arbitrary design choice — it tracks the framing in Carley, K. M. (2020). *Social cybersecurity: an emerging science.* Computational and Mathematical Organization Theory, 26, 365–381. See `docs/social_cybersecurity.md` for the project-specific summary. Three load-bearing takeaways:

- **Network maneuvers belong alongside narrative maneuvers.** Influence campaigns build the audience that the message later exploits. Treating Campaigns as bundles of `events + narratives` (rather than as event sequences) honors that.
- **The "4 Ds" (distract/distort/dismay/disrupt) are a subset of a 16-maneuver BEND taxonomy.** v0.1 ships the `BendManeuver` enum on `NarrativeLink` (default `None`); BEND classification lands in v0.2 alongside the embedding pass.
- **Independent corroboration ≠ raw source count.** When the same upstream story is republished across many platforms, the raw `corroboration_count` bumps each time but `corroboration_independent_count` counts each distinct source-name once. Both are stored; the UI prefers the independent count when judging confidence.

This also justifies the project's analyst-confirmation discipline: campaigns require approval before showing as `CONFIRMED`, narratives distinguish `SEED` from `DERIVED`, and posture facts label themselves as "open-source-observed" rather than ground truth. AI is a force multiplier, not the driver.

---

## Architectural Rule

`core/`, `ingest/`, `storage/`, `services/` know nothing about Streamlit. `ui/` imports `services/`. Every external concern (Storage, Auth, Secrets, Geocoder, Translator, Imagery, MapTiles, EmbeddingModel) is behind a Protocol selected by config. If Streamlit is later replaced with FastAPI+React for a hardened deploy, only `ui/` and the auth provider change.

---

## Repository Layout

```
Project1/
├── pyproject.toml                # PEP 621
├── docker-compose.yml            # app + worker + postgres-postgis
├── docker-compose.prod.yml       # overlay: reverse proxy, mounted secrets
├── Dockerfile                    # multi-stage; supports OFFLINE_WHEELS=1
├── PLAN.md                       # mirror of this file, committed for Ultraplan/audit
├── .env.example
├── .gitignore / .dockerignore / .gitattributes (LF)
│
├── config/
│   ├── settings.toml
│   ├── sources.yaml              # feed registry: per-env enable/disable + cron
│   ├── theaters.yaml             # GCC AOR metadata + country→AOR map
│   ├── taxonomy.yaml             # 4 phase-zero buckets + subcategories + CAMEO map
│   ├── dime_fil.yaml             # DIME-FIL element definitions + scoring rules
│   ├── narratives_seed.yaml      # version-controlled curated narrative seed list
│   └── campaigns_seed.yaml       # initial known campaigns (manual analyst seeds)
│
├── data/
│   ├── geo/                      # vendored, air-gap-friendly
│   │   ├── ne_110m_admin_0_countries.geojson      # Natural Earth, public domain
│   │   ├── gcc_aor_land.geojson
│   │   ├── gcc_aor_maritime.geojson
│   │   ├── maritime_features.geojson
│   │   ├── geonames_cities500.sqlite              # offline gazetteer
│   │   └── README.md                              # documents AOR approximation
│   ├── translation/              # vendored offline language models (Argos)
│   │   └── README.md             # which models, why, how to refresh
│   ├── seeds/                    # demo CSVs
│   ├── raw/                      # gitignored: per-source/date HTTP captures
│   ├── processed/                # gitignored: normalized parquet snapshots
│   ├── dlq/                      # dead-letter for failed parse/normalize/translate
│   └── logs/                     # structlog JSON, rotated
│
├── src/phase_zero/
│   ├── core/                     # framework-agnostic
│   │   ├── schema.py             # IndicatorEvent + Narrative + Campaign + PostureFact
│   │   ├── taxonomy.py           # 4-bucket enum + subcategory + CAMEO bridge
│   │   ├── dime_fil.py           # DIME-FIL enum + assignment rules
│   │   ├── theaters.py           # point-in-polygon → GCC AOR
│   │   ├── hashing.py            # canonical dedup hash
│   │   ├── confidence.py         # source_tier × corroboration → confidence
│   │   ├── time.py               # tz-aware parsing; bitemporal helpers
│   │   ├── narratives.py         # narrative matching: keyword + embedding-cosine
│   │   ├── campaigns.py          # campaign linkage rules + suggestion logic
│   │   └── posture.py            # event → posture-fact derivation rules
│   │
│   ├── ingest/
│   │   ├── base.py               # SourceAdapter Protocol: fetch / parse / normalize
│   │   ├── registry.py           # discovers adapters from sources.yaml
│   │   ├── runner.py             # APScheduler-driven worker entrypoint
│   │   ├── geocode.py            # Geocoder Protocol; OfflineGazetteerGeocoder default
│   │   ├── translate.py          # Translator Protocol; ArgosTranslator default; LLMTranslator stub
│   │   ├── narrative_tag.py      # tags events with narrative_ids during ingest
│   │   ├── dime_fil_tag.py       # assigns DIME-FIL element(s) per event
│   │   ├── posture_derive.py     # event → PostureFact transitions
│   │   ├── dedup.py              # layer 1 hash; layer 2 fuzzy (suggest-only v0.1)
│   │   ├── normalize.py          # raw → IndicatorEvent
│   │   ├── dlq.py
│   │   └── adapters/
│   │       ├── dvids.py
│   │       ├── dod_news.py
│   │       ├── eucom_press.py
│   │       ├── indopacom_press.py
│   │       ├── africom_press.py
│   │       ├── centcom_press.py
│   │       ├── southcom_press.py
│   │       ├── northcom_press.py
│   │       ├── state_dept.py
│   │       ├── usni_fleet.py
│   │       ├── tass.py
│   │       ├── ria.py
│   │       ├── pla_daily_en.py
│   │       ├── pla_daily_cn.py             # raw Chinese → translation pipeline
│   │       ├── xinhua.py
│   │       ├── kcna_watch.py               # English aggregator
│   │       ├── kcna_kr.py                  # raw Korean → translation pipeline
│   │       ├── irna.py
│   │       ├── rss_generic.py              # configurable; powers MoD/MFA/news via YAML
│   │       ├── csv_upload.py
│   │       ├── _imagery/                   # SCAFFOLDED, disabled
│   │       │   ├── planet_labs.py
│   │       │   ├── sentinel2.py
│   │       │   └── README.md               # ToS, key handling, when to enable
│   │       ├── _ais/                       # SCAFFOLDED, disabled
│   │       │   ├── spire.py
│   │       │   ├── marine_traffic.py
│   │       │   └── README.md
│   │       ├── _social/                    # SCAFFOLDED, disabled, ToS-conscious
│   │       │   ├── x_twitter.py
│   │       │   ├── telegram.py
│   │       │   ├── vk.py
│   │       │   └── README.md               # ToS, rate limits, ethical considerations
│   │       └── _commercial/                # SCAFFOLDED, disabled
│   │           ├── janes.py
│   │           ├── recorded_future.py
│   │           ├── dataminr.py
│   │           └── stratfor.py
│   │
│   ├── storage/
│   │   ├── base.py               # Repository Protocol
│   │   ├── postgis_repo.py       # default
│   │   ├── duckdb_repo.py        # parity implementation; portability forcing function
│   │   ├── migrations/           # Alembic
│   │   └── queries.py            # SQLAlchemy Core — works against both backends
│   │
│   ├── services/                 # use-cases the UI calls; no Streamlit imports
│   │   ├── events.py             # filter/search/aggregate
│   │   ├── narratives.py         # narrative prevalence, actor mix, geographic spread
│   │   ├── campaigns.py          # campaign timeline + linked events/narratives
│   │   ├── posture.py            # current posture state queries (point-in-time)
│   │   ├── timeline.py
│   │   └── map_view.py
│   │
│   ├── auth/                     # AuthProvider Protocol; v0.1 = NoneAuthProvider
│   │   ├── base.py
│   │   ├── none_provider.py
│   │   ├── streamlit_authenticator.py   # team-mode stub
│   │   └── oidc_header.py               # enclave-mode stub
│   │
│   ├── secrets/                  # SecretsProvider Protocol; v0.1 = EnvSecretsProvider
│   │   ├── base.py
│   │   ├── env_provider.py
│   │   ├── file_provider.py             # /run/secrets/* stub
│   │   └── vault_provider.py            # stub
│   │
│   ├── ui/                       # Streamlit — isolated and replaceable
│   │   ├── app.py
│   │   ├── pages/
│   │   │   ├── 1_Map.py                  # landing: folium + filters + non-geo panel + posture-toggle
│   │   │   ├── 2_Timeline.py
│   │   │   ├── 3_Narratives.py           # NEW: narrative cards, prevalence, actor mix
│   │   │   ├── 4_Campaigns.py            # NEW: campaign view (events + narratives bundled)
│   │   │   ├── 5_Posture.py              # NEW: continuous OOB / footprint snapshot
│   │   │   ├── 6_Event_Detail.py
│   │   │   ├── 7_Sources.py              # ingest health: traffic-light grid
│   │   │   └── 8_Upload.py               # CSV upload
│   │   ├── components/
│   │   │   ├── map_panel.py
│   │   │   ├── non_geo_panel.py          # events with geo_precision in {UNKNOWN, REGION, COUNTRY}
│   │   │   ├── timeline_panel.py
│   │   │   ├── narrative_card.py         # NEW
│   │   │   ├── campaign_strip.py         # NEW
│   │   │   ├── posture_layer.py          # NEW: map overlay for current state
│   │   │   ├── dime_fil_chips.py         # NEW: filter chips for DIME-FIL elements
│   │   │   ├── translation_toggle.py     # NEW: original/translated side-by-side
│   │   │   ├── filters.py
│   │   │   └── detail_drawer.py
│   │   └── theme.py
│   │
│   └── cli.py                    # typer: ingest, migrate, geocode-batch, translate-batch,
│                                 #         narrative-tag, posture-rebuild, dlq-replay, doctor
│
├── scripts/
│   ├── bootstrap_dev.ps1         # Windows-native first-run
│   ├── fetch_geo_assets.py       # downloads/vendors AOR + country geojson + GeoNames
│   ├── fetch_translation_models.py     # downloads Argos models for ru, zh, ko, fa
│   └── build_offline_wheels.ps1
│
├── wheels/                       # gitignored; populated for air-gapped builds
│
└── tests/
    ├── unit/
    │   ├── test_schema.py
    │   ├── test_dedup.py
    │   ├── test_theaters.py
    │   ├── test_narratives.py
    │   ├── test_dime_fil.py
    │   ├── test_posture_derive.py
    │   └── adapters/             # canned-fixture test per adapter
    ├── fixtures/
    └── integration/
        ├── test_ingest_to_storage.py
        ├── test_translation_pipeline.py
        └── test_posture_bitemporal.py
```

---

## Canonical Schema (`core/schema.py`)

Pydantic v2. Lock these contracts in step 1; every adapter, storage backend, and UI component agrees on them.

### `IndicatorEvent` (additions to original plan are **bold**)

- **Identity**: `event_id` (UUID), `dedup_hash`, `schema_version`, `adapter`, `adapter_version`, `ingested_at`
- **Taxonomy**: `event_category` (enum: POSTURE / SECCOOP / GRAYZONE / DIPLOMATIC), `event_subcategory` (controlled vocab), `cameo_code`, `cameo_quad`
- **Doctrinal cross-cut**: **`dime_fil: set[Enum]`** — multi-valued; an event can be both Information and Military (e.g., a press event around a strike). Drives the DIME-FIL filter chips.
- **Actors**: `actor_primary` (ActorRef), `actor_secondary` (list), `target` (nullable), `actor_alignment`
- **Geography**: `theater`, `country_iso3`, `admin1`, `place_name`, `lat`, `lon`, `geo_precision`, `is_maritime`
- **Time**: `datetime_event` (UTC), `datetime_event_precision`, `datetime_observed`, `datetime_published`
- **Provenance**: `sources` (list of SourceRef), `source_tier`, `language` (BCP-47)
- **Content**: `headline`, `summary`, `raw_text`, **`raw_language`**, **`translated_text` (nullable)**, **`translated_summary` (nullable)**, **`translation_provider` (nullable)**, **`translation_quality` (0..1, nullable)**, `entities`
- **Narrative linkage**: **`narrative_links: list[NarrativeLink]`** — each `{narrative_id, stance: ADVANCES/CONTESTS/NEUTRAL, confidence}`
- **Campaign linkage**: **`campaign_ids: list[UUID]`** — events can belong to multiple campaigns
- **Quality**: `confidence` (0..1), `corroboration_count`, `tags`

### `Narrative` (new)

- `narrative_id` (UUID, stable)
- `name` (short label, e.g., "NATO encirclement")
- `description`
- `seed_keywords` (curated list)
- `seed_phrases` (curated list, multi-language)
- `embedding` (cached vector for cosine matching; nullable for keyword-only narratives)
- `aligned_actors: list[ActorRef]` (who tends to advance this narrative)
- `opposed_actors: list[ActorRef]` (who tends to contest)
- `dime_fil: set[Enum]` (which DIME-FIL elements this narrative operates through)
- `theaters: set[Enum]` (where it shows up)
- `first_observed: datetime`
- `last_observed: datetime`
- `event_count: int` (denormalized cache)
- `prevalence_30d: float` (rolling, denormalized)
- `source_status: Enum` — SEED (analyst-curated, in `narratives_seed.yaml`) / DERIVED (clustered from data) / MERGED
- `notes` (analyst commentary)

### `Campaign` (new)

- `campaign_id` (UUID, stable)
- `name`
- `description`
- `actor_primary` (ActorRef)
- `actor_targets` (list)
- `dime_fil: set[Enum]`
- `theaters: set[Enum]`
- `start_estimated: datetime`
- `end_estimated: datetime` (nullable; ongoing campaigns)
- `event_count: int`
- `narrative_ids: list[UUID]` (the talking-point set the campaign rides on)
- `confidence: float` (how strongly do we think this is a coordinated effort?)
- `source_status: Enum` — SEED / SUGGESTED / CONFIRMED — campaigns require analyst confirmation before they show as confirmed; auto-suggestions sit in a review queue
- `notes`

### `PostureFact` (new — bitemporal)

- `fact_id` (UUID)
- `actor: ActorRef` (whose posture)
- `subject: ActorRef | None` (against/with whom; null for unilateral facts like "base active")
- `fact_type: Enum` — BASE_ACTIVE / FORCES_ROTATION / EXERCISE_ONGOING / AGREEMENT_IN_FORCE / FONOP_CADENCE_30D / ADIZ_INCURSION_RATE / DEPLOYMENT
- `theater: Enum`
- `country_iso3: str | None`
- `lat / lon / geo_precision`
- `value: dict` — fact-type-specific payload (e.g., `{count: 7, units: ["VFA-115"]}` or `{cadence_per_month: 2.3}`)
- `valid_from: datetime` — when this state began (event time)
- `valid_to: datetime | None` — when it ended (null = current)
- `recorded_at: datetime` — when we wrote this row (transaction time; for audit)
- `derived_from_event_ids: list[UUID]` — provenance chain back to events
- `confidence: float`

Bitemporal because: posture facts get re-derived as new events arrive (e.g., a port call event closes a "vessel deployed to X" fact). We must answer both "what was true on date D?" *as we knew on date D* and *as we know now*. Standard pattern; one extra column versus naive.

### Field-design rationale highlights

- **`dime_fil` is a set, not a single value.** A press event around a Taiwan-strait FONOP is simultaneously Diplomatic (signal to allies) + Information (signal to PRC) + Military (the actual transit). Forcing a single value loses that.
- **`translation_*` fields are nullable**, populated only when source language ≠ English. Original `raw_text` always retained so re-translation with a better model is cheap.
- **Narrative `source_status`** distinguishes *seed* (analyst-curated, version-controlled in YAML) from *derived* (clustered from observation). Seed narratives are the audit trail. Derived narratives must surface explicitly with that label, because clustering creates apparent narratives where there is only data shape.
- **Campaign `source_status` requires analyst confirmation** before campaigns are surfaced as "confirmed" in the UI. Auto-suggested campaigns live in a review queue. Falsely declaring a campaign is a much worse error than missing one.
- **PostureFact bitemporality** is the only honest way to handle "what was the posture in INDOPACOM on 2026-03-12, as analysts knew on that date" vs. "as we know now after retroactively learning a deployment had quietly started a month earlier."

---

## Ingest Pipeline

### Stage 0 — adapter contract (unchanged)

`fetch → parse → normalize`. Each stage fails differently and is recoverable independently. Raw payloads always written to `data/raw/<source>/<yyyy-mm-dd>/` before any parse. Failures DLQ rather than blocking the run.

### Stage 1 — translation (new, runs after parse, before normalize)

- `Translator` Protocol with `translate(text, source_lang, target_lang='en') -> TranslationResult`.
- **Default implementation: `ArgosTranslator`** — Argos Translate, offline neural MT, models vendored in `data/translation/` for `ru`, `zh`, `ko`, `fa`. Air-gap clean. Quality is moderate, sufficient for triage and clustering.
- **Stub: `LLMTranslator`** — calls a configured LLM endpoint for higher-quality translation when connectivity is permitted. Adapter exists, disabled by default.
- Translation result populates `translated_text`, `translated_summary` (computed via extractive summarization on translated_text), `translation_provider`, `translation_quality` (a deterministic score: model confidence × text-length-vs-truncation × language-pair quality prior).
- Translation failures DLQ; original-language text is still retained as `raw_text` and the event is still ingested with `translated_text=None`. Better to have an English-light event than no event.

### Stage 2 — DIME-FIL tagging (new)

- `dime_fil_tag.py` runs deterministic classifier rules from `config/dime_fil.yaml`.
- Rules are keyword + actor + event_subcategory triggers. E.g., "FMS_NOTIFICATION" → {Military, Economic}. "ADIZ_INCURSION" → {Military, Information}.
- v0.1 = rule-based only. v0.2 may add embedding-similarity-against-DIME-element-prototypes as a second signal.
- Multi-valued output; rules are additive.

### Stage 3 — narrative tagging (new)

- `narrative_tag.py` matches event content against the narrative library:
  - **Pass 1 (keyword)**: every Narrative with `seed_keywords` — substring/regex match against `headline + summary + translated_summary`. Fast, deterministic, audit-friendly.
  - **Pass 2 (embedding cosine, v0.2)**: for narratives with embeddings, compute event-text embedding (sentence-transformers, CPU-friendly model like `all-MiniLM-L6-v2`), cosine-match against narrative embeddings above threshold. Disabled in v0.1 if it adds time pressure; ships in v0.2.
- Each match emits a `NarrativeLink` with `stance` inferred from sentiment heuristics + actor alignment vs. narrative's `aligned_actors`. v0.1 stance heuristic: actor in `aligned_actors` → ADVANCES; in `opposed_actors` → CONTESTS; otherwise NEUTRAL. Crude but explicit.
- Confidence scoring per link. Below threshold = no link recorded (do not flood the data with weak links).

### Stage 4 — geocoding (unchanged)

Offline-first via vendored GeoNames cities500 + maritime feature polygons + AOR point-in-polygon. `PeliasGeocoder` stub for hardened deploy.

### Stage 5 — deduplication (unchanged)

Layer 1 hash (synchronous), Layer 2 fuzzy (async suggest-only in v0.1).

### Stage 6 — posture derivation (new, runs after dedup)

- `posture_derive.py` consumes new events and emits `PostureFact` transitions:
  - "Carrier strike group enters Taiwan Strait" → emits or extends `FONOP_CADENCE_30D` and `FORCES_ROTATION` facts.
  - "MoU signed for basing rights at Subic" → opens `AGREEMENT_IN_FORCE` fact, `valid_from = signing date`, `valid_to = NULL`.
  - "Joint exercise concluded" → closes `EXERCISE_ONGOING` fact.
- Rules in code (per fact_type); no general-purpose ML.
- Bitemporal updates: when a new event reveals a fact began earlier than previously recorded, we close the existing row (set `valid_to`), open a new row with the corrected `valid_from`, and the audit trail (`recorded_at`) preserves both. Standard SCD-2 pattern.

### Stage 7 — campaign suggestion (v0.2, scaffolded in v0.1)

- `campaigns.py` proposes candidate campaigns by clustering events along `(actor_primary, theater, target, time-window, narrative overlap)`. Candidates write to a review queue, never auto-confirmed.

### Scheduling

APScheduler in a dedicated worker container, configured by `sources.yaml`. Each adapter declares its cron in YAML. CLI `phase-zero ingest --source=<name> --since=<date>` runs the same code path manually.

### Observability

`ingest_runs` table: one row per (source, run_started, run_finished, items_fetched, items_translated, items_normalized, items_failed_translate, items_failed_normalize, error_summary). `Sources` page renders a traffic-light grid. Without this, scraper or translator drift is invisible.

---

## Storage

**Postgres + PostGIS in Docker, default from day 1.**

Tables:

- `events` — wide; `geometry(Point, 4326)` + GiST; `dime_fil` as `text[]`; `narrative_links` as JSONB.
- `events_sources` — join for `sources[]`.
- `narratives` — including `embedding` as `vector(384)` if `pgvector` is available, else JSONB float array (config-toggleable).
- `event_narratives` — join with stance + confidence + matched_pass (keyword/embedding).
- `campaigns` — including review status.
- `event_campaigns` — join.
- `narrative_campaigns` — join.
- `posture_facts` — bitemporal; partial index on `valid_to IS NULL` for fast "current state" queries.
- `posture_fact_events` — provenance join.
- `ingest_runs` — observability.
- `dedup_review` — fuzzy near-dup queue.
- `campaign_review` — campaign suggestion queue.

**`pgvector` extension is optional**; if not installed, narrative similarity falls back to in-Python cosine on JSONB-stored vectors. Slower but works. Hardened enclave deploys may not allow `pgvector`; this keeps that swap mechanical.

`DuckDBRepository` parity implementation continues as a forcing function for portability. Embedding similarity in DuckDB is an in-Python pass; acceptable for the smaller datasets the DuckDB path is meant to serve.

Alembic migrations from the start.

---

## Map (v0.1: folium)

- folium `Marker` + `MarkerCluster` for events.
- GCC AOR polygons via `GeoJson` with hover tooltips and a legend note that boundaries are approximate.
- **Posture overlay (new)**: a separate `FeatureGroup` toggled by a sidebar control, rendering `PostureFact` rows where `valid_to IS NULL` as semi-transparent polygons (basing/agreement footprint) and styled markers (forces present, exercises ongoing). Designed so events and posture can be viewed together or separately.
- **Narrative-flow overlay (v0.2)**: a third toggleable layer drawing weighted lines from actor centroids to event locations colored by narrative, with thickness = event count in the filtered window. Aspirational in v0.1, planned for v0.2.
- Pin click → Streamlit session state → detail drawer → linked timeline view + narrative chips.
- Tile source configurable; defaults to Carto Positron for dev. Hardened deploy: self-hosted TileServer-GL serving MBTiles vendored in `data/geo/tiles/`.
- **Pydeck swap planned for v0.3** when typical filter views exceed ~5k pins.

---

## Non-geo Events Side Panel (v0.1)

`ui/components/non_geo_panel.py`. Renders events matching the active filter set with `geo_precision in {UNKNOWN, REGION, COUNTRY}` as a compact list (headline, actor, date, source tier, narrative chips, DIME-FIL chips, click → detail drawer). Info-ops, cyber, lawfare, and diplomatic-readout events stay visible without faking pin precision.

---

## v0.1 OSINT Feed Set (aggressive — all free)

| Source | Method | Tier | Language | Adapter complexity |
|---|---|---|---|---|
| DVIDS | API (free key) | OFFICIAL_USG | en | Low |
| DOD News | RSS | OFFICIAL_USG | en | Low |
| EUCOM / INDOPACOM / AFRICOM / CENTCOM / SOUTHCOM / NORTHCOM press | RSS/HTML | OFFICIAL_USG | en | Low (×6) |
| State Dept | RSS | OFFICIAL_USG | en | Low |
| USNI Fleet & Marine Tracker | HTML scrape | OPEN_ACADEMIC | en | Medium |
| TASS English | RSS | STATE_MEDIA | en | Low |
| RIA Novosti EN | RSS | STATE_MEDIA | en | Low |
| PLA Daily English | RSS | STATE_MEDIA | en | Low |
| **PLA Daily Chinese (raw)** | RSS / HTML | STATE_MEDIA | zh | **Medium (translation pipeline)** |
| Xinhua English | RSS | STATE_MEDIA | en | Low |
| KCNA Watch (English aggregator) | RSS | STATE_MEDIA | en | Low |
| **KCNA Korean (raw)** | RSS / mirror | STATE_MEDIA | ko | **Medium (translation pipeline)** |
| IRNA / PressTV | RSS | STATE_MEDIA | en | Low |
| MoD/MFA generic | RSS via `rss_generic` + `sources.yaml` | OFFICIAL_FOREIGN | varies | Low (config rows) |

**Excluded**: ACLED (license). **Deferred to v0.3**: GDELT 2.0 (volume + noise; needs strict CAMEO/actor allowlists). **Scaffolded but disabled**: imagery (Planet, Sentinel-2), AIS (Spire, MarineTraffic), social-media (X, Telegram, VK), commercial intel (Janes, Recorded Future, Dataminr, Stratfor).

The `_imagery/`, `_ais/`, `_social/`, and `_commercial/` directories ship with adapter shells implementing the Protocol but `default_enabled=False`. Each has a README explaining the ToS, rate limits, and ethical considerations for activation.

---

## Hardening Upgrade Plan

Three swap dimensions, each behind a Protocol with an air-gap-clean default:

- **Storage**: `Repository` Protocol; `PHASE_ZERO_STORAGE=postgres|duckdb`; `DATABASE_URL` env var.
- **Auth**: `AuthProvider` Protocol; v0.1 `NoneAuthProvider`. Team mode = `StreamlitAuthenticatorProvider`. Enclave mode = `OIDCHeaderAuthProvider` trusting upstream reverse-proxy headers (oauth2-proxy / enclave SSO). Selected by `PHASE_ZERO_AUTH`.
- **Secrets**: `SecretsProvider` Protocol; `EnvSecretsProvider` → `FileSecretsProvider` (`/run/secrets/*`) → `VaultSecretsProvider` stub.
- **Translation**: `Translator` Protocol; `ArgosTranslator` (offline) → `LLMTranslator` (when permitted) → enclave-approved provider. Selected by `PHASE_ZERO_TRANSLATOR`.
- **Geocoder**: `OfflineGazetteerGeocoder` → `PeliasGeocoder` (self-hosted) for hardened deploys.
- **Embedding model**: `EmbeddingModel` Protocol; v0.2 default `SentenceTransformersEmbedder` with a small CPU model vendored. Air-gap clean.

**Air-gap**: every Python dep installable from `wheels/`; Argos translation models vendored in `data/translation/`; map tiles vendored in `data/geo/tiles/`; Natural Earth + GeoNames vendored in `data/geo/`. No hardcoded external URLs in the UI layer. CLI `phase-zero doctor` verifies connectivity-free startup including translation.

---

## Dependencies

Core:

```
streamlit>=1.36
pydantic>=2.7
pydantic-settings>=2.3
sqlalchemy>=2.0
alembic>=1.13
psycopg[binary]>=3.1
duckdb>=1.0
geoalchemy2>=0.15
shapely>=2.0
pyproj>=3.6
folium>=0.16
streamlit-folium>=0.20
pandas>=2.2
pyarrow>=16
httpx>=0.27
feedparser>=6.0
selectolax>=0.3
apscheduler>=3.10
typer>=0.12
structlog>=24.1
python-dateutil>=2.9
tenacity>=8.3
datasketch>=1.6
rapidfuzz>=3.9
python-dotenv>=1.0
pyyaml>=6.0
argostranslate>=1.9                # offline neural MT
sentencepiece>=0.2                 # tokenizer for translation models
```

v0.2 additions (deferred install):

```
sentence-transformers>=2.7         # narrative embeddings; CPU-friendly model
pgvector>=0.2                      # optional; falls back if absent
```

Scaffolded-only (not installed in v0.1, listed in pyproject extras):

```
[project.optional-dependencies]
imagery   = ["planet>=2.0", "sentinelsat>=1.2", "rasterio>=1.3"]
ais       = ["pyais>=2.5"]
social    = ["telethon>=1.34", "tweepy>=4.14"]
commercial= []                     # adapters use httpx; no extra deps
```

Total v0.1 install footprint stays under ~600MB including translation models. Manageable for the air-gap wheel bundle, larger than the original plan.

---

## Phasing

### v0.1 — Useful from day 1 (~3–4 weeks)

1. Scaffold: `pyproject.toml`, `docker-compose.yml` with Postgres+PostGIS, `Dockerfile`, pre-commit, `.gitattributes`, PowerShell + bash bootstrap scripts. Commit `PLAN.md` to the repo.
2. `core/schema.py` complete: `IndicatorEvent`, `Narrative`, `Campaign`, `PostureFact`. Plus `taxonomy.py`, `dime_fil.py`, `theaters.py`, `hashing.py`, `confidence.py`, `time.py`, `narratives.py` (keyword matching), `posture.py` (rule-based derivation).
3. `storage/base.py` Protocol; `storage/postgis_repo.py` with Alembic initial migration covering all tables (events, narratives, campaigns, posture_facts, joins, queues); `storage/duckdb_repo.py` parity; `storage/queries.py`.
4. `ingest/base.py` Protocol; `normalize.py`; `dedup.py` (layer 1 hash; layer 2 logged-only); `geocode.py`; `translate.py` (`ArgosTranslator` default); `dime_fil_tag.py` (rule-based); `narrative_tag.py` (keyword pass only); `posture_derive.py`; `dlq.py`.
5. **All 17 free-OSINT adapters** including raw-language PLA Daily Chinese and KCNA Korean exercising the translation pipeline end-to-end. `csv_upload.py`. The `_imagery/`, `_ais/`, `_social/`, `_commercial/` directories all populated with disabled scaffolds + READMEs.
6. APScheduler worker container wired from day 1.
7. UI pages: Map (folium + AOR overlays + filters + non-geo panel + posture toggle), Timeline, **Narratives** (cards listing seed narratives + their event counts + actor mix + theater spread), **Campaigns** (placeholder list of seed campaigns + their linked events; review-queue tab empty in v0.1), **Posture** (table + map of current `PostureFact` rows by actor / theater), Event Detail (with translation toggle, narrative chips, DIME-FIL chips, campaign chips), Sources (ingest health), Upload.
8. `config/narratives_seed.yaml` populated with 20–30 well-known narratives (e.g., "NATO encirclement," "One-China principle," "rules-based international order," "BRI win-win cooperation," "DPRK self-reliance," "Western color revolutions," "Houthi resistance to Zionist-American axis"). Curated, version-controlled. The seed list is the audit trail.
9. `config/campaigns_seed.yaml` with 5–10 known historical or active campaigns as fixtures.
10. `data/geo/`: Natural Earth countries, AOR polygons (with honest "approximate" legend), maritime features, GeoNames cities500.
11. `data/translation/`: Argos models for ru/zh/ko/fa downloaded by `scripts/fetch_translation_models.py`, then vendored.
12. Three demo CSV seeds in `data/seeds/`.
13. CLI: `migrate`, `ingest`, `translate-batch` (re-run translation on existing rows after model update), `narrative-tag` (re-run narrative tagging), `posture-rebuild` (re-derive posture facts from events; bitemporal-safe), `geocode-batch`, `dlq-replay`, `doctor`.
14. `README.md` with PowerShell-native quickstart.

### v0.2 — Deeper analytics and reliability (~2 weeks)

1. **Embedding-based narrative pass**: `SentenceTransformersEmbedder`, `narrative_tag.py` Pass 2, narrative embeddings cached in DB. Match threshold tuned against seed narratives + manually-tagged validation set.
2. **Campaign suggestion engine**: `campaigns.py` clusters events along `(actor_primary, theater, target, time-window, narrative overlap)` and writes candidates to `campaign_review`. Manual approval surface in the Campaigns page.
3. **Narrative-flow map overlay**: weighted lines from actor centroids to event locations, colored by narrative, opacity by recency.
4. **Framing diff component** on event detail: when `corroboration_count > 1` across tiers, show source snippets side-by-side (with translation toggles for non-English sources) so analysts see how TASS, DVIDS, Xinhua, and Reuters frame the same event.
5. Layer 2 fuzzy dedup writing to `dedup_review`; manual review surface in UI.
6. URL-query-param filter persistence (shareable views).
7. Theater dashboard tiles: count by category × tier × week per AOR, plus narrative prevalence sparklines per actor per theater.
8. First production Dockerfile target and `docker-compose.prod.yml` with reverse-proxy overlay (built and verified, not deployed).
9. Tightened `confidence` scoring using corroboration data after v0.1 has run for several weeks.

### v0.3 — Scale and richer signal (~2 weeks)

1. **Map swap to pydeck**: `ScatterplotLayer` + `HexagonLayer` + `LineLayer` for narrative flows, click-through to existing detail drawer. Folium kept available behind `PHASE_ZERO_MAP=folium|pydeck` for one release.
2. **GDELT 2.0** adapter, behind strict CAMEO + actor allowlists, tier=`WIRE_NEWS`.
3. Auto-merge on layer 2 dedup above conservative threshold; manual review for the band below.
4. **Auto-merge on campaign suggestions** above conservative threshold; review queue for the band below.
5. `streamlit-authenticator` provider wired (team mode becomes real).
6. Air-gap build script + wheel bundle CI job.

### v0.4 — Deferred but planned

- **Imagery / AIS adapter activation** (Planet/Sentinel-2/Spire/MarineTraffic) when keys are procured. Posture-facts schema already supports it (e.g., `BASE_ACTIVE` facts derived from confirmed imagery presence).
- **Social-media adapter activation** (X/Telegram/VK) — only after legal/ToS review for the deployment tier in question. Narrative-tagging pipeline already supports the volume.
- **Commercial intel adapter activation** when licensed.
- NER for entity extraction (spaCy) — promotes `entities` field from raw mentions to canonical IDs.
- Self-hosted Pelias geocoder.
- OIDC provider implementation.
- Audit log.
- Export to CSV / GeoJSON.
- Threshold-breach alerting (e.g., notify when adversary narrative prevalence in a theater spikes >2σ).

---

## Risks and Mitigations

- **Narrative reification**: the most dangerous failure mode of a "narrative mapping system" is declaring narratives that are actually our own framing imposed on noisy data. **Mitigation**: every narrative has a `source_status` of SEED (analyst-curated, version-controlled in YAML) or DERIVED (clustered from data). The UI labels them. SEED narratives are the audit trail. DERIVED narratives surface explicitly with that label so a viewer is never tricked into thinking an analyst confirmed something a clustering algorithm produced.
- **Campaign over-claiming**: even more dangerous than narrative reification. Linking unrelated events into a "campaign" is a strong analytic claim and false-positives have outsized consequences. **Mitigation**: campaigns require analyst confirmation before showing as confirmed; auto-suggested campaigns sit in a review queue with confidence and linkage rationale. The UI never silently elevates a SUGGESTED campaign to CONFIRMED.
- **Translation quality and silent error**: machine-translated content reads naturally but can be subtly wrong, and downstream narrative-tagging is then keyword-matching against a flawed translation. **Mitigation**: store original `raw_text` always; surface `translated_text` with a clear "machine-translated" badge in the UI; show `translation_quality` score; analyst can toggle to original; provide CLI `phase-zero translate-batch` to re-translate when a better model arrives.
- **Posture-from-events lossiness**: state derived purely from event streams misses things never reported as events (quiet base activations, classified deployments). **Mitigation**: be explicit that `PostureFact` is "open-source-observed posture," not ground truth. Imagery and AIS adapters (scaffolded for v0.4) are the eventual fix. UI legend is honest about this limitation.
- **DIME-FIL tagging false-positives**: rule-based multi-element tagging risks over-tagging events as "all of D, I, M, E" because they touch every dimension trivially. **Mitigation**: rules in `config/dime_fil.yaml` are conservative by default — an event is tagged with an element only if a strong indicator is present (specific subcategory, specific actor type, specific keyword set), not just "this happened in a country."
- **Social-media ToS / legal exposure**: X (paid API), Telegram (TOS-restricted automation), VK (sanctions and platform restrictions). **Mitigation**: adapters are scaffolded but disabled; ToS readme per adapter; activation requires explicit operator decision per deployment tier; never ship with default-enabled.
- **Source format drift breaks scrapers silently**: same as before — `Sources` health page + DLQ are mandatory v0.1, not nice-to-have.
- **Folium pin-count cliff** around a few thousand pins. Plan the pydeck swap in v0.3 *before* it gets painful.
- **Geocoding ambiguity for sub-state actors**: maritime militia, Wagner, Houthi. Use `geo_precision`; render REGION/COUNTRY events in the non-geo panel, not as fake points.
- **Dedup of differently-framed coverage**: layer 1 hash catches the bulk; layer 2 stays *suggest-only* in v0.1; auto-merge only after threshold calibration in v0.3.
- **GCC AOR polygon ambiguity** — UCP boundaries (especially maritime) are not published as a clean public shapefile. Approximations required; flag in UI legend.
- **Time zones**: store UTC; render in user's local zone; detail drawer shows source timestamps in original tz. 3 AM ADIZ incursions ≠ noon ones.
- **Windows/Linux parity**: dev on Windows, prod on Linux containers. `pathlib` everywhere, `.gitattributes` LF, CI on both.
- **Streamlit reruns** at scale: push aggregation into SQL, cache aggressively, ship aggregated GeoJSON to the map. Beyond ~10 concurrent users, the answer is the documented FastAPI+React swap.
- **`pgvector` availability** in hardened enclaves: not guaranteed. Embedding queries fall back to in-Python cosine on JSONB. Confirmed at startup; logged.

---

## Critical Files (in build order)

1. `C:\Users\CN\.claude\Project1\src\phase_zero\core\schema.py` — `IndicatorEvent`, `Narrative`, `Campaign`, `PostureFact`. The contract every other module agrees on. Do not start adapters before this stabilizes.
2. `C:\Users\CN\.claude\Project1\config\taxonomy.yaml`, `config\dime_fil.yaml`, `config\theaters.yaml`, `config\narratives_seed.yaml`, `config\campaigns_seed.yaml` — controlled vocabularies and audit-traceable seed lists.
3. `C:\Users\CN\.claude\Project1\src\phase_zero\storage\base.py` and `storage\queries.py` — Repository Protocol and dialect-neutral queries.
4. `C:\Users\CN\.claude\Project1\src\phase_zero\storage\migrations\` — initial Alembic migration for ALL tables (events, narratives, campaigns, posture_facts, joins, queues, ingest_runs).
5. `C:\Users\CN\.claude\Project1\src\phase_zero\ingest\base.py` — `SourceAdapter` Protocol.
6. `C:\Users\CN\.claude\Project1\src\phase_zero\ingest\translate.py` — `Translator` Protocol + `ArgosTranslator`. Critical for adversary state-media adapters.
7. `C:\Users\CN\.claude\Project1\src\phase_zero\core\posture.py` and `ingest\posture_derive.py` — bitemporal posture-fact rules. Get the SCD-2 update logic right early; retroactive fixes are painful.
8. `C:\Users\CN\.claude\Project1\config\sources.yaml` — registry that turns adapter code into operationally enabled feeds per environment.
9. `C:\Users\CN\.claude\Project1\docker-compose.yml` — Postgres+PostGIS + worker + app.
10. `C:\Users\CN\.claude\Project1\src\phase_zero\ui\pages\1_Map.py`, `3_Narratives.py`, `4_Campaigns.py`, `5_Posture.py` — the four primary user-facing surfaces.

No reusable existing functions or utilities — greenfield repo.

---

## Verification

End-to-end on Windows 11 + Docker Desktop:

1. **Bootstrap**: `pwsh scripts/bootstrap_dev.ps1` — generates `.env`, vendored geo + translation assets in place, AOR polygons composed.
2. **Stack up**: `docker compose up -d` — three healthy containers (`db`, `worker`, `app`).
3. **Migrate**: `docker compose run --rm app phase-zero migrate` — Alembic applies all schemas.
4. **Air-gap regression**: `docker compose run --rm app phase-zero doctor` — confirms map renders, queries return, **translation runs offline**, all without outbound HTTP. Must pass on every release.
5. **Single English-source ingest**: `docker compose run --rm app phase-zero ingest --source=dvids --since=2026-04-01` — fetch → parse → normalize → dime_fil_tag → narrative_tag → geocode → posture_derive → upsert. Verify events have DIME-FIL chips and narrative links populated where seed narratives match.
6. **Single non-English-source ingest**: `docker compose run --rm app phase-zero ingest --source=pla_daily_cn --since=2026-04-01` — exercises the translation pipeline. Verify `translated_text` populated, narrative-matching ran on translated content, original text retained in `raw_text`, `translation_quality` recorded.
7. **All adapters one cycle**: `docker compose run --rm app phase-zero ingest --since=2026-04-01` — every enabled adapter runs once. Inspect `data/dlq/` for failures and `ingest_runs` for traffic-light status. No adapter category is silently broken.
8. **Posture rebuild**: `docker compose run --rm app phase-zero posture-rebuild` — re-derive `PostureFact` rows from event history, bitemporal-safe (no row deletion; `valid_to` updates only).
9. **Open the dashboard**: `http://localhost:8501`. Confirm:
   - Map renders pins in all six AORs.
   - Posture overlay toggle reveals current footprint polygons.
   - Filter to `theater=INDOPACOM, actor_alignment=ADVERSARY, dime_fil contains INFORMATION` — pins reduce; non-geo panel filters in lockstep; narrative chips visible.
   - Click a pin → detail drawer with translation toggle (where applicable), narrative chips, DIME-FIL chips, campaign chips.
   - Narratives page lists seed narratives with non-zero counts and actor mix.
   - Campaigns page lists seed campaigns with linked events; review queue tab is present (empty in v0.1).
   - Posture page shows current `PostureFact` rows by actor/theater.
10. **CSV upload**: upload a sample CSV from `data/seeds/`, preview, commit, see events appear on map and in timeline within seconds and pick up DIME-FIL + narrative tags.
11. **Storage parity**: `PHASE_ZERO_STORAGE=duckdb docker compose run --rm app pytest tests/integration/test_ingest_to_storage.py` — DuckDB Repository passes. Keeps the hardening upgrade path honest.
12. **Bitemporal regression**: `pytest tests/integration/test_posture_bitemporal.py` — verifies that re-running `posture-rebuild` after replaying older events produces correct `valid_from`/`valid_to`/`recorded_at` columns; existing rows are not silently mutated.
13. **Translation regression**: `pytest tests/integration/test_translation_pipeline.py` — fixture Chinese/Korean/Russian inputs produce expected English outputs (within tolerance), DLQ on failure, original retained.
14. **Pre-commit + tests**: `pre-commit run --all-files` and `docker compose run --rm app pytest -q` — all green.
