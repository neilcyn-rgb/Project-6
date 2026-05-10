# AIS adapters (scaffolded, disabled)

Pluggable adapters for vessel AIS feeds: Spire (paid SaaS), MarineTraffic
(paid SaaS). Disabled by default. AIS data feeds posture-fact rows
(forces rotation, FONOP cadence) and helps disambiguate maritime
event geocoding.

## Activation gate

For Spire:
1. Spire AIS API subscription.
2. Set `SPIRE_API_TOKEN`.
3. `pip install -e ".[ais]"` for `pyais`.
4. Enable `spire_ais` in `config/sources.yaml`.

For MarineTraffic:
1. Subscription with API access.
2. Set `MARINETRAFFIC_API_KEY`.
3. `pip install -e ".[ais]"`.
4. Enable `marine_traffic_ais`.

## ToS

AIS providers typically restrict redistribution. Operate within the
license terms of your subscription tier; do not re-publish AIS
positions outside the tool.
