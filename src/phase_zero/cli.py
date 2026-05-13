"""Phase Zero CLI — `phase-zero <command>`.

Top-level commands:
  migrate                   create or upgrade the schema
  ingest [--source ...]     run adapters once
  worker                    run the long-lived scheduler
  doctor                    connectivity-free smoke test
  bootstrap                 load seed narratives + campaigns into the DB
  translate-batch           re-translate stored events
  narrative-tag             re-tag narratives on stored events
  posture-rebuild           re-derive posture facts from event history
  dlq-replay                replay items from data/dlq/
  compose-aor               compose AOR polygons from theaters.yaml
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

import structlog
import typer

from phase_zero.core.campaigns import load_seed_campaigns
from phase_zero.core.narratives import load_seed_narratives
from phase_zero.core.time import now_utc

log = structlog.get_logger("cli")

app = typer.Typer(help="Phase Zero indications & narrative-mapping CLI", no_args_is_help=True)


@app.command()
def migrate() -> None:
    """Apply schema migrations.

    Postgres runs through Alembic (`alembic upgrade head`); DuckDB still
    uses `Repository.create_all()` because Alembic against the in-process
    DuckDB path adds friction without value.
    """
    import os

    backend = os.environ.get("PHASE_ZERO_STORAGE", "postgres").lower()

    if backend == "postgres":
        from pathlib import Path

        from alembic import command
        from alembic.config import Config

        # alembic.ini lives at the project root; walk up from this file.
        here = Path(__file__).resolve()
        ini_path: Path | None = None
        for parent in here.parents:
            candidate = parent / "alembic.ini"
            if candidate.is_file():
                ini_path = candidate
                break
        if ini_path is None:
            typer.echo("alembic.ini not found", err=True)
            raise typer.Exit(1)

        cfg = Config(str(ini_path))
        command.upgrade(cfg, "head")
        typer.echo("ok: alembic upgrade head applied")
        return

    # DuckDB and any other in-process backend.
    from phase_zero.storage.base import build_repository
    repo = build_repository()
    create_all = getattr(repo, "create_all", None)
    if create_all is None:
        typer.echo(f"{backend} repository does not implement create_all()", err=True)
        raise typer.Exit(1)
    create_all()
    typer.echo(f"ok: {backend} schema created via create_all()")


@app.command()
def bootstrap() -> None:
    """Load seed narratives + campaigns from YAML into the DB."""
    from phase_zero.storage.base import build_repository
    repo = build_repository()
    n_count = 0
    for n in load_seed_narratives():
        repo.upsert_narrative(n)
        n_count += 1
    c_count = 0
    for c in load_seed_campaigns():
        repo.upsert_campaign(c)
        c_count += 1
    typer.echo(f"ok: loaded {n_count} narratives, {c_count} campaigns")


@app.command()
def ingest(
    source: Optional[str] = typer.Option(None, "--source", help="Run a single source by name"),
    since: Optional[str] = typer.Option(None, "--since", help="ISO date — earliest published_at to fetch"),
) -> None:
    """Run one or all enabled adapters once."""
    from phase_zero.ingest.runner import run_once
    since_dt: Optional[datetime] = None
    if since:
        from phase_zero.core.time import parse as _parse
        since_dt = _parse(since)
    summary = run_once(source_name=source, since=since_dt)
    typer.echo("ingest summary:")
    for name, info in summary.items():
        typer.echo(f"  {name}: {info}")


@app.command()
def worker() -> None:
    """Run the long-lived APScheduler-driven worker."""
    from phase_zero.ingest.runner import run_scheduled
    run_scheduled()


@app.command()
def doctor() -> None:
    """Smoke-test the stack without outbound HTTP. Air-gap regression."""
    from phase_zero.core.config import config_dir, data_dir
    from phase_zero.storage.base import build_repository
    from phase_zero.ingest.translate import build_translator

    typer.echo(f"config_dir = {config_dir()}")
    typer.echo(f"data_dir   = {data_dir()}")

    n = len(load_seed_narratives())
    typer.echo(f"seed narratives: {n}")
    c = len(load_seed_campaigns())
    typer.echo(f"seed campaigns:  {c}")

    try:
        repo = build_repository()
        ok = repo.healthcheck()
        typer.echo(f"repository:      {'OK' if ok else 'FAIL'}")
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"repository:      ERROR {exc}", err=True)

    tr = build_translator()
    typer.echo(f"translator:      {tr.name} healthy={tr.healthcheck()}")
    typer.echo("doctor: done")


@app.command("translate-batch")
def translate_batch(
    limit: int = typer.Option(500, "--limit"),
    only_missing: bool = typer.Option(True, "--only-missing/--all"),
) -> None:
    """Re-translate stored non-English events.

    By default targets events whose `translated_text` is null. Use
    `--all` after a translation-model upgrade to refresh everything.
    Original `raw_text` is always retained, so retranslation is
    cheap and non-destructive.
    """
    from phase_zero.ingest.translate import build_translator
    from phase_zero.services.events import EventQuery, search
    from phase_zero.storage.base import build_repository

    repo = build_repository()
    translator = build_translator()
    events = search(repo, EventQuery(days=3650, limit=limit))
    n = 0
    skipped = 0
    for ev in events:
        if ev.raw_language == "en":
            continue
        if only_missing and ev.translated_text:
            skipped += 1
            continue
        full = (ev.headline + "\n\n" + (ev.summary or ev.raw_text or "")).strip()
        result = translator.translate(full, source_lang=ev.raw_language, target_lang="en")
        if not result.text:
            continue
        summary_short = result.text if len(result.text) <= 500 else result.text[:499].rsplit(" ", 1)[0] + "…"
        repo.update_event_translation(
            str(ev.event_id),
            translated_text=result.text,
            translated_summary=summary_short,
            translation_provider=result.provider,
            translation_quality=result.quality,
        )
        n += 1
    typer.echo(f"ok: re-translated {n} events ({skipped} skipped, already had translation)")


@app.command("narrative-tag")
def narrative_tag(limit: int = typer.Option(5000, "--limit")) -> None:
    """Re-run narrative tagging against stored events.

    Additive: writes new event↔narrative links if any seed keywords match.
    Does NOT remove stale links — that's a v0.2 feature once seed
    narratives have UUIDs that survive renames. For now, prefer adding a
    new seed `narrative_id` over renaming an old one.
    """
    from phase_zero.core.narratives import load_seed_narratives
    from phase_zero.ingest.narrative_tag import tag_event
    from phase_zero.services.events import EventQuery, search
    from phase_zero.storage.base import build_repository

    repo = build_repository()
    narratives = load_seed_narratives()
    events = search(repo, EventQuery(days=3650, limit=limit))
    added = 0
    for ev in events:
        existing_ids = {l.narrative_id for l in ev.narrative_links}
        for link in tag_event(ev, narratives=narratives):
            if link.narrative_id in existing_ids:
                continue
            repo.link_event_to_narrative(str(ev.event_id), link)
            added += 1
    typer.echo(f"ok: added {added} narrative links across {len(events)} events")


@app.command("posture-rebuild")
def posture_rebuild() -> None:
    """Re-derive posture facts from stored events (bitemporal-safe)."""
    from phase_zero.ingest.posture_derive import derive
    from phase_zero.services.events import EventQuery, search
    from phase_zero.storage.base import build_repository
    repo = build_repository()
    events = search(repo, EventQuery(days=365, limit=100_000))
    n = 0
    for ev in events:
        for fact in derive(ev):
            repo.record_posture_fact(fact)
            n += 1
    typer.echo(f"ok: rebuilt {n} posture facts from {len(events)} events")


@app.command("dlq-replay")
def dlq_replay(
    summary: bool = typer.Option(True, "--summary/--no-summary"),
    delete_handled: bool = typer.Option(False, "--delete-handled", help="Delete entries from sources whose adapters now succeed"),
) -> None:
    """Inspect (and optionally clear) the dead-letter queue.

    v0.1 reports a count by (source, stage). Full round-trip replay
    requires payload deserialization that ships in v0.2 — until then,
    inspect the JSON entries under data/dlq/ directly to understand
    breakages, then use --delete-handled to clear them once the
    underlying source issue is fixed.
    """
    from collections import Counter
    from phase_zero.core.config import data_dir

    dlq_dir = data_dir() / "dlq"
    if not dlq_dir.exists():
        typer.echo("DLQ directory does not exist; nothing to replay.")
        return

    files = sorted(dlq_dir.rglob("*.json"))
    if not files:
        typer.echo("DLQ is empty.")
        return

    by_source_stage: Counter = Counter()
    for f in files:
        try:
            import json as _json
            payload = _json.loads(f.read_text(encoding="utf-8"))
            by_source_stage[(payload.get("source", "?"), payload.get("stage", "?"))] += 1
        except Exception:  # noqa: BLE001
            by_source_stage[("?", "?")] += 1

    if summary:
        typer.echo(f"DLQ entries: {len(files)}")
        for (source, stage), n in sorted(by_source_stage.items(), key=lambda x: -x[1]):
            typer.echo(f"  {source:>20s}  {stage:<12s}  {n}")

    if delete_handled:
        n_deleted = 0
        for f in files:
            try:
                f.unlink()
                n_deleted += 1
            except OSError:
                pass
        typer.echo(f"deleted {n_deleted} DLQ entries")


@app.command("compose-aor")
def compose_aor(
    output: str = typer.Option("data/geo/gcc_aor_land.geojson", "--output"),
) -> None:
    """Compose gcc_aor_land.geojson from country->AOR mapping + Natural Earth.

    Reads `config/theaters.yaml` for the country→AOR map and looks for
    Natural Earth countries at `data/geo/ne_110m_admin_0_countries.geojson`.
    For each AOR, unions country polygons. If Natural Earth is not yet
    fetched, exits non-zero with a hint to run
    `python scripts/fetch_geo_assets.py` first.
    """
    import json
    from collections import defaultdict
    from pathlib import Path

    import yaml

    from phase_zero.core.config import config_path, geo_path

    ne_path: Path = geo_path("ne_110m_admin_0_countries.geojson")
    if not ne_path.exists():
        typer.echo(
            f"natural earth countries not found at {ne_path}\n"
            "run `python scripts/fetch_geo_assets.py` first.",
            err=True,
        )
        raise typer.Exit(2)

    try:
        from shapely.geometry import mapping, shape
        from shapely.ops import unary_union
    except ImportError as exc:
        typer.echo(f"shapely required: {exc}", err=True)
        raise typer.Exit(1) from exc

    theaters_cfg = yaml.safe_load(config_path("theaters.yaml").read_text(encoding="utf-8"))
    country_to_theater: dict[str, str] = theaters_cfg.get("country_to_theater", {})

    countries_gj = json.loads(ne_path.read_text(encoding="utf-8"))
    by_theater: dict[str, list] = defaultdict(list)
    unmapped: list[str] = []

    for feat in countries_gj.get("features", []):
        props = feat.get("properties") or {}
        # Natural Earth uses ADM0_A3 / ISO_A3 / SOV_A3 — try a few
        iso3 = props.get("ADM0_A3") or props.get("ISO_A3") or props.get("SOV_A3")
        if not iso3 or iso3 == "-99":
            continue
        theater = country_to_theater.get(iso3)
        if theater is None:
            unmapped.append(iso3)
            continue
        try:
            by_theater[theater].append(shape(feat["geometry"]))
        except Exception as exc:  # noqa: BLE001
            log.warning("compose_aor.bad_geometry", iso3=iso3, error=str(exc))

    out_features = []
    for theater, geoms in by_theater.items():
        try:
            merged = unary_union(geoms)
        except Exception as exc:  # noqa: BLE001
            log.warning("compose_aor.union_failed", theater=theater, error=str(exc))
            continue
        out_features.append({
            "type": "Feature",
            "properties": {
                "theater": theater,
                "approximation": "unioned-natural-earth-110m",
                "country_count": len(geoms),
            },
            "geometry": mapping(merged),
        })

    out_gj = {
        "type": "FeatureCollection",
        "name": "gcc_aor_land",
        "_note": "Composed from Natural Earth 1:110m countries unioned by country->AOR mapping.",
        "features": out_features,
    }
    Path(output).write_text(json.dumps(out_gj), encoding="utf-8")
    typer.echo(f"ok: wrote {len(out_features)} AOR polygons to {output}")
    if unmapped:
        typer.echo(f"  warning: {len(unmapped)} unmapped ISO3 codes (skipped): {sorted(set(unmapped))[:10]}...")


if __name__ == "__main__":
    app()
