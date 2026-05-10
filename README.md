# Phase Zero Indications & Narrative-Mapping Dashboard

Open-source tracking of "Phase Zero" shaping operations (US joint-doctrine
activity short of armed conflict) across all six geographic combatant command
AORs. All-actor coverage: US/allied, adversary (PRC, Russia, Iran, DPRK), and
partner activity.

This project continues the work begun in
[Project-6](https://github.com/neilcyn-rgb/Project-6) (narrative mapping
system).

## Quickstart (Windows + Docker Desktop)

```powershell
pwsh scripts/bootstrap_dev.ps1
docker compose up -d
docker compose run --rm app phase-zero migrate
docker compose run --rm app phase-zero ingest --since=2026-04-01
```

Then open <http://localhost:8501>.

## What's in here

- **Map-first dashboard** with click-to-detail-to-timeline drilldown across all
  six GCC AORs.
- **Narratives and Campaigns are first-class objects**, not derived. Seed
  narratives (audit-traceable, in `config/narratives_seed.yaml`) are
  distinguished from data-derived clusters.
- **DIME-FIL** (Diplomatic, Information, Military, Economic, Financial,
  Intelligence, Law-enforcement) is a parallel cross-cut on every event.
- **Posture is tracked as bitemporal continuous state**, not just discrete
  events.
- **Hardening upgrade path** is a hard architectural constraint: every external
  concern (storage, auth, secrets, geocoder, translator) sits behind a
  Protocol, swappable by config.
- **Air-gap-friendly**: offline geocoder, vendored translation models, no
  hardcoded external URLs in the UI layer.

See [PLAN.md](./PLAN.md) for the implementation plan, schema, and phasing.

## Status

v0.1 in active development. See `PLAN.md` for phasing.

## Layout

```
src/phase_zero/   Python package (core, ingest, storage, services, ui, ...)
config/           YAML configs: taxonomy, theaters, sources, narratives, ...
data/             Vendored geo/translation assets + raw/processed/DLQ
scripts/          Bootstrap, fetch geo, fetch translation models, build wheels
tests/            Unit + integration
PLAN.md           Approved implementation plan (mirror of canonical plan file)
```
