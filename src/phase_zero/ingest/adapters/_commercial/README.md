# Commercial intel adapters (scaffolded, disabled)

Pluggable adapters for paid intelligence providers. Disabled by
default; activate when a license is procured for the deployment tier.

## Activation gate

Each adapter expects an API key and ships with no working credentials.

- **Janes** (`JANES_API_KEY`) — order-of-battle, equipment, exercises.
- **Recorded Future** (`RECORDED_FUTURE_API_KEY`) — threat intel feed.
- **Dataminr** (`DATAMINR_API_KEY`) — real-time alerting on OSINT.
- **Stratfor / RANE** (`STRATFOR_API_KEY`) — geopolitical analysis.

## Schema integration

Commercial sources land at `source_tier = COMMERCIAL`. Their
adapter implementations do not differ structurally from other
adapters; they are scaffolded separately so it is visible at the
filesystem level which sources require licensing.
