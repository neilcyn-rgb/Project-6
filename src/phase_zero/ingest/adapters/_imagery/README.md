# Imagery adapters (scaffolded, disabled)

Pluggable adapters for commercial and open satellite-imagery providers.
Disabled by default — activation requires a paid subscription (Planet)
or a Copernicus account (Sentinel-2), plus storage planning for the
imagery itself (these are large files; we don't store them in the
events DB).

## Activation gate

For Planet:
1. Acquire a Planet API key.
2. Set `PLANET_API_KEY` via .env or the configured SecretsProvider.
3. Set `enabled: true` for `planet_labs` in `config/sources.yaml`.
4. `pip install -e ".[imagery]"` to pull `planet>=2.0` and friends.

For Sentinel-2:
1. Register a Copernicus Open Access Hub account.
2. Set `SENTINEL_USERNAME` / `SENTINEL_PASSWORD`.
3. `pip install -e ".[imagery]"` (rasterio, sentinelsat).
4. Set `enabled: true` for `sentinel2` in `config/sources.yaml`.

## Schema integration

Imagery adapters do not produce `IndicatorEvent` rows directly; they
produce `PostureFact` rows of type `BASE_ACTIVE` /
`FORCES_ROTATION` from confirmed object detection. The detection
pipeline is v0.4+.
