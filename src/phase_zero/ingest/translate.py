"""Translator Protocol and implementations.

Default: ArgosTranslator (offline neural MT, vendored models, air-gap clean).
Stub: LLMTranslator — placeholder for connectivity-permitted higher-quality
translation; selected via PHASE_ZERO_TRANSLATOR=llm.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

import structlog

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class TranslationResult:
    text: str
    provider: str
    quality: float


class Translator(Protocol):
    name: str

    def translate(self, text: str, *, source_lang: str, target_lang: str = "en") -> TranslationResult: ...

    def healthcheck(self) -> bool: ...


class ArgosTranslator:
    """Offline neural MT using Argos Translate.

    Models are downloaded by `scripts/fetch_translation_models.py` and
    vendored under `data/translation/`. The first translation per
    language pair lazy-loads the model into memory.
    """

    name = "argos"

    def __init__(self, *, target_lang: str = "en") -> None:
        self.target_lang = target_lang
        self._loaded: bool = False

    def _load(self) -> None:
        if self._loaded:
            return
        try:
            import argostranslate.package
            import argostranslate.translate  # noqa: F401
        except ImportError:
            log.error("translate.argos.not_installed")
            self._loaded = False
            return
        try:
            argostranslate.package.update_package_index()
        except Exception as exc:  # noqa: BLE001
            log.warning("translate.argos.index_update_failed", error=str(exc))
        self._loaded = True

    def translate(
        self, text: str, *, source_lang: str, target_lang: str = "en"
    ) -> TranslationResult:
        if not text.strip():
            return TranslationResult(text="", provider=self.name, quality=0.0)
        if source_lang == target_lang:
            return TranslationResult(text=text, provider=self.name, quality=1.0)

        self._load()
        try:
            import argostranslate.translate as at
        except ImportError:
            return TranslationResult(text="[translation unavailable]", provider=self.name, quality=0.0)

        try:
            translated = at.translate(text, source_lang, target_lang)
            quality = _quality_score(text, translated, source_lang, target_lang)
            return TranslationResult(text=translated, provider=self.name, quality=quality)
        except Exception as exc:  # noqa: BLE001
            log.warning("translate.argos.failed", error=str(exc), source=source_lang)
            return TranslationResult(text="", provider=self.name, quality=0.0)

    def healthcheck(self) -> bool:
        try:
            import argostranslate  # noqa: F401
            return True
        except ImportError:
            return False


class LLMTranslator:
    """Stub. v0.1 raises NotImplementedError; v0.2+ wires to an LLM endpoint."""

    name = "llm"

    def translate(
        self, text: str, *, source_lang: str, target_lang: str = "en"
    ) -> TranslationResult:
        raise NotImplementedError("LLMTranslator is not implemented in v0.1")

    def healthcheck(self) -> bool:
        return False


class NoneTranslator:
    """Pass-through. Use when source language is already English everywhere."""

    name = "none"

    def translate(
        self, text: str, *, source_lang: str, target_lang: str = "en"
    ) -> TranslationResult:
        return TranslationResult(text=text, provider=self.name, quality=1.0)

    def healthcheck(self) -> bool:
        return True


def build_translator() -> Translator:
    backend = os.environ.get("PHASE_ZERO_TRANSLATOR", "argos").lower()
    if backend == "argos":
        return ArgosTranslator()
    if backend == "llm":
        return LLMTranslator()
    if backend == "none":
        return NoneTranslator()
    raise ValueError(f"unknown PHASE_ZERO_TRANSLATOR={backend!r}")


# Quality priors per (source_lang, target_lang). Argos quality varies a
# lot by pair; these priors anchor the deterministic quality score.
_LANG_PAIR_PRIORS: dict[tuple[str, str], float] = {
    ("ru", "en"): 0.78,
    ("zh", "en"): 0.70,
    ("ko", "en"): 0.65,
    ("fa", "en"): 0.65,
    ("ar", "en"): 0.72,
}


def _quality_score(src_text: str, translated: str, src_lang: str, tgt_lang: str) -> float:
    if not translated.strip():
        return 0.0
    prior = _LANG_PAIR_PRIORS.get((src_lang, tgt_lang), 0.6)
    # Length-ratio heuristic: translation length should be in a reasonable
    # band relative to source. Outliers (truncation, runaway repetition)
    # discount quality.
    src_len = max(len(src_text), 1)
    ratio = len(translated) / src_len
    if 0.4 <= ratio <= 2.5:
        ratio_score = 1.0
    elif 0.2 <= ratio < 0.4 or 2.5 < ratio <= 4.0:
        ratio_score = 0.7
    else:
        ratio_score = 0.4
    return round(prior * ratio_score, 3)
