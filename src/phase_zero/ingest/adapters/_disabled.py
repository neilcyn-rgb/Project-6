"""Disabled-adapter helper for scaffolded source modules.

Adapter modules in `_imagery/`, `_ais/`, `_social/`, and `_commercial/`
expose `build(source)` returning a `DisabledAdapter`. Calling `fetch`
raises a clear `NotImplementedError` with activation guidance. Keeps
the registry import path live (the architecture is honest about what
exists) without shipping working scrapers that haven't been
ToS-/legal-/license-reviewed.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

from phase_zero.core.schema import SourceTier
from phase_zero.ingest.base import ParsedItem, RawPayload


@dataclass
class DisabledAdapter:
    name: str
    tier: SourceTier
    language: str = "en"
    activation_note: str = (
        "Adapter is scaffolded but disabled. Review the directory README "
        "(ToS, license, secrets) and set `enabled: true` in sources.yaml "
        "to activate."
    )
    adapter_version: str = "0.1.0"
    default_enabled: bool = False
    requires_secret: bool = True

    def fetch(self, since: datetime | None) -> Iterable[RawPayload]:
        raise NotImplementedError(f"{self.name}: {self.activation_note}")

    def parse(self, raw: RawPayload) -> Iterable[ParsedItem]:
        raise NotImplementedError(f"{self.name}: {self.activation_note}")

    def normalize(self, item: ParsedItem):
        raise NotImplementedError(f"{self.name}: {self.activation_note}")


def make(source) -> DisabledAdapter:
    return DisabledAdapter(name=source.name, tier=source.tier, language=source.language)
