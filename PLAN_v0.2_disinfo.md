# v0.2 Design Addendum — Disinformation Impact & Cognitive-Warfare Layer

**Status:** Open questions resolved; ready for v0.2.1 schema implementation.
**Depends on:** v0.1 walking skeleton (PR #1: `v0.1-walking-skeleton`).
**Source:** EU DisinfoLab, *Decoding Disinformation Impact: Frameworks and Indicators — A Comparative Study* (30 Sept 2025).
<https://www.disinfo.eu/publications/decoding-disinformation-impact-frameworks-and-indicators-a-comparative-study/>

**Customer orientation:** This product is being built primarily for **NATO**
(specifically NATO StratCom COE-aligned use cases) and secondarily for the
**EU** (EEAS / EUvsDisinfo / EDMO). It is not primarily a USG product. As of
late 2024 the US Global Engagement Center was not reauthorized and dedicated
USG counter-disinformation capability has been wound down; the live
operational customer base for this kind of tool now sits in NATO and EU
institutions. Design choices below favor broad relevance to those customers
over USG-specific framings.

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

# Multi-framework cognitive-warfare typology — each is multi-valued
cog_war_bespoke: set[CogWarBespoke]      # our pragmatic typology
cog_war_nato: set[CogWarNATO]            # NATO ACT + StratCom COE alignment
french_ili_levers: set[FrenchILILever]   # French CIAE ILI levers
l2i_finalites: set[L2IFinalite]          # French L2I sub-finalités (axis)
narrative_posture: NarrativePosture | None   # COE Hybrid Threats Toolkit posture
```

**Naming change vs the initial draft:** the French field was originally
proposed as `cog_war_french`. After confirming published doctrine, the
French framework does not present a *cognitive-warfare typology* per
se — it presents **leviers d'action de l'Influence et Lutte
Informationnelle (ILI)**, the action levers used in influence and
informational warfare operations, plus a separate set of **finalités**
within Lutte Informatique d'Influence (L2I). The field is renamed
`french_ili_levers` to reflect what the doctrine actually defines, with
a parallel `l2i_finalites` field for the L2I sub-finalité axis. The UI
labels this group "French ILI levers (CIAE)" — not "French cognitive
warfare types" — for honesty.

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

class CogWarBespoke(StrEnum):
    """Pragmatic typology curated for this product. Default lens."""
    DIVISIVE_FRAMING = "DIVISIVE_FRAMING"
    IDENTITY_TARGETING = "IDENTITY_TARGETING"
    EPISTEMIC_ATTACK = "EPISTEMIC_ATTACK"
    LEGITIMACY_EROSION = "LEGITIMACY_EROSION"
    HISTORICAL_REVISIONISM = "HISTORICAL_REVISIONISM"
    PREBUNK_TARGET = "PREBUNK_TARGET"
    POSTBUNK_TARGET = "POSTBUNK_TARGET"


class CogWarNATO(StrEnum):
    """NATO ACT + StratCom COE-aligned cognitive-warfare typology.

    Composed of two groups, both cited to public NATO sources:

    A. The five "intended effects" of cognitive warfare from the NATO
       Allied Command Transformation (ACT) Cognitive Warfare
       exploratory concept (Claverie & du Cluzel, 2022; corroborated by
       peer-reviewed analysis in Hung & Hung 2024).
    B. Two NATO HQ-named activity categories from the Oct 2024 official
       text on counter-information threats: FIMI and gendered
       disinformation.
    C. Three "hostile narrative" buckets from the NATO StratCom COE
       *Strategic Communications Hybrid Threats Toolkit* (2021).

    A fourth StratCom COE narrative bucket (likely "Security") is
    suspected but not directly verifiable from extractable sources;
    flagged in open gaps below. Add it in implementation if the
    Toolkit PDF can be parsed and confirms it.
    """
    # (A) NATO ACT five intended effects
    IMPEDE_DECISION_MAKING = "IMPEDE_DECISION_MAKING"
    DIVIDE_AND_POLARIZE = "DIVIDE_AND_POLARIZE"
    WEAPONIZE_IDENTITY = "WEAPONIZE_IDENTITY"
    WEAPONIZE_NARRATIVES = "WEAPONIZE_NARRATIVES"
    IMPACT_WILL_TO_FIGHT = "IMPACT_WILL_TO_FIGHT"
    # (B) NATO HQ named categories
    FIMI = "FIMI"                                       # Foreign Information Manipulation & Interference
    GENDERED_DISINFORMATION = "GENDERED_DISINFORMATION"
    # (C) StratCom COE Hybrid Threats Toolkit narrative buckets
    HOSTILE_NARRATIVE_GOVERNANCE = "HOSTILE_NARRATIVE_GOVERNANCE"
    HOSTILE_NARRATIVE_IDENTITY = "HOSTILE_NARRATIVE_IDENTITY"
    HOSTILE_NARRATIVE_ECONOMICS = "HOSTILE_NARRATIVE_ECONOMICS"


class NarrativePosture(StrEnum):
    """Companion field — from StratCom COE Hybrid Threats Toolkit (2021).

    A narrative's *posture* is independent of its *type*; the Toolkit
    catalogs three. Modeled as a separate single-valued field rather
    than mixed into `CogWarNATO`.
    """
    COERCIVE_DELEGITIMIZING = "COERCIVE_DELEGITIMIZING"
    POSITIVE_LEGITIMACY_CLAIMING = "POSITIVE_LEGITIMACY_CLAIMING"
    NEUTRAL_PLAUSIBLE_DENIABILITY = "NEUTRAL_PLAUSIBLE_DENIABILITY"


class FrenchILILever(StrEnum):
    """French CIAE — leviers d'action of Influence et Lutte Informationnelle.

    Values taken directly from the Armée de Terre / CIAE
    (Commandement des Actions dans le Champ Informationnel et
    Environnemental) public page, which is the current authoritative
    French presentation of ILI doctrine. These supersede the 2021
    L2I-only doctrinal framing.

    Note: the French doctrine does not present these as a "cognitive
    warfare typology." It presents them as the seven *leviers d'action*
    available to French forces in the informational and environmental
    domain. UI label: "French ILI levers (CIAE)" — not "French cognitive
    warfare types" — for honesty.
    """
    PSYOPS = "PSYOPS"                                    # Opérations psychologiques
    L2I = "L2I"                                          # Lutte Informatique d'Influence
    COMOPS = "COMOPS"                                    # Communication opérationnelle
    CIMIC = "CIMIC"                                      # Coopération civilo-militaire
    ASEI = "ASEI"                                        # Actions spéciales d'environnement et d'influence
    KLE_LLE = "KLE_LLE"                                  # Key / Local Leader Engagement
    PPP_PRESENCE_POSTURE_PROFILE = "PPP_PRESENCE_POSTURE_PROFILE"


class L2IFinalite(StrEnum):
    """L2I sub-finalité — from the 2021 MinArm public L2I doctrine.

    A second axis specifically for events tagged with `FrenchILILever.L2I`.
    """
    DETECTER_CARACTERISER = "DETECTER_CARACTERISER"      # detect + characterise informational attacks
    RENSEIGNEMENT = "RENSEIGNEMENT"                      # informational intelligence
    CONTRER = "CONTRER"                                  # counter operations
    VALORISER_AFFAIBLIR = "VALORISER_AFFAIBLIR"          # valorise own / weaken adversary
```

**Multi-framework rationale:** Different customer environments use
different doctrinal lenses. Storing each as parallel cross-cuts — like
DIME-FIL is already done in v0.1 — lets the UI render the typology the
analyst's institution prefers without forcing a single canonical choice.
Mapping between frameworks is *not* asserted; each is tagged
independently from the same underlying text + actor + framing rules.
The Narrative Impact page renders all of them behind a "typology"
picker defaulting to the customer's preferred framework (configured per
deployment via `PHASE_ZERO_DEFAULT_COG_WAR_TYPOLOGY=bespoke|nato|french`).

**Citation confidence (per Agent A research pass):**
- `CogWarBespoke` — pragmatic, ours.
- `CogWarNATO` items 1-5 (the five intended effects) — **HIGH** confidence;
  directly cited from NATO ACT Cognitive Warfare concept (Claverie & du
  Cluzel 2022) and corroborated in peer-reviewed analysis.
- `CogWarNATO` items 6-7 (FIMI, gendered disinfo) — **HIGH**; named in
  NATO HQ's Oct 2024 counter-information-threats text.
- `CogWarNATO` items 8-10 (StratCom COE narrative buckets) — **MEDIUM**;
  three confirmed via secondary corroboration, source PDF was binary and
  not directly parseable. A fourth bucket (likely "Security") may exist
  and is flagged as an open gap.
- `FrenchILILever` — **HIGH**; taken verbatim from the current Armée de
  Terre / CIAE public page, with L2I additionally backed by the 2021
  MinArm public doctrine.

Sources cited inline in the enum docstrings; full URLs in the
"Follow-up research" section below.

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

## Open questions — RESOLVED

1. **Hoax granularity.** **Resolved: defer.** Hoaxes remain implicit under
   `Narrative` in v0.2. Revisit in v0.3 if downstream mapping to the
   Impact-Risk Index or to specific fact-check databases requires a
   finer grain.
2. **Primary scoring framework.** **Resolved: side-by-side.** The
   Narrative Impact page renders Breakout Stage and Impact-Risk Score
   alongside each other; neither is "the" headline. Analysts choose
   what they care about; we don't bias by collapsing.
3. **Cognitive-warfare typology authority.** **Resolved: support all
   three.** Bespoke, NATO StratCom COE, and French Cognitive Warfare
   doctrine each get their own parallel enum and field on `Narrative`,
   tagged independently. UI exposes a typology picker; deployments set a
   default via env. Rationale: NATO is the envisioned primary customer
   and the product must be broadly relevant — locking to one doctrinal
   framing would foreclose that.
4. **Counter-narrative ingestion scope.** **Resolved: EUvsDisinfo
   first.** The State Department branch is dropped — the Global
   Engagement Center was not reauthorized (Dec 2024) and dedicated USG
   counter-disinformation capability has been wound down. Live sources
   to research and prioritize in v0.2.2: EUvsDisinfo (lead), NATO
   StratCom COE published products, EEAS rapid-response statements,
   EDMO and national EU fact-checking consortia. Snopes/PolitiFact as
   tertiary; platform-action announcements stay deferred until social
   adapters activate.
5. **`narrative_impact_history` retention.** **Resolved: daily for 90
   days, weekly thereafter, no compression.** Implemented as a nightly
   trim job in v0.2.1.

---

## Sources pinned for the typology enums

Cited verbatim in the enum docstrings; consolidated here for review.

**NATO ACT cognitive-warfare concept (items 1-5 of `CogWarNATO`)**
- Claverie, B. & du Cluzel, F. (2022). *Cognitive Warfare: The Future
  of Cognitive Dominance.* NATO ACT Innovation Hub. PDF:
  <https://innovationhub-act.org/wp-content/uploads/2023/12/CW-article-Claverie-du-Cluzel-final_0.pdf>
- Hung, T. C. & Hung, T. W. (2024). *NATO's Cognitive Warfare: A
  Conceptual Analysis.* Frontiers in Big Data.
  <https://www.frontiersin.org/journals/big-data/articles/10.3389/fdata.2024.1452129/full>

**NATO HQ named categories (items 6-7 of `CogWarNATO`)**
- NATO HQ (Oct 2024). *NATO's approach to counter information threats.*
  <https://www.nato.int/cps/en/natohq/official_texts_231905.htm>

**NATO StratCom COE Hybrid Threats Toolkit (items 8-10 of `CogWarNATO`
and `NarrativePosture`)**
- *Strategic Communications Hybrid Threats Toolkit.* Riga: NATO StratCom
  COE, 2021.
  <https://stratcomcoe.org/publications/download/Strategic-Communications-Hybrid-Threats-Toolkit.pdf>

**French CIAE / Armée de Terre — leviers d'action ILI**
- *Influence et lutte informationnelle.* Armée de Terre / CIAE.
  <https://www.terre.defense.gouv.fr/ciae/influence-lutte-informationnelle>

**French L2I doctrine**
- Ministère des Armées (Oct 2021). *Éléments publics de doctrine
  militaire de lutte informatique d'influence (L2I).*
  <https://www.defense.gouv.fr/sites/default/files/ema/doctrine_de_lutte_informatique_dinfluence_l2i.pdf>
- COMCYBER. *La lutte informatique d'influence (L2I).*
  <https://www.defense.gouv.fr/comcyber/nos-operations/lutte-informatique-dinfluence-l2i>

## Open gaps from typology research

- **StratCom COE Hybrid Threats Toolkit — fourth narrative bucket.**
  Three buckets (Governance, Identity, Economics) are confirmed; the
  Toolkit likely defines a fourth (most plausibly "Security," possibly
  also "History/Memory" or "Environment"). PDF is not directly
  parseable via WebFetch; download + OCR locally and update the enum if
  confirmed.
- **NATO ACT Cognitive Warfare final concept.** The 2022 Claverie & du
  Cluzel paper is *exploratory*. A NATO ACT *final* concept document
  may have been released in 2024-2025; if so, it may rename or
  restructure the five intended effects. Verify before merging v0.2.1.
- **NATO Allied Joint Doctrine on cognitive activities.** No public
  version surfaced; likely NATO-restricted. The unclassified enum is
  whatever survives in public StratCom COE / ACT outputs.
- **French CICDE concept document on the informational *champ*** —
  referenced by National Assembly report N°1661; no clean public PDF.
- **DISARM / STIX TTP catalogue.** EEAS publishes FIMI threat reports
  using DISARM TTPs (procedure-level). A separate procedure-level enum
  may make sense as a v0.2.2 addition for *Campaigns* — distinct from
  the *Narrative*-level cognitive-warfare typology this section covers.

## Counter-narrative source landscape

Research output for v0.2.2 ingest planning. Curated list of live
institutional counter-disinformation sources aligned to the NATO/EU
customer base. **USG sources excluded** per the customer-orientation
statement; see "Wound-down / out of scope" below.

### Curated source list

Fields match the intended `config/counter_narrative_sources.yaml`
schema. Access method is one of: `api`, `rss`, `json_dump`,
`html_scrape`, `manual`.

| name | organization | access | license posture | language | focus | notes |
|---|---|---|---|---|---|---|
| `euvsdisinfo` | EEAS East StratCom Task Force | api (undocumented `api.veedoo.io`) + csv_dump fallback (Mendeley / data.europa.eu) | EU institutional reuse (Decision 2011/833/EU) — attribution OK | EN + 15 source langs | Pro-Kremlin disinfo only (RU/BY); 19k+ cases | **Primary anchor.** Spoof browser UA; falls back to mirrored dumps if API rate-limits. |
| `eeas_stratcom_division` | EEAS Strategic Communication & Foresight | html_scrape | EU reuse policy | EN | East / Western Balkans / South (MENA-Sahel) FIMI | West Balkans + South have no public DB beyond annual FIMI Threat Report; scrape low cadence. |
| `edmo_factcheck_repo` | European Digital Media Observatory (EUI) | html_scrape + per-hub aggregation | Mixed (per IFCN member license) | 24+ EU langs | All themes; strong on EU election integrity | Aggregates 15 EDMO national hubs. |
| `edmo_hubs_meta` | EDMO national hubs network | html_scrape per hub | Per-hub | DE/AT, FR, IT, ES/PT, NL/BE, NORDIC, BG/RO, EE/LV/LT, HR/SI, GR/MT/CY, HU, CZ/SK, PL, IE, MT | National disinfo + Russia/Ukraine spillover | 15 hubs total (GADMO, DE FACTO, IDMO, IBERIFIER, BENEDMO, NORDIS, BROD, BECID, ADMO, MedDMO, LAKMUSZ, CEDMO, plus PL / IE / MT). |
| `nato_stratcom_coe` | NATO StratCom COE (Riga) | html_scrape | Non-commercial reuse + attribution | EN | Russia, PRC, AI-driven IO, social manipulation | **Analytical reports, not debunks.** Store as `source_type: analytical_report`. Robotrolling discontinued Oct 2022, replaced by Virtual Manipulation Brief. |
| `eu_disinfolab` | EU DisinfoLab (Brussels NGO) | html_scrape + newsletter scrape | Restrictive — quote sparingly | EN | Doppelganger, DSA, AI manipulation, climate, elections | Investigations, not a debunks DB. |
| `fullfact` | Full Fact (UK charity) | rss (`/feed/`) + legacy API | CC BY-NC (verify per article) | EN | UK politics, NHS, immigration, climate | RSS confirmed active. |
| `maldita` | Fundación Maldita.es | html_scrape | Restrictive — "licencia específica" | ES | Spain + Spanish-language EU diaspora; health, immigration, prebunking | No machine-readable feed; high scrape maintenance. |
| `afp_factcheck` | Agence France-Presse | rss + html_scrape — **ClaimReview JSON-LD only** | **Commercial license required** for body text | FR + 26 langs | Global; strongest EU + Francophone Africa | Largest EU fact-check operation by volume. Body text licensed; ingest metadata only. |
| `correctiv_faktencheck` | CORRECTIV gGmbH | rss + html_scrape | Free reuse for public interest; attribution required | DE | DE + DACH spillover; far-right, Russia/Ukraine | **Left ClaimReview standard.** Structured-data ingest will degrade; add a ClaimReview emission monitor. |
| `dpa_faktencheck` | Deutsche Presse-Agentur | html_scrape — **ClaimReview JSON-LD only** | **Commercial wire** — paid license for body text | DE | DE mainstream + DACH | Anchor of Faktencheck21 (70+ DE media houses). |
| `faktisk_no` | Faktisk AS (Norwegian media consortium) | rss + html_scrape | © Faktisk; attribution | NO | Norway; Russia (Arctic), immigration | NORDIS hub member. |
| `pagella_facta` | Pagella Politica / Facta | rss + html_scrape | © Pagella; non-commercial reuse + credit | IT | Italy; EU institutions, Russia/Ukraine, migration | IDMO hub member. |
| `demagog_cz_pl` | Demagog Association (PL + CZ) | rss per site | © Demagog; attribution | CZ, PL | PL especially strong on Russian/Belarusian narrative tracking | CEDMO hub member. |
| `checkfirst` | CheckFirst Oy (Finland) | html_scrape (PDF reports) | © CheckFirst; reports often CC-BY | EN | EU-wide OSINT; Pravda network, GRU IO, election ops | **Analytical / investigative**, not debunks. Store as `source_type: analytical_report`. |
| `google_factcheck_api` | Google Fact Check Tools | api (`factchecktools.googleapis.com/v1alpha1/claims:search`) | Free with API key; per-publisher license still applies | All ClaimReview langs | Global multi-publisher aggregator | **Backstop** that covers IFCN members without per-publisher integration. |

### License posture — what it implies for the schema

The license heterogeneity has direct schema implications for v0.2.1. The
`CounterNarrative` model needs to distinguish what we can store:

```python
class CounterNarrative(BaseModel):
    # ... fields from earlier in this doc ...
    body_text_storable: bool          # true if license permits storing full text
    claim_review_only: bool           # true if we may only store ClaimReview JSON-LD metadata
    license_label: str                # "EU_REUSE" | "CC_BY_NC" | "COMMERCIAL_WIRE" | "RESTRICTIVE" | ...
```

For commercial-wire sources (AFP, dpa) and restrictively-licensed
sources (Maldita, EU DisinfoLab), `claim_review_only=true` and the
ingest stores `headline + verdict + url + claim_reviewed` only — never
the body. The UI on Event Detail renders these as "headline + verdict
+ link out" rather than full text. This is the difference between
shipping a respectable product and getting a takedown.

### Recommended ingestion priority (v0.2.2)

1. **`euvsdisinfo`** — anchors Russia coverage. Per user direction.
   Largest debunks corpus (19k+), weekly cadence, EU institutional
   credibility, permissive reuse.
2. **`edmo_factcheck_repo`** — single-pull aggregator across 15 EU
   national fact-checkers. Highest coverage-per-integration ratio.
3. **`google_factcheck_api`** — free, keyed, continuous backstop for
   IFCN members without direct feeds (AFP, dpa, Pagella, Faktisk,
   Demagog all covered through this API without separate per-publisher
   integration).
4. **`nato_stratcom_coe`** — doctrinally essential for the NATO
   primary-customer alignment. Provides *analytical context* feeding
   the narrative-mapping layer (actor attribution, TTPs), not
   case-by-case rebuttals. Stored as `source_type: analytical_report`.
5. **`correctiv_faktencheck` + `fullfact`** (tied bundle) — round out
   DE and EN/UK narrative space at native cadence with RSS available.

Everything below this is best-effort scrape with per-source license
caveats.

### Wound-down / out of scope

Explicitly **not** to be configured as ingest sources, recorded here
so future contributors don't re-add them by reflex:

- **US Global Engagement Center (GEC).** Statute lapsed 24 Dec 2024;
  not reauthorized. Dedicated USG counter-disinfo capability wound
  down. Out of scope per customer-orientation statement.
- **State Department GEC Disinfo Cables, `state.gov` counter-disinfo
  pages.** Sunset alongside GEC. Out of scope.
- **NATO StratCom COE Robotrolling.** Discontinued Oct 2022; route
  any expectation to the Virtual Manipulation Brief instead.
- **Logically Facts (original entity).** Entered pre-pack
  administration July 2025; assets acquired by Kreatur Ltd; lost
  TikTok and Meta contracts. **Conditional defer** — re-evaluate
  when Kreatur publishes a 2026 cadence commitment. Do not anchor
  any v0.2.2 axis on it.
- **NewsGuard.** Trust-rating product, not a counter-narrative
  database. US-anchored commercial vendor; out of scope under the
  customer framing and not a debunks corpus regardless.

### Sample `config/counter_narrative_sources.yaml`

```yaml
# v0.2.2: counter-narrative ingest registry. Mirrors sources.yaml shape
# from v0.1 so the adapter pattern stays consistent.

sources:
  - name: euvsdisinfo
    adapter: phase_zero.ingest.counter_narrative_adapters.euvsdisinfo
    enabled: true
    organization: EEAS East StratCom Task Force
    access_method: api
    license_label: EU_REUSE
    body_text_storable: true
    claim_review_only: false
    cron: "0 6 * * 1"   # weekly Monday 06:00 UTC
    options:
      base_url: "https://api.veedoo.io"
      fallback_dump_url: "https://data.mendeley.com/datasets/euvsdisinfo"
      user_agent_spoof: true
    notes: |
      Primary anchor. Skews Russia/Ukraine. 19k+ cases as of 2026.

  - name: edmo_factcheck_repo
    adapter: phase_zero.ingest.counter_narrative_adapters.edmo
    enabled: true
    organization: European Digital Media Observatory (EUI)
    access_method: html_scrape
    license_label: PER_MEMBER_MIXED
    body_text_storable: false
    claim_review_only: true
    cron: "0 7 * * *"
    options:
      hubs:
        - { name: GADMO,    url: "https://www.gadmo.eu" }
        - { name: DE_FACTO, url: "https://defacto-observatoire.fr" }
        - { name: IDMO,     url: "https://www.idmo.it" }
        # ... 12 more hubs ...

  # Commercial-wire example — ClaimReview metadata only
  - name: afp_factcheck
    adapter: phase_zero.ingest.counter_narrative_adapters.afp_factcheck
    enabled: false       # off by default until license posture confirmed per deployment
    organization: Agence France-Presse
    access_method: rss
    license_label: COMMERCIAL_WIRE
    body_text_storable: false
    claim_review_only: true
    cron: "0 */3 * * *"
    options:
      feeds_by_lang:
        en: "https://factcheck.afp.com/list/all/en/rss.xml"
        fr: "https://factuel.afp.com/rss.xml"
      # Body text licensed via AFP wire subscription;
      # ingest stores headline + verdict + URL + ClaimReview JSON-LD only.

  # NATO StratCom COE — analytical, not debunks
  - name: nato_stratcom_coe
    adapter: phase_zero.ingest.counter_narrative_adapters.stratcom_coe
    enabled: true
    organization: NATO Strategic Communications Centre of Excellence (Riga)
    access_method: html_scrape
    license_label: NATO_COE_NONCOMMERCIAL
    body_text_storable: true
    claim_review_only: false
    source_type: analytical_report   # not stored as CounterNarrative; feeds narrative context
    cron: "0 8 * * 2"
    options:
      publications_url: "https://stratcomcoe.org/publications"
```

### Open gaps from source-landscape research

- **EUvsDisinfo API documentation.** `api.veedoo.io` confirmed live but
  not officially documented by EEAS. Risk: rate limits, undocumented
  schema breaks. Mitigation: weekly Mendeley/Kaggle/data.europa.eu
  snapshot mirror as fallback adapter path.
- **Full EDMO hub roster.** EDMO's own hubs page doesn't enumerate
  all 15. Need a one-time manual sweep before populating
  `edmo_hubs_meta` with stable URLs and (where available) RSS endpoints.
- **EEAS West Balkans + South Task Force surfaces.** May have no
  public deliverables beyond the annual FIMI Threat Report. Verify
  before sprint planning.
- **AFP / dpa per-language RSS endpoints.** Likely exist but not
  confirmed in this research pass — verify on a development workstation.
- **Per-publisher CC-vs-commercial license status for Maldita,
  Pagella, Faktisk, Demagog, dpa.** Legal-review pass required before
  any body-text storage. v0.2.2 ships with `body_text_storable=false`
  as the safe default for these.
- **CORRECTIV ClaimReview deprecation monitor.** Add a CI check that
  alerts if `correctiv.org/faktencheck/*` ClaimReview emission drops
  below threshold — silent degradation otherwise.
- **Logically/Kreatur 2026 cadence.** Defer integration decision until
  Kreatur publishes a public roadmap. Tracked as a watch-item, not a
  v0.2.2 work-item.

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
