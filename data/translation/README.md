# Vendored Translation Models

Argos Translate offline neural-MT models for the languages the dashboard's
adversary state-media adapters need. Models are downloaded by
`scripts/fetch_translation_models.py` and **gitignored** — they are large
(~150–500 MB combined).

## Languages

- Russian (ru) → English (en) — for TASS, RIA, Russian MoD/MFA RSS.
- Chinese (zh) → English (en) — for PLA Daily Chinese edition, Xinhua zh.
- Korean (ko) → English (en) — for raw KCNA Korean.
- Persian (fa) → English (en) — for IRNA Farsi, PressTV Farsi.

## Refresh

```
python scripts/fetch_translation_models.py --force
phase-zero translate-batch    # re-translate existing rows after model upgrade
```

## Hardened deploy

For air-gap deployment, ship `data/translation/` (after running the fetch
script on a connected box) along with the repo. The container picks them up
automatically. Switch `PHASE_ZERO_TRANSLATOR=llm` to use a configured LLM
endpoint where connectivity is permitted; quality is generally higher but
introduces a network dependency.

## Quality caveat

Argos models are mid-tier neural MT — adequate for triage, narrative
clustering, and event-summary readability, but **not authoritative
translation**. The UI displays translated text behind a "machine-translated"
badge and exposes the original `raw_text` via a toggle.
