# Social Cybersecurity & the BEND Framework

## Theoretical foundation

This project's narrative-mapping approach borrows the framing of
**social cybersecurity** as articulated by Kathleen M. Carley:

> Carley, K. M. (2020). *Social cybersecurity: an emerging science.*
> Computational and Mathematical Organization Theory, 26, 365–381.
> [https://doi.org/10.1007/s10588-020-09322-9](https://doi.org/10.1007/s10588-020-09322-9)

Carley's framing makes three claims that shape what Phase Zero tracks:

1. **Narrative and community are co-equal.** Influence campaigns are
   not just messages; they are messages *plus* network maneuvers that
   build, bridge, or fracture the communities that carry them. This
   is why Phase Zero treats `Narrative` and `Campaign` as first-class
   objects rather than derived event tags.

2. **The "4 Ds" (distract / distort / dismay / disrupt) are a subset
   of a broader 16-maneuver taxonomy: BEND.** Positive maneuvers
   (engage, explain, excite, enhance — and the network analogues
   back, build, bridge, boost) are usually what *builds the audience*
   that the negative maneuvers later exploit. Only labeling negative
   maneuvers misses how an audience becomes vulnerable.

3. **AI is a force multiplier, not the driver.** Carley's
   methodological caution — "socially informed, social human being
   led computational social science" — maps directly to this project's
   posture: campaigns require analyst confirmation, narratives
   distinguish SEED (analyst-curated) from DERIVED (clustered),
   posture facts are open-source-observed and not ground truth.

## The BEND framework — 16 maneuvers

|              | **Positive**                                  | **Negative**                                       |
|--------------|-----------------------------------------------|----------------------------------------------------|
| **Narrative**| **E**ngage — raise a related topic            | **D**ismiss — argue the topic is unimportant       |
|              | **E**xplain — provide details / elaborate     | **D**istort — alter the topic's main message       |
|              | **E**xcite — elicit positive emotion          | **D**ismay — elicit negative emotion (sadness, fear) |
|              | **E**nhance — encourage continued engagement  | **D**istract — pull attention to an unrelated topic |
| **Network**  | **B**ack — elevate an opinion leader          | **N**eutralize — diminish an opinion leader        |
|              | **B**uild — create / appear-to-create a group | **N**uke — dismantle / appear-to-dismantle a group |
|              | **B**ridge — connect two groups               | **N**arrow — sequester / marginalize a group       |
|              | **B**oost — grow / appear-to-grow a group     | **N**eglect — shrink / appear-to-shrink a group    |

Carley's research suggests **Excite, Enhance, Dismay, and Distort** are
the most common objectives in observed disinformation campaigns.

## How BEND wires into the Phase Zero schema (v0.1)

`core/schema.py` exposes a `BendManeuver` enum with all 16 values.
`NarrativeLink.bend_maneuver` is **optional** and unset in v0.1; the
data model is ready so v0.2+ classifier work can populate it without a
schema bump.

`ActorRef.actor_type` (optional `ActorType` enum: HUMAN / BOT / TROLL /
CYBORG / NEWS_AGENCY / GOVERNMENT / CELEBRITY / SUPER_FRIEND /
SUPER_SPREADER / UNKNOWN) captures the Carley actor taxonomy. Default
is UNKNOWN; classification is v0.2+.

`IndicatorEvent.corroboration_independent_count` distinguishes
*independent witnesses* from raw source-count amplification. When the
same upstream story is republished across many platforms, the raw
`corroboration_count` bumps each time but the independent count
counts each named source once. This implements Carley's "presence on
two or more platforms does not mean the story has been independently
validated" caveat.

## Disinformation typology (deferred)

Carley enumerates fake-news, fabrication (with / without visual),
propaganda, conspiracy, misleading (misquote / out-of-context), and
innuendo/illogic as distinct disinformation modes. Phase Zero v0.1
does **not** classify these — adding a `DisinformationType` field
without an evidence-grounded classifier would create false confidence.
Scheduled for v0.2 alongside the embedding-based narrative pass.

## Research-direction signposts (v1.0+)

Carley's seven core research areas of social cybersecurity map to
later Phase Zero roadmap items:

1. **Social cyber-forensics** — actor-type inference, cross-platform
   linkage; Phase Zero v0.4+ with social-media adapter activation.
2. **Information maneuvers** — BEND classification; v0.2+.
3. **Motive identification** — extension of campaign-source-status
   logic; v0.3+.
4. **Diffusion** — cross-platform tracking; depends on (v0.4) social
   adapters.
5. **Effectiveness of campaigns** — long-term impact measurement;
   v1.0+.
6. **Mitigation** — out of scope for Phase Zero (tracking, not
   countermessaging).
7. **Governance** — policy product, not engineering. Out of scope.

## Reading

- Carley 2020 (foundational, this project's primary citation).
- Beskow, D. A. and Carley, K. M. (2019), *Social cybersecurity: an
  emerging national security requirement,* Military Review,
  March–April 2019. (Operationalized BEND from a DoD perspective.)
- Nimmo, B. (2015), *Anatomy of an info-war,* CEPA Infowar Paper 1.
  (Origin of the 4Ds framing.)
