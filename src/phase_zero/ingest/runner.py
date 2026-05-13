"""Ingest runner.

Two entry points:

  run_once(source_name=None, since=...)
    Drive one or all enabled adapters through fetch → parse → normalize
    → upsert in the current process. CLI uses this.

  run_scheduled()
    Long-lived APScheduler loop reading cron from sources.yaml.
    Worker container's main entry point.

Failures at each stage DLQ their input; the run continues. An
`ingest_runs` row is written per (adapter, run) regardless of outcome.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import structlog

from phase_zero.core.time import now_utc
from phase_zero.ingest import dlq
from phase_zero.ingest.posture_derive import derive as derive_facts
from phase_zero.ingest.geocode import build_geocoder
from phase_zero.ingest.normalize import normalize as normalize_item
from phase_zero.ingest.registry import (
    SourceConfig,
    enabled_sources,
    get_adapter,
    load_source_configs,
)
from phase_zero.ingest.translate import build_translator
from phase_zero.storage.base import IngestRunRecord, Repository, build_repository

log = structlog.get_logger(__name__)


def run_once(
    *,
    source_name: str | None = None,
    since: datetime | None = None,
    repo: Repository | None = None,
) -> dict[str, Any]:
    """Run one or all adapters once. Returns a per-source summary."""
    repo = repo or build_repository()
    translator = build_translator()
    geocoder = build_geocoder()

    sources: list[SourceConfig]
    if source_name:
        sources = [s for s in load_source_configs() if s.name == source_name]
        if not sources:
            raise ValueError(f"unknown source: {source_name}")
        if not sources[0].enabled:
            log.warning("ingest.run.source_disabled", source=source_name)
    else:
        sources = enabled_sources()

    summary: dict[str, Any] = {}
    for s in sources:
        run_started = now_utc()
        items_fetched = 0
        items_translated = 0
        items_normalized = 0
        failed_translate = 0
        failed_normalize = 0
        last_error: str | None = None

        try:
            adapter = get_adapter(s)
        except Exception as exc:  # noqa: BLE001
            dlq.write(source=s.name, stage="bootstrap", error=exc, payload={"config": s.__dict__})
            last_error = f"adapter init: {exc}"
            log.error("ingest.run.adapter_init_failed", source=s.name, error=str(exc))
            repo.record_ingest_run(IngestRunRecord(
                source=s.name, run_started=run_started, run_finished=now_utc(),
                error_summary=last_error,
            ))
            summary[s.name] = {"error": last_error}
            continue

        try:
            for raw in adapter.fetch(since):
                items_fetched += 1
                try:
                    parsed_iter = adapter.parse(raw)
                except Exception as exc:  # noqa: BLE001
                    dlq.write(source=s.name, stage="parse", error=exc, payload=raw)
                    last_error = str(exc)
                    continue

                for parsed in parsed_iter:
                    if parsed.language and parsed.language != "en":
                        items_translated += 1
                    try:
                        event = normalize_item(
                            parsed,
                            translator=translator,
                            geocoder=geocoder,
                            adapter_name=s.name,
                            adapter_version=getattr(adapter, "adapter_version", "0.1.0"),
                        )
                    except Exception as exc:  # noqa: BLE001
                        failed_normalize += 1
                        last_error = str(exc)
                        dlq.write(source=s.name, stage="normalize", error=exc, payload=parsed)
                        continue

                    try:
                        repo.upsert_event(event)
                        for fact in derive_facts(event):
                            repo.record_posture_fact(fact)
                        items_normalized += 1
                    except Exception as exc:  # noqa: BLE001
                        failed_normalize += 1
                        last_error = str(exc)
                        dlq.write(source=s.name, stage="upsert", error=exc, payload=event)
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
            dlq.write(source=s.name, stage="fetch", error=exc, payload={})
            log.error("ingest.run.fetch_failed", source=s.name, error=str(exc))

        repo.record_ingest_run(IngestRunRecord(
            source=s.name,
            run_started=run_started,
            run_finished=now_utc(),
            items_fetched=items_fetched,
            items_translated=items_translated,
            items_normalized=items_normalized,
            items_failed_translate=failed_translate,
            items_failed_normalize=failed_normalize,
            error_summary=last_error,
        ))
        summary[s.name] = {
            "fetched": items_fetched,
            "normalized": items_normalized,
            "failed_normalize": failed_normalize,
            "error": last_error,
        }
        log.info(
            "ingest.run.source_complete",
            source=s.name,
            fetched=items_fetched,
            normalized=items_normalized,
            failed=failed_normalize,
        )

    return summary


def run_scheduled() -> None:
    """APScheduler-driven long-running worker. Used by `phase-zero worker`."""
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger

    sched = BlockingScheduler(timezone="UTC")
    sources = enabled_sources()
    if not sources:
        log.warning("ingest.scheduler.no_enabled_sources")
        return

    for s in sources:
        try:
            trigger = CronTrigger.from_crontab(s.cron, timezone="UTC")
        except Exception as exc:  # noqa: BLE001
            log.error("ingest.scheduler.invalid_cron", source=s.name, cron=s.cron, error=str(exc))
            continue

        def _job(name: str = s.name) -> None:
            log.info("ingest.scheduler.tick", source=name)
            try:
                run_once(source_name=name)
            except Exception as exc:  # noqa: BLE001
                log.error("ingest.scheduler.run_failed", source=name, error=str(exc))

        sched.add_job(_job, trigger=trigger, id=s.name, replace_existing=True)
        log.info("ingest.scheduler.scheduled", source=s.name, cron=s.cron)

    log.info("ingest.scheduler.starting", source_count=len(sources))
    sched.start()
