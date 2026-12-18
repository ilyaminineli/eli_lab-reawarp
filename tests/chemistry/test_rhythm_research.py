from collections import Counter
from fractions import Fraction

import pytest

from reawarp.composition.rhythm_research import (
    PolymetricLayer,
    build_polymetric_weave,
)


def _event_signature(events):
    return tuple(
        (
            event.event_id,
            event.voice_id,
            event.onset_beats,
            event.duration_beats,
            event.velocity,
            event.articulation,
            event.tags,
            event.seed,
            tuple(sorted(event.parameters.items())),
        )
        for event in events
    )


def test_unequal_rational_cycles_keep_exact_score_time():
    layers = (
        PolymetricLayer(
            voice_id="kick",
            cycle_beats=4,
            steps_per_cycle=16,
            pulses=4,
            accent_step_indices=(0, 8),
            protected_step_indices=(0, 8),
        ),
        PolymetricLayer(
            voice_id="snare",
            cycle_beats=5,
            steps_per_cycle=10,
            pulses=3,
            phase_beats=Fraction(1, 4),
            phase_drift_per_cycle=Fraction(1, 8),
        ),
        PolymetricLayer(
            voice_id="hat",
            cycle_beats=Fraction(7, 2),
            steps_per_cycle=14,
            pulses=7,
        ),
    )
    result = build_polymetric_weave(0, 32, layers, seed=4312)
    assert result.alignment_period_beats == Fraction(1400)
    assert all(isinstance(event.onset_beats, Fraction)
               for event in result.events)
    assert all(0 <= event.onset_beats < 32 for event in result.events)
    assert Counter(event.voice_id for event in result.events) == {
        "kick": 32,
        "snare": 19,
        "hat": 64,
    }
    assert len({event.event_id for event in result.events}
               ) == result.event_count


def test_generation_is_repeatable_and_layer_streams_are_independent():
    kick = PolymetricLayer(
        voice_id="kick",
        cycle_beats=4,
        steps_per_cycle=16,
        pulses=4,
        velocity_jitter=0.05,
        dropout_probability=0.2,
    )
    hats = PolymetricLayer(
        voice_id="hat",
        cycle_beats=Fraction(7, 2),
        steps_per_cycle=14,
        pulses=6,
        phase_drift_per_cycle=Fraction(1, 32),
        velocity_jitter=0.08,
    )
    first = build_polymetric_weave(0, 24, (kick,), seed="independent-streams")
    repeated = build_polymetric_weave(
        0, 24, (kick,), seed="independent-streams")
    combined = build_polymetric_weave(
        0, 24, (kick, hats), seed="independent-streams"
    )
    assert _event_signature(first.events) == _event_signature(repeated.events)
    assert _event_signature(first.events) == _event_signature(
        tuple(event for event in combined.events if event.voice_id == "kick")
    )


def test_phase_drift_changes_cycle_alignment_without_changing_cycle_length():
    layer = PolymetricLayer(
        voice_id="phase",
        cycle_beats=4,
        steps_per_cycle=8,
        pulses=2,
        phase_drift_per_cycle=Fraction(1, 8),
    )
    result = build_polymetric_weave(0, 8, (layer,), seed=9)
    first_cycle = [
        event.onset_beats for event in result.events
        if event.parameters["cycle_index"] == 0
    ]
    second_cycle = [
        event.onset_beats - 4 for event in result.events
        if event.parameters["cycle_index"] == 1
    ]
    assert first_cycle == [Fraction(0), Fraction(2)]
    assert second_cycle == [Fraction(1, 8), Fraction(17, 8)]


def test_protected_anchor_hits_survive_full_dropout():
    layer = PolymetricLayer(
        voice_id="anchor",
        cycle_beats=4,
        steps_per_cycle=16,
        pulses=4,
        protected_step_indices=(0, 8),
        dropout_probability=1.0,
    )
    result = build_polymetric_weave(0, 8, (layer,), seed=2)
    assert len(result.events) == 4
    assert all("anchor" in event.tags for event in result.events)
    assert result.dropped_count == 4


def test_ghost_events_obey_per_cycle_cap():
    layer = PolymetricLayer(
        voice_id="ghosts",
        cycle_beats=4,
        steps_per_cycle=16,
        pulses=0,
        ghost_probability=1.0,
        ghost_velocity_scale=0.25,
        max_ghosts_per_cycle=2,
    )
    result = build_polymetric_weave(0, 12, (layer,), seed=7)
    assert len(result.events) == 6
    assert result.ghost_count == 6
    assert all(event.articulation == "ghost" for event in result.events)
    assert all(event.velocity <= 0.25 for event in result.events)


def test_event_budget_rejects_excessive_work_before_generation():
    layer = PolymetricLayer(
        voice_id="dense",
        cycle_beats=1,
        steps_per_cycle=16,
        pulses=16,
    )
    with pytest.raises(ValueError, match="event budget"):
        build_polymetric_weave(0, 100, (layer,), seed=1, max_events=8)


def test_invalid_anchor_must_refer_to_an_active_euclidean_hit():
    with pytest.raises(ValueError, match="Euclidean hits"):
        PolymetricLayer(
            voice_id="invalid",
            cycle_beats=4,
            steps_per_cycle=16,
            pulses=4,
            protected_step_indices=(1,),
        )


def test_duplicate_voice_ids_are_rejected():
    layer = PolymetricLayer(
        voice_id="same",
        cycle_beats=4,
        steps_per_cycle=16,
        pulses=4,
    )
    with pytest.raises(ValueError, match="unique"):
        build_polymetric_weave(0, 8, (layer, layer), seed=1)
