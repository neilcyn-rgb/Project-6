"""Translation-pipeline integration.

Validates that the normalize stage:
  - Calls the translator only for non-English source language.
  - Retains `raw_text` and `raw_language` always.
  - Records translation provider + quality.
  - Survives a translator that returns empty text (event still
    ingests, just without `translated_text`).

The Argos models are heavy and language-pair-specific; these tests use
a deterministic stub so the pipeline is verified independently of MT
quality. End-to-end Argos verification belongs in a manual smoke
script, not the test suite.
"""
from __future__ import annotations

from datetime import datetime, timezone

from phase_zero.core.schema import SourceTier
from phase_zero.ingest.base import ParsedItem
from phase_zero.ingest.geocode import OfflineGazetteerGeocoder
from phase_zero.ingest.normalize import normalize
from phase_zero.ingest.translate import TranslationResult


class StubTranslator:
    """Deterministic translator for tests. Quality varies by source lang."""

    name = "stub"
    _quality = {"zh": 0.7, "ko": 0.65, "ru": 0.78}

    def translate(
        self, text: str, *, source_lang: str, target_lang: str = "en"
    ) -> TranslationResult:
        if not text.strip() or source_lang == target_lang:
            return TranslationResult(text=text, provider=self.name, quality=1.0)
        return TranslationResult(
            text=f"[en from {source_lang}] {text}",
            provider=self.name,
            quality=self._quality.get(source_lang, 0.5),
        )

    def healthcheck(self) -> bool:
        return True


class EmptyTranslator:
    """Simulates an MT failure — returns empty text."""

    name = "empty"

    def translate(self, text: str, *, source_lang: str, target_lang: str = "en") -> TranslationResult:
        return TranslationResult(text="", provider=self.name, quality=0.0)

    def healthcheck(self) -> bool:
        return False


def _utc() -> datetime:
    return datetime(2026, 5, 1, tzinfo=timezone.utc)


def _zh_item() -> ParsedItem:
    return ParsedItem(
        source_name="pla_daily_cn",
        source_tier=SourceTier.STATE_MEDIA,
        language="zh",
        headline="解放军在台湾海峡进行例行巡航",
        summary="国防部声明强调一中原则,反对外部干涉",
        raw_text="国防部声明强调一中原则,反对外部干涉。例行巡航维护国家主权。",
        published_at=_utc(),
        actor_primary_iso3="CHN",
        suggested_subcategory="STRATEGIC_MESSAGING",
    )


def _en_item() -> ParsedItem:
    return ParsedItem(
        source_name="dvids",
        source_tier=SourceTier.OFFICIAL_USG,
        language="en",
        headline="USS Chung-Hoon transits Taiwan Strait",
        summary="Routine transit.",
        raw_text="Full release text.",
        published_at=_utc(),
        actor_primary_iso3="USA",
        suggested_subcategory="FONOP",
    )


def _normalize(item: ParsedItem, *, translator) -> object:
    return normalize(
        item,
        translator=translator,
        geocoder=OfflineGazetteerGeocoder(),
        adapter_name=item.source_name,
        adapter_version="0.1.0",
    )


def test_zh_event_translated_and_original_retained(repo) -> None:
    event = _normalize(_zh_item(), translator=StubTranslator())
    assert event.raw_language == "zh"
    assert event.raw_text.startswith("国防部")
    assert event.translated_text is not None
    assert event.translated_text.startswith("[en from zh]")
    assert event.translation_provider == "stub"
    assert event.translation_quality == 0.7
    # `language` (UI display) is normalized to en when translation present.
    assert event.language == "en"

    repo.upsert_event(event)
    fetched = repo.get_event(str(event.event_id))
    assert fetched.raw_text == event.raw_text
    assert fetched.raw_language == "zh"
    assert fetched.translated_text == event.translated_text
    assert fetched.translation_quality == 0.7


def test_english_event_skips_translation(repo) -> None:
    event = _normalize(_en_item(), translator=StubTranslator())
    assert event.raw_language == "en"
    assert event.translated_text is None
    assert event.translation_provider is None
    assert event.translation_quality is None


def test_translator_failure_does_not_block_ingest(repo) -> None:
    event = _normalize(_zh_item(), translator=EmptyTranslator())
    # Original retained regardless of translation outcome.
    assert event.raw_text.startswith("国防部")
    # Empty translation means no translated_* fields written.
    assert event.translated_text is None
    assert event.translation_quality is None
    # Event still upserts cleanly.
    assert repo.upsert_event(event) is True
