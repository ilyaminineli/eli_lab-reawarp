"""Tests for committing CHEM gestures into canonical Score phrase material."""

from fractions import Fraction

import pytest

from reawarp.composition.arrangement import (
    ArrangementPlan,
    apply_experimental_material_to_arrangement,
    create_arrangement,
    freeze_clip,
    undo_arrangement_edit,
)
from reawarp.composition.experimental_material import (
    MATERIAL_METADATA_KEY,
    apply_experimental_material_to_phrase,
)
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.score.time import TempoMap


def _event(event_id: str, onset: str, voice: str = "kick") -> MusicalEvent:
    return MusicalEvent(
        event_id=event_id,
        voice_id=voice,
        onset_beats=Fraction(onset),
        duration_beats=Fraction(1, 4),
        kind="hit",
        velocity=0.8,
    )


def _score() -> Score:
    score = Score(
        title="Experimental material fixture",
        tempo_map=TempoMap.constant(120),
        events=(
            _event("old-kick", "8"),
            _event("old-snare", "10", "snare"),
        ),
    )
    phrase = PhraseSpan(
        phrase_id="phrase-A",
        start_beats=Fraction(8),
        end_beats=Fraction(12),
        function="continuation",
        event_ids=("old-kick", "old-snare"),
    )
    return PhrasePlan((phrase,)).attach_to_score(score)


def _gesture():
    return (
        _event("weave-kick", "0"),
        _event("weave-snare", "2", "snare"),
    )


def _apply(score: Score, *, mode: str = "replace") -> Score:
    return apply_experimental_material_to_phrase(
        score,
        "phrase-A",
        _gesture(),
        source_start_beats=Fraction(0),
        source_end_beats=Fraction(4),
        algorithm_id="test_phase_weave",
        algorithm_version=1,
        seed="repro-seed",
        recipe={"cycle": "7/2", "variant": "after"},
        mode=mode,
    )


def test_replace_import_maps_rational_events_and_retains_recipe():
    source = _score()
    committed = _apply(source)

    phrase = PhrasePlan.from_score(committed).phrases[0]
    imported = [
        item for item in committed.events if item.event_id in phrase.event_ids
    ]

    assert source.events == _score().events
    assert len(imported) == 2
    assert [item.onset_beats for item in imported] == [
        Fraction(8), Fraction(10)
    ]
    assert all(item.event_id.startswith("chem-") for item in imported)
    assert not {"old-kick", "old-snare"} & {
        item.event_id for item in committed.events
    }
    record = committed.metadata[MATERIAL_METADATA_KEY][-1]
    assert record["algorithm_id"] == "test_phase_weave"
    assert record["seed"] == "repro-seed"
    assert record["recipe"]["cycle"] == "7/2"
    assert record["time_mapping_scale"] == "1"


def test_materialisation_is_deterministic_and_duplicate_safe():
    first = _apply(_score())
    second = _apply(_score())
    first_ids = PhrasePlan.from_score(first).phrases[0].event_ids
    second_ids = PhrasePlan.from_score(second).phrases[0].event_ids

    assert first_ids == second_ids
    with pytest.raises(ValueError, match="already been applied"):
        _apply(first)


def test_layer_mode_preserves_existing_phrase_events():
    source = _score()
    committed = _apply(source, mode="layer")
    phrase = PhrasePlan.from_score(committed).phrases[0]

    assert "old-kick" in phrase.event_ids
    assert "old-snare" in phrase.event_ids
    assert len(phrase.event_ids) == 4
    assert {item.event_id for item in source.events}.issubset(
        {item.event_id for item in committed.events}
    )


def test_active_arrangement_import_updates_clip_and_is_undoable():
    source = create_arrangement(_score())
    committed = apply_experimental_material_to_arrangement(
        source,
        "phrase-A",
        _gesture(),
        source_start_beats=Fraction(0),
        source_end_beats=Fraction(4),
        algorithm_id="test_rupture",
        algorithm_version=1,
        seed=7,
        recipe={"profile": "stutter_return"},
        mode="replace",
    )

    plan = ArrangementPlan.from_score(committed)
    clip = plan.clips[0]
    phrase = PhrasePlan.from_score(committed).phrases[0]
    assert clip.event_ids == phrase.event_ids
    assert clip.origin == "manual"
    assert "Test Rupture" in clip.label
    assert plan.revision == 1

    restored = undo_arrangement_edit(committed)
    assert PhrasePlan.from_score(restored).phrases[0].event_ids == (
        "old-kick", "old-snare"
    )
    assert ArrangementPlan.from_score(restored).revision == 2


def test_frozen_arrangement_clip_rejects_materialisation():
    source = create_arrangement(_score())
    frozen = freeze_clip(source, ArrangementPlan.from_score(source).clips[0].clip_id)

    with pytest.raises(ValueError, match="frozen"):
        apply_experimental_material_to_arrangement(
            frozen,
            "phrase-A",
            _gesture(),
            source_start_beats=Fraction(0),
            source_end_beats=Fraction(4),
            algorithm_id="test_rupture",
            algorithm_version=1,
            seed=7,
            recipe={"profile": "collapse"},
        )
