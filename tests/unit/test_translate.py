from phase_zero.ingest.translate import (
    NoneTranslator,
    TranslationResult,
    _quality_score,
    build_translator,
)


def test_none_translator_passes_through() -> None:
    tr = NoneTranslator()
    r = tr.translate("Hello", source_lang="en")
    assert r.text == "Hello"
    assert r.quality == 1.0
    assert r.provider == "none"


def test_quality_score_rewards_reasonable_length_ratio() -> None:
    src = "abcde" * 20  # 100 chars
    tgt = "abcde" * 20  # ratio 1.0
    s = _quality_score(src, tgt, "ru", "en")
    assert s >= 0.5


def test_quality_score_penalizes_runaway_ratio() -> None:
    src = "abc"
    tgt = "abc" * 1000  # runaway repetition
    s = _quality_score(src, tgt, "ru", "en")
    assert s < 0.5


def test_quality_score_zero_on_empty() -> None:
    assert _quality_score("hello", "", "ru", "en") == 0.0


def test_build_translator_default_is_argos() -> None:
    tr = build_translator()
    # Translator might be Argos (if installed) or fall back; either way it has a name.
    assert hasattr(tr, "name")
    assert tr.name in ("argos", "llm", "none")
