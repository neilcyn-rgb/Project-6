"""Adapter registry — discovers source adapters from `config/sources.yaml`.

Adapters are referenced by full module path; the registry imports them
lazily and caches the instances. Disabled sources are loaded but not
scheduled.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import yaml

from phase_zero.core.config import config_path
from phase_zero.core.schema import SourceTier
from phase_zero.ingest.base import SourceAdapter


@dataclass(frozen=True)
class SourceConfig:
    name: str
    adapter_module: str
    enabled: bool
    tier: SourceTier
    language: str
    cron: str
    secret_key: str | None
    requires_secret: bool
    options: dict[str, Any]
    notes: str | None = None


@lru_cache(maxsize=1)
def load_source_configs() -> list[SourceConfig]:
    cfg = yaml.safe_load(config_path("sources.yaml").read_text(encoding="utf-8"))
    out: list[SourceConfig] = []
    for entry in cfg.get("sources", []):
        out.append(
            SourceConfig(
                name=entry["name"],
                adapter_module=entry["adapter"],
                enabled=bool(entry.get("enabled", False)),
                tier=SourceTier(entry["tier"]),
                language=entry.get("language", "en"),
                cron=entry.get("cron", "0 * * * *"),
                secret_key=entry.get("secret_key"),
                requires_secret=bool(entry.get("requires_secret", False)),
                options=dict(entry.get("options", {}) or {}),
                notes=entry.get("notes"),
            )
        )
    return out


def get_adapter(source: SourceConfig) -> SourceAdapter:
    """Import and instantiate the adapter for a source config.

    Adapters expose a `build(options)` factory; if absent, the registry
    instantiates the `Adapter` class directly with `options` as kwargs.
    """
    mod = importlib.import_module(source.adapter_module)
    if hasattr(mod, "build"):
        return mod.build(source)
    if hasattr(mod, "Adapter"):
        return mod.Adapter(name=source.name, source=source)
    raise RuntimeError(
        f"adapter module {source.adapter_module} exposes neither build() nor Adapter()"
    )


def enabled_sources() -> list[SourceConfig]:
    return [s for s in load_source_configs() if s.enabled]


def all_sources() -> list[SourceConfig]:
    return list(load_source_configs())
