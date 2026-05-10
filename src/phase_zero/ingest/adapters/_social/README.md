# Social-media adapters (scaffolded, disabled)

Pluggable adapters for X (Twitter), Telegram, and VK. **Disabled by
default — activation is a deliberate operational choice with legal,
ToS, and ethical implications.**

## Activation gate

Each platform has different constraints. Read the platform's API
ToS and your jurisdiction's data-collection laws before enabling.

### X (Twitter)
- API access is paid (Basic / Pro / Enterprise tiers).
- Set `X_BEARER_TOKEN`.
- `pip install -e ".[social]"`.
- ToS prohibits certain bulk-collection use cases; review your tier.

### Telegram
- Requires a phone-bound API_ID / API_HASH from my.telegram.org.
- ToS restricts automated channel scraping; use only for public
  channels relevant to OSINT analysis.
- `pip install -e ".[social]"` for `telethon`.
- Rate limits are aggressive; plan ingest cadence accordingly.

### VK
- Russian platform; consider sanctions compliance and platform
  restrictions before enabling.
- `VK_TOKEN` from the VK developer console.

## Schema integration

Social-media items become `IndicatorEvent` rows tagged with
`event_subcategory = INFLUENCE_OPS` or `DISINFORMATION_CAMPAIGN`,
with the original handle as the actor and `source_tier = WIRE_NEWS`.
Narrative-tagging applies the same as for other sources; this
pipeline is the natural home for narrative volume signals.

## Ethics

Social-media monitoring carries privacy and chilling-effects
implications. Restrict scope to clearly public, professional, or
state-affiliated accounts; do not aggregate individual private
citizens' speech.
