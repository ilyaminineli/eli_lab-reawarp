from fractions import Fraction

from reawarp.composition.performance_quality import (
    evaluate_phrase_events,
    rank_phrase_candidates,
)
from reawarp.score.events import MusicalEvent


def _events():
    return (
        MusicalEvent(
            event_id="a", voice_id="melody", onset_beats=Fraction(0),
            duration_beats=Fraction(1, 4), kind="note", pitch=60,
        ),
        MusicalEvent(
            event_id="b", voice_id="melody", onset_beats=Fraction(1),
            duration_beats=Fraction(1, 4), kind="note", pitch=64,
        ),
        MusicalEvent(
            event_id="c", voice_id="melody", onset_beats=Fraction(3),
            duration_beats=Fraction(1, 4), kind="note", pitch=67,
        ),
    )


def test_candidate_metrics_are_finite_and_expose_multiple_musical_dimensions():
    source = _events()
    metrics = evaluate_phrase_events(
        source, source, phrase_duration_beats=Fraction(4), target_density=0.5
    )

    assert set(metrics) == {
        "identity_retention",
        "novelty",
        "rhythmic_variety",
        "density_fit",
        "anchor_continuity",
    }
    assert all(0.0 <= value <= 1.0 for value in metrics.values())
    assert metrics["novelty"] == 0.0
    assert metrics["identity_retention"] == 1.0


def test_fragmentation_is_more_novel_and_less_identity_preserving_than_recall():
    source = _events()
    recall = evaluate_phrase_events(
        source, source, phrase_duration_beats=Fraction(4), target_density=0.5
    )
    fragmented = evaluate_phrase_events(
        source, (source[0], source[2]),
        phrase_duration_beats=Fraction(4), target_density=0.5,
    )

    assert fragmented["novelty"] > recall["novelty"]
    assert fragmented["identity_retention"] < recall["identity_retention"]


def test_candidate_ranking_is_deterministic_and_profile_weighted():
    evaluations = {
        "anchor": {
            "identity_retention": 0.95, "novelty": 0.05,
            "rhythmic_variety": 0.2, "density_fit": 0.8,
            "anchor_continuity": 0.95,
        },
        "fracture": {
            "identity_retention": 0.3, "novelty": 0.9,
            "rhythmic_variety": 0.9, "density_fit": 0.5,
            "anchor_continuity": 0.35,
        },
    }
    organic = {
        "identity_retention": 0.35, "novelty": 0.1,
        "rhythmic_variety": 0.1, "density_fit": 0.2,
        "anchor_continuity": 0.25,
    }
    chaotic = {
        "identity_retention": 0.05, "novelty": 0.55,
        "rhythmic_variety": 0.25, "density_fit": 0.05,
        "anchor_continuity": 0.1,
    }

    assert rank_phrase_candidates(evaluations, organic)[0] == "anchor"
    assert rank_phrase_candidates(evaluations, chaotic)[0] == "fracture"
    assert rank_phrase_candidates(evaluations, chaotic) == rank_phrase_candidates(
        evaluations, chaotic
    )


def test_empty_phrase_metrics_are_safe_and_finite():
    metrics = evaluate_phrase_events(
        (), (), phrase_duration_beats=Fraction(4), target_density=0.0
    )

    assert all(0.0 <= value <= 1.0 for value in metrics.values())
