# v0.2 Design Addendum — Disinformation Impact & Cognitive-Warfare Layer

**Status:** Design draft, awaiting review.
**Depends on:** v0.1 walking skeleton (PR #1: `v0.1-walking-skeleton`).
**Source:** EU DisinfoLab, *Decoding Disinformation Impact: Frameworks and Indicators — A Comparative Study* (30 Sept 2025).
<https://www.disinfo.eu/publications/decoding-disinformation-impact-frameworks-and-indicators-a-comparative-study/>

---

## Context

The v0.1 plan elevated `Narrative` and `Campaign` to first-class objects but
left "impact" and "cognitive warfare" measurement implicit. The EU DisinfoLab
comparative study surveys six frameworks — three lifecycle (ABCDE, DISARM
Red/Blue, CIB Detection Tree) and three impact-focused (Breakout Scale,
Impact-Risk Index, Response-Impact). They converge on a small set of
measurable axes — **reach**, **harm dimensions**, **amplifier composition**,
**offline action**, and the distinction between **effective and potential
impact** — but disagree about how to weight them. The study is candid that
"assessing the effective or potential impact of disinformation remains one of
the biggest challenges in the field."

This addendum extends v0.1's schema and UI to mirror that consensus without
overclaiming. It doesn't pick a winner among the frameworks; it stores enough
to render any of them and lets the analyst (or downstream automation)
weight them.

The goal is **proxy-impact measurement done honestly**, not cognitive-effect
measurement we can't actually do from OSINT.

---

## Frameworks mirrored

Each framework gets a one-paragraph statement of what it does, what it asks
for, and how we hold the data it needs.

### ABCDE — Actor, Behavior, Content, Distribution, Effect
A lifecycle taxonomy — what's the *actor*, what *behavior* are they
exhibiting, what's the *content*, how is it *distributed*, what's the
*effect*. Largely already covered by v0.1's `actor_primary`,
`event_subcategory`, `headline`/`raw_text`, `sources`, and (newly) the
impact fields below. ABCDE is a labeling discipline, not a scoring one.

### DISARM Red & Blue
Open framework structured like ATT&CK but for influence operations — *Red*
catalogs adversary tactics, techniques, sub-techniques; *Blue* catalogs
counter-operations. We add `disarm_tactics` and `disarm_techniques` fields
to `Campaign` (and optionally to high-confidence individual events).
Mapping config lives in `config/disarm.yaml`, version-controlled like the
other taxonomies.

### CIB Detection Tree (Coordinated Inauthentic Behavior)
A decision tree that surfaces evidence of coordination — duplicate posting
patterns, account-creation clusters, network-graph signatures. We hold
the *evidence* in a structured `cib_evidence` JSON field on `Campaign`,
not the score itself, because the tree's branches can be re-traversed as
evidence accumulates.

### Breakout Scale (Ben Nimmo / Brookings)
A 1-to-6 scale of how far an operation has "broken out" — from a single
community to mainstream pickup. We add `breakout_stage` (1-6) on
`Narrative`, with explicit annotation of what triggered each stage.
Nimmo's framing is deliberately skeptical of raw metrics; we honor that
by requiring stage upgrades to cite the evidence (specific events that
crossed a threshold), not just "events_30d > N".

### Impact-Risk Index (EU DisinfoLab)
Recently updated by the publishers of the comparative study; specifies
indicators to score the *risk* of an individual hoax. We add
`impact_risk_score` (0-1) on `Narrative`, with a derivation breakdown
saved alongside it (`impact_risk_components`) so analysts can audit the
score and tune the weighting per deployment.

### Response-Impact Framework
Pairs each disinformation incident with the response it provoked
(rebuttal, fact-check, platform action). We add `CounterNarrative` as a
new first-class object — see Schema below.

---

## Schema additions

### `Narrative` — new fields

```python
# Quantitative impact (derived; recomputed nightly)
breakout_stage: int | None              # 1..6 (Nimmo); None if unknown
breakout_stage_evidence: list[UUID]     # event_ids that triggered the stage

impact_risk_score: float | None         # 0..1 (EU DisinfoLab IRI)
impact_risk_components: dict            # named-weighted-input breakdown for audit

reach_metrics: ReachMetrics             # see below
harm_dimensions: HarmDimensions         # see below
amplifier_mix: list[AmplifierRef]       # who's pushing this; see new model
counter_narrative_ids: list[str]        # responses to this narrative

# Cognitive-warfare typology — multi-valued, additive
cog_war_types: set[CogWarType]
```

### New compound types on `Narrative`

```python
class ReachMetrics(BaseModel):
    platform_count: int = 0             # distinct platforms observed
    cross_platform_jumps: int = 0       # edges in the platform-spread graph
    estimated_views: int | None = None  # if any source quantifies; null OK
    media_amplification: Literal[
        "fringe_only", "mixed", "mainstream_pickup", "wire_service"
    ] = "fringe_only"
    online_geographic_spread: list[Theater] = []
    offline_geographic_spread: list[Theater] = []  # rallies, real-world action

class HarmDimensions(BaseModel):
    """Per the EU DisinfoLab comparative study; each is 0..1, derivation-audited."""
    attitude_shift: float = 0.0         # observed change-in-stance signal
    institutional_distrust: float = 0.0 # framing that erodes trust in institutions
    polarization: float = 0.0           # in/out-group division emphasis
    public_health_risk: float = 0.0     # health misinformation specifically
    freedom_limitation: float = 0.0     # speech-/press-/civil-liberties impact
    public_safety_risk: float = 0.0     # incitement / direct-harm potential

class CogWarType(StrEnum):
    DIVISIVE_FRAMING = "DIVISIVE_FRAMING"
    IDENTITY_TARGETING = "IDENTITY_TARGETING"
    EPISTEMIC_ATTACK = "EPISTEMIC_ATTACK"
    LEGITIMACY_EROSION = "LEGITIMACY_EROSION"
    HISTORICAL_REVISIONISM = "HISTORICAL_REVISIONISM"
    PREBUNK_TARGET = "PREBUNK_TARGET"        # we anticipate it
    POSTBUNK_TARGET = "POSTBUNK_TARGET"      # we are responding to it
```

### `Campaign` — new fields

```python
disarm_tactics: list[str] = []          # e.g. ["TA01", "TA15"]
disarm_techniques: list[str] = []       # e.g. ["T0040", "T0040.001"]
cib_evidence: dict = {}                 # CIB Detection Tree branch outputs
breakout_stage_max: int | None = None   # max across linked narratives
```

### New model: `CounterNarrative`

A first-class object so responses are tracked alongside the narratives they
contest. Required for the Response-Impact framework.

```python
class CounterNarrative(BaseModel):
    counter_narrative_id: str
    name: str
    description: str
    counters_narrative_ids: list[str]   # which narratives this opposes
    issued_by: list[ActorRef]           # governments, fact-checkers, platforms
    response_type: CounterResponseType  # see below
    evidence_url: str | None
    issued_at: datetime
    reach_metrics: ReachMetrics         # the response itself has reach too
    source_status: NarrativeSourceStatus  # SEED / DERIVED / MERGED

class CounterResponseType(StrEnum):
    OFFICIAL_REBUTTAL = "OFFICIAL_REBUTTAL"
    FACT_CHECK = "FACT_CHECK"
    PLATFORM_ACTION = "PLATFORM_ACTION"   # takedown, label, demote
    SANCTIONS = "SANCTIONS"
    LEGAL_ACTION = "LEGAL_ACTION"
    PREBUNK = "PREBUNK"                   # inoculation before propagation
    COUNTER_CAMPAIGN = "COUNTER_CAMPAIGN" # broader counter-info effort
```

### New model: `NarrativeAmplifier`

Identity of who pushes a narrative — required for the EU DisinfoLab
Impact-Risk Index amplifier-type input and for Breakout-Scale staging.

```python
class NarrativeAmplifier(BaseModel):
    amplifier_id: str
    name: str
    amplifier_type: AmplifierType
    platform: str | None                # twitter | telegram | tv | print | wire
    handle: str | None
    aligned_actor_iso3: str | None      # state actor backing, if any
    notes: str | None

class AmplifierType(StrEnum):
    STATE_MEDIA = "STATE_MEDIA"
    PUBLIC_FIGURE = "PUBLIC_FIGURE"     # politicians, media personalities
    RECURRENT_DISINFORMER = "RECURRENT_DISINFORMER"
    AI_PERSONA = "AI_PERSONA"
    BOT_NETWORK = "BOT_NETWORK"
    FRINGE_OUTLET = "FRINGE_OUTLET"
    MAINSTREAM_OUTLET = "MAINSTREAM_OUTLET"
    INSTITUTIONAL = "INSTITUTIONAL"     # think tanks, NGOs
    UNATTRIBUTED = "UNATTRIBUTED"

class NarrativeAmplification(BaseModel):
    """Join row: narrative ↔ amplifier, with evidence."""
    narrative_id: str
    amplifier_id: str
    observed_at: datetime
    reach_estimate: int | None
    evidence_event_ids: list[UUID]
```

### Storage tables (additions)

- `counter_narratives`, `counter_narrative_targets` (join to `narratives`)
- `narrative_amplifiers`, `narrative_amplifications` (join with evidence)
- `narrative_impact_history` — daily snapshots of `breakout_stage`,
  `impact_risk_score`, `reach_metrics`, `harm_dimensions` per narrative.
  Powers the Narrative-Impact-over-time sparklines and is the audit
  trail when a narrative's score changes.

All additive; no destructive migration of v0.1 tables.

---

## Indicator definitions

Each indicator's operational definition — what counts, what doesn't, what
the score means. These are the load-bearing details; without them, "impact
score" is meaningless.

| Indicator | Operational definition | Source |
|---|---|---|
| `breakout_stage` | Nimmo's six-stage scale: (1) single community, (2) multiple communities, (3) mainstream-platform pickup, (4) wire-service / professional media, (5) public-figure pickup, (6) policy / real-world action. Stage upgrade requires citing the specific event(s) that crossed the threshold. | Brookings, Nimmo (2020) |
| `impact_risk_score` | Weighted sum of: platform_reach (0-0.25), amplifier_mix (0-0.25), media_amplification (0-0.20), harm_dimensions_max (0-0.20), offline_action (0-0.10). Component weights are configurable in `config/impact_risk.yaml`. | EU DisinfoLab Impact-Risk Index |
| `harm_dimensions.*` | Each scored 0-1 by rule-based keyword + framing classifiers. **Conservative**: fires only when both a target (institution / group) and a framing pattern (distrust / denigration / threat) are present. | EU DisinfoLab comparative study (Section 3) |
| `cib_evidence.duplicate_text` | ≥3 events with cosine-similarity ≥0.92 on translated_text within a 7-day window. | CIB Detection Tree |
| `cib_evidence.coordinated_timing` | Event timestamps cluster (mean inter-arrival < expected for the population) at p<0.05. | CIB Detection Tree |
| `cib_evidence.amplifier_overlap` | ≥2 events share the same NarrativeAmplifier within 24h. | CIB Detection Tree |
| `cog_war_types.EPISTEMIC_ATTACK` | Content frames truth, sources, or institutions themselves as illegitimate ("legacy media lies," "scientists are paid"). Requires keyword + target + framing match. | DisinfoLab + Bernard / NATO StratCom literature |

The point of writing these out is **auditability**. A score the analyst
can't trace back to evidence is worse than no score.

---

## UI additions

### New page: Narrative Impact

Per-narrative dashboard:
- **Header**: name + breakout_stage badge (1-6) + impact_risk_score (0-1) + cog_war_types chips
- **Reach tile**: platforms × estimated views × cross-platform jumps × media-amplification level
- **Harm radar**: 6-dimension radar chart of `harm_dimensions`
- **Amplifier mix**: stacked bar by `AmplifierType`
- **Counter-narratives**: linked CounterNarrative cards with response type
- **Time series**: 30-day sparklines for breakout_stage, impact_risk_score, harm_dimensions (from `narrative_impact_history`)
- **Evidence drawer**: click any score to see the events feeding it. *Always show the math.*

### New page: Counter-Narratives

List of CounterNarrative rows with the narratives each contests, who issued
them, and reach. Filterable by response_type and theater.

### Map filters: cog_war_types
Add chip filters to the existing Map page so an analyst can isolate
"events advancing IDENTITY_TARGETING narratives in INDOPACOM" without
leaving the landing view.

### Sources health: amplifier coverage
Sources page gains an "Amplifier coverage" panel showing which
`AmplifierType` is observable today — gaps are honest disclosure (e.g.,
"BOT_NETWORK detection requires social adapter activation").

---

## Honesty caveats — load-bearing

The EU DisinfoLab study is explicit that *the field has not solved this*.
The dashboard must mirror that honesty:

1. **Proxy, not causal.** What we measure is observable amplification and
   framing — not cognitive change in audiences. The UI labels every score
   as "proxy impact." Surveys and behavioral panels are out of scope.
2. **Effective vs. potential.** "Effective impact" means observed offline
   action (rallies, voting shifts, violence). We can detect *some* of this
   when it's reported as events; we cannot detect cognitive shifts that
   don't surface in the OSINT stream. `reach_metrics.offline_geographic_spread`
   is the only field that touches effective impact, and it's deliberately
   sparse.
3. **No silent score elevation.** Like SEED vs DERIVED narratives in v0.1,
   every impact score has a `source_status` and an audit trail. Auto-derived
   scores are labeled DERIVED and never silently treated as analyst-confirmed.
4. **DISARM TTPs require coordination evidence.** A campaign with
   `disarm_tactics` but no `cib_evidence` is a hypothesis, not a finding.
   The UI labels them as such.
5. **`cog_war_types` are conservative by design.** Over-tagging
   "EPISTEMIC_ATTACK" trivializes it; the rule engine demands a target +
   framing + corroboration before tagging.
6. **Counter-narrative absence ≠ inaction.** If we have no
   CounterNarrative rows linked to a narrative, that means *we haven't
   ingested one*, not that none exists. The UI says so.

---

## Phased delivery

### v0.2.1 — Schema + read-only (~1 week)

- Add the new fields/models to `core/schema.py` and Alembic migrations.
  (v0.2 is the natural place to switch from `metadata.create_all()` to
  Alembic; this milestone forces it.)
- Storage table additions + parity test on the DuckDB stub.
- `config/disarm.yaml` (DISARM Red tactic+technique catalog), `config/impact_risk.yaml` (component weights),
  `config/counter_narratives_seed.yaml` (10-15 known counter-narratives).
- `core/impact.py`: rule-based scoring functions for reach, harm,
  breakout-stage upgrade. Pure; trivially testable.
- New Streamlit page: Narrative Impact (read-only, sourced from
  `narrative_impact_history` snapshots).
- CLI: `phase-zero impact-recompute` — rebuilds scores nightly.
- Rule-based `cog_war_types` tagger; conservative defaults; tests.

### v0.2.2 — Counter-narratives + amplifiers (~1 week)

- New CounterNarrative pipeline: ingestion via existing adapters when
  patterns match (e.g., State Department fact-sheet pages, EU vs.
  Disinfo's database).
- NarrativeAmplifier model populated from a curated seed list +
  observation-based promotion.
- Counter-Narratives page in the UI.
- Amplifier-coverage tile on Sources page.

### v0.2.3 — DISARM TTP suggestion + review (~1 week)

- TTP suggester: rule-based mapping from event subcategories +
  campaign actor profiles → DISARM tactic/technique candidates.
- Suggestions land in `campaign_review` (the queue from v0.1) with
  TTP rationale; analysts confirm or reject.
- Auto-merge above conservative threshold once calibrated.

### v0.3+ deferred

- Breakout Scale **automatic** staging (vs. analyst-confirmed only in v0.2).
- Response-Impact pairing (matching counter-narratives to specific
  narrative-events for response-time measurement).
- Impact-Risk score weight tuning via labeled validation set.
- Cross-language narrative clustering (the v0.1 plan defers this; v0.2.x
  doesn't change that).

---

## Open questions — flag for review

1. **Hoax granularity.** Some frameworks (notably the Impact-Risk Index)
   operate on individual *hoaxes* — discrete false claims — rather than
   recurring narratives. Do we want a separate `Hoax` object distinct
   from `Narrative`, where a Hoax is a specific claim and a Narrative is
   the framing umbrella that contains it? Pro: aligns with IRI and
   fact-check databases. Con: another object to maintain. **Recommend:**
   defer to v0.3 unless the IRI mapping demands it earlier.
2. **Primary scoring framework.** Should the UI surface ONE
   "headline impact score" (and which framework's), or always show
   both Breakout Stage and Impact-Risk Score side-by-side? **Recommend:**
   side-by-side. Picking one early biases analyst attention; the
   frameworks deliberately measure different things.
3. **Cognitive-warfare typology authority.** Our `CogWarType` enum is
   pragmatic-curated, not drawn from a single doctrinal source. Do we
   align it to NATO StratCom COE's typology? French Mil 2030 Cognitive
   Warfare doctrine? Or keep it bespoke? **Recommend:** keep bespoke
   for now, document the choice, revisit when a doctrinal frame becomes
   load-bearing for a specific analyst.
4. **Counter-narrative ingestion scope.** Counter-narratives come from
   diverse sources (fact-checkers like PolitiFact / EUvsDisinfo, official
   government rebuttals, platform action announcements). Which do we
   prioritize ingesting in v0.2.2? **Recommend:** EUvsDisinfo (license-
   reviewed, structured DB), then State Department disinfo pages, then
   Snopes/PolitiFact. Skip platform-action announcements until social
   adapters activate.
5. **`narrative_impact_history` retention.** Daily snapshots for every
   active narrative = significant storage growth over a year. Do we
   trim to weekly after 90 days? Compress? **Recommend:** retain daily
   for 90 days, weekly thereafter, no compression for v0.2.

---

## Verification

- `pytest tests/unit/test_impact.py` — pure-function scoring tests.
- `pytest tests/unit/test_cog_war_types.py` — conservative-tagging tests
  including known false-positive cases.
- `pytest tests/integration/test_impact_history.py` — daily-snapshot
  bitemporal regression analogous to v0.1's posture-fact test.
- Manual UI walkthrough: load a known seed narrative (e.g.,
  `n-rus-special-mil-op`), confirm Narrative Impact page renders breakout
  stage + impact risk score + harm radar + amplifier mix + counter-narratives
  + history sparklines. Click any score → evidence drawer shows the
  contributing events.
- "Show the math" regression: every score on the Narrative Impact page
  must have a clickable evidence trace. No silent scores.
