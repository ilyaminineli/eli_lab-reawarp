"""Tests for committing CHEM gestures into canonical Score phrase material."""

from dataclasses import replace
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
    frozen = freeze_clip(
        source, ArrangementPlan.from_score(source).clips[0].clip_id)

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


def _weave_recipe():
    from reawarp.composition.rhythm_research import (
        ALGORITHM_ID,
        ALGORITHM_VERSION,
        PolymetricLayer,
        build_polymetric_weave,
    )

    layers = (
        PolymetricLayer(
            voice_id="kick", cycle_beats=4, steps_per_cycle=16, pulses=4,
            accent_step_indices=(0, 8), protected_step_indices=(0, 8),
        ),
        PolymetricLayer(
            voice_id="snare", cycle_beats=5, steps_per_cycle=10, pulses=3,
            phase_beats=Fraction(1, 4),
            phase_drift_per_cycle=Fraction(1, 8),
            dropout_probability=0.08,
        ),
    )
    generated = build_polymetric_weave(
        0, 16, layers, seed=2468, max_events=4096
    )

    def layer_data(layer):
        return {
            "voice_id": layer.voice_id,
            "cycle_beats": str(layer.cycle_beats),
            "steps_per_cycle": layer.steps_per_cycle,
            "pulses": layer.pulses,
            "phase_beats": str(layer.phase_beats),
            "phase_drift_per_cycle": str(layer.phase_drift_per_cycle),
            "rotation": layer.rotation,
            "duration_beats": str(layer.duration_beats),
            "velocity": layer.velocity,
            "accent_step_indices": list(layer.accent_step_indices),
            "protected_step_indices": list(layer.protected_step_indices),
            "accent_boost": layer.accent_boost,
            "velocity_jitter": layer.velocity_jitter,
            "dropout_probability": layer.dropout_probability,
            "ghost_probability": layer.ghost_probability,
            "ghost_velocity_scale": layer.ghost_velocity_scale,
            "max_ghosts_per_cycle": layer.max_ghosts_per_cycle,
        }
    recipe = {
        "format": "eli_lab_reawarp_polymetric_weave_recipe",
        "algorithm_id": ALGORITHM_ID,
        "algorithm_version": ALGORITHM_VERSION,
        "seed": 2468,
        "variant": "after",
        "start_beats": "0",
        "end_beats": "16",
        "max_events": 4096,
        "layers": [layer_data(layer) for layer in layers],
    }
    return generated, recipe


def test_saved_polymetric_gesture_can_be_replayed_exactly():
    from reawarp.composition.experimental_material import replay_experimental_material

    generated, recipe = _weave_recipe()
    committed = apply_experimental_material_to_phrase(
        _score(), "phrase-A", generated.events,
        source_start_beats=Fraction(0), source_end_beats=Fraction(16),
        algorithm_id="polymetric_phase_weave", algorithm_version=1,
        seed=2468, recipe=recipe,
    )
    record = committed.metadata[MATERIAL_METADATA_KEY][-1]
    replay = replay_experimental_material(committed, record["material_id"])

    assert replay.algorithm_id == "polymetric_phase_weave"
    assert replay.seed == 2468
    assert replay.after_events == generated.events
    assert replay.selected_events == generated.events
    assert replay.before_events != replay.after_events
    assert replay.schema_version == 2
    assert len(replay.applied_events) == len(generated.events)


def test_saved_rupture_gesture_replays_from_its_source_snapshot():
    from reawarp.composition.experimental_material import replay_experimental_material
    from reawarp.composition.rupture_research import compose_rhythmic_rupture

    source_events = (
        _event("src-1", "8"),
        _event("src-2", "9"),
        _event("src-3", "10"),
        _event("src-4", "11"),
        _event("src-5", "12"),
    )
    base = _score()
    phrase = PhrasePlan.from_score(base).phrases[0]
    base = PhrasePlan((PhraseSpan(
        phrase_id=phrase.phrase_id,
        start_beats=phrase.start_beats,
        end_beats=phrase.end_beats,
        function=phrase.function,
        event_ids=phrase.event_ids,
    ),)).attach_to_score(base)
    rupture = compose_rhythmic_rupture(
        source_events, 8, 13, profile="stutter_return",
        seed="archive-source", max_generated_events=32,
    )
    committed = apply_experimental_material_to_phrase(
        base, "phrase-A", rupture.events,
        source_start_beats=Fraction(8), source_end_beats=Fraction(13),
        algorithm_id="rhythmic_rupture_grammar", algorithm_version=1,
        seed="archive-source",
        recipe={"rupture_recipe": rupture.recipe.to_dict(),
                "source_kind": "test"},
        source_snapshot_events=source_events,
    )
    record = committed.metadata[MATERIAL_METADATA_KEY][-1]
    replay = replay_experimental_material(committed, record["material_id"])

    assert replay.before_events == source_events
    assert replay.after_events == rupture.events
    assert replay.selected_events == rupture.events
    assert replay.source_events == source_events


def test_archive_integrity_rejects_tampered_recipe_or_applied_events():
    from copy import deepcopy
    from reawarp.composition.experimental_material import replay_experimental_material

    generated, recipe = _weave_recipe()
    committed = apply_experimental_material_to_phrase(
        _score(), "phrase-A", generated.events,
        source_start_beats=Fraction(0), source_end_beats=Fraction(16),
        algorithm_id="polymetric_phase_weave", algorithm_version=1,
        seed=2468, recipe=recipe,
    )
    raw = deepcopy(committed.metadata)
    raw[MATERIAL_METADATA_KEY][-1]["recipe"]["layers"][0]["pulses"] = 1
    tampered = replace(committed, metadata=raw)

    with pytest.raises(ValueError, match="fingerprint|identity"):
        replay_experimental_material(
            tampered, raw[MATERIAL_METADATA_KEY][-1]["material_id"]
        )


def test_review_decisions_are_append_only_and_do_not_mutate_score_events():
    from reawarp.composition.experimental_material import (
        MATERIAL_REVIEW_METADATA_KEY,
        list_experimental_material_reviews,
        record_experimental_material_review,
    )

    applied = _apply(_score())
    material_id = applied.metadata[MATERIAL_METADATA_KEY][-1]["material_id"]
    original_events = applied.events
    reviewed = record_experimental_material_review(
        applied, material_id, "keep", "The displaced snare reads as intentional."
    )
    reviewed = record_experimental_material_review(
        reviewed, material_id, "revise", "Reduce ghost density in the next pass."
    )
    history = list_experimental_material_reviews(reviewed)

    assert reviewed.events == original_events
    assert len(history) == 2
    assert [item["decision"] for item in history] == ["keep", "revise"]
    assert [item["revision"] for item in history] == [1, 2]
    assert reviewed.metadata[MATERIAL_REVIEW_METADATA_KEY] == list(history)


def test_arrangement_review_is_a_reversible_m33_audit_edit():
    from reawarp.composition.arrangement import (
        record_experimental_material_review_in_arrangement,
    )
    from reawarp.composition.experimental_material import list_experimental_material_reviews

    applied = _apply(_score())
    material_id = applied.metadata[MATERIAL_METADATA_KEY][-1]["material_id"]
    arranged = create_arrangement(applied)
    reviewed = record_experimental_material_review_in_arrangement(
        arranged, material_id, "reject", "It weakens the phrase anchor."
    )

    assert list_experimental_material_reviews(
        reviewed)[-1]["decision"] == "reject"
    assert ArrangementPlan.from_score(reviewed).revision == 1
    restored = undo_arrangement_edit(reviewed)
    assert list_experimental_material_reviews(restored) == ()
    assert ArrangementPlan.from_score(restored).revision == 2
