from phase_zero.core.narratives import (
    apply_stance,
    infer_stance,
    keyword_match,
    load_seed_narratives,
)
from phase_zero.core.schema import NarrativeSourceStatus, NarrativeStance


def test_seed_narratives_loaded() -> None:
    narratives = load_seed_narratives()
    assert len(narratives) > 10
    for n in narratives:
        assert n.source_status == NarrativeSourceStatus.SEED
        assert n.narrative_id
        assert n.name


def test_keyword_match_finds_known_phrase() -> None:
    text = "officials reaffirmed support for a free and open Indo-Pacific"
    links = keyword_match(text)
    assert any(l.narrative_id == "n-usa-foip" for l in links)


def test_keyword_match_returns_empty_for_uninvolved_text() -> None:
    text = "weather report: storm approaching the coast tonight"
    links = keyword_match(text)
    assert links == []


def test_infer_stance_via_actor_alignment() -> None:
    narratives = load_seed_narratives()
    onechina = next(n for n in narratives if n.narrative_id == "n-prc-onechina")
    assert infer_stance("CHN", onechina) == NarrativeStance.ADVANCES
    assert infer_stance("TWN", onechina) == NarrativeStance.CONTESTS
    assert infer_stance("BRA", onechina) == NarrativeStance.NEUTRAL


def test_apply_stance_refines_link_stance() -> None:
    text = "Beijing reiterated the one-China principle and rejected the latest Taiwan independence rhetoric"
    raw_links = keyword_match(text)
    refined = apply_stance(raw_links, "CHN")
    onechina_link = next((l for l in refined if l.narrative_id == "n-prc-onechina"), None)
    assert onechina_link is not None
    assert onechina_link.stance == NarrativeStance.ADVANCES
