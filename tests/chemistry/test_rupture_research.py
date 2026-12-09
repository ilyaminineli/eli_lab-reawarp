from dataclasses import replace
from fractions import Fraction

import pytest

from reawarp.score.events import MusicalEvent
from reawarp.composition.rupture_research import (
    RuptureRecipe,
    apply_rhythmic_rupture,
    compose_rhythmic_rupture,
    plan_rhythmic_rupture,
)


def _hit(event_id, beat, *, voice="break", velocity=0.7, anchor=False):
    return MusicalEvent(
        event_id=event_id,
        voice_id=voice,
        onset_beats=Fraction(beat),
        duration_beats=Fraction(1, 8),
        kind="hit",
        velocity=velocity,
        tags=("anchor",) if anchor else (),
    )


def _fixture():
    return tuple(
        [
            _hit("kick-anchor-0", 0, voice="kick", velocity=0.95, anchor=True),
            _hit("break-1", 1, velocity=0.64),
            _hit("break-2", 2, velocity=0.58),
            _hit("break-3", 3, velocity=0.62),
            _hit("kick-anchor-4", 4, voice="kick", velocity=0.92, anchor=True),
            _hit("break-5", 5, velocity=0.52),
            _hit("break-6", 6, velocity=0.46),
            _hit("snare-anchor-7", 7, voice="snare", velocity=0.9, anchor=True),
            _hit("break-outside", 9, velocity=0.5),
        ]
    )


def _signature(events):
    return tuple(item.to_dict().items() for item in events)


def test_shatter_creates_an_asymmetric_burst_and_keeps_anchor_events():
    source = _fixture()
    result = compose_rhythmic_rupture(
        source, 0, 8, profile="shatter", seed=441
    )

    assert len(result.recipe.expansions) == 1
    expansion = result.recipe.expansions[0]
    assert expansion.operation == "burst"
    assert expansion.onset_offsets[0] == 0
    assert len(expansion.onset_offsets) >= 4
    assert len(set(expansion.onset_offsets)) == len(expansion.onset_offsets)
    assert result.recipe.omitted_event_ids
    assert result.event_delta == len(result.events) - len(source)
    assert "kick-anchor-4" not in result.omitted_event_ids
    assert "snare-anchor-7" in result.preserved_event_ids
    assert "kick-anchor-0" in result.preserved_event_ids
    assert "break-outside" in result.preserved_event_ids
    assert all(
        "rupture" in item.tags
        for item in result.events
        if item.event_id in result.derived_event_ids
    )


def test_burst_gap_profile_places_a_silence_window_after_its_burst():
    recipe = plan_rhythmic_rupture(
        _fixture(), 0, 8, profile="burst_gap", seed=2026
    )

    assert recipe.expansions[0].operation == "burst"
    assert len(recipe.silence_windows) == 1
    gap_start, gap_end = recipe.silence_windows[0]
    burst_source = next(
        item for item in _fixture()
        if item.event_id == recipe.expansions[0].source_event_id
    )
    burst_end = burst_source.onset_beats + \
        recipe.expansions[0].onset_offsets[-1]
    assert gap_start > burst_end
    assert gap_end > gap_start


def test_stutter_return_uses_a_variable_ratchet_and_preserves_later_anchor():
    result = compose_rhythmic_rupture(
        _fixture(), 0, 8, profile="stutter_return", seed=51
    )

    expansion = result.recipe.expansions[0]
    assert expansion.operation == "ratchet"
    gaps = tuple(
        right - left
        for left, right in zip(
            expansion.onset_offsets, expansion.onset_offsets[1:]
        )
    )
    assert len(set(gaps)) > 1
    assert "snare-anchor-7" in result.preserved_event_ids
    assert result.recipe.silence_windows


def test_collapse_removes_late_non_anchor_events_but_keeps_voice_residue():
    source = tuple(
        _hit(f"kick-{beat}", beat, voice="kick", anchor=beat in {0, 15})
        for beat in range(16)
    )
    result = compose_rhythmic_rupture(
        source, 0, 16, profile="collapse", seed=18
    )

    assert result.omitted_event_ids
    assert all(
        next(item for item in source if item.event_id == event_id).onset_beats >= 8
        for event_id in result.omitted_event_ids
    )
    assert "kick-0" in result.preserved_event_ids
    assert "kick-15" in result.preserved_event_ids
    assert "kick-14" in result.preserved_event_ids


def test_recipe_round_trip_preserves_exact_timing_and_decisions():
    recipe = plan_rhythmic_rupture(
        _fixture(), 0, 8, profile="stutter_return", seed="serialization"
    )

    restored = RuptureRecipe.from_dict(recipe.to_dict())
    assert restored == recipe


def test_same_seed_and_source_produce_identical_recipe_and_events():
    source = _fixture()
    first = compose_rhythmic_rupture(
        source, 0, 8, profile="shatter", seed=99
    )
    second = compose_rhythmic_rupture(
        source, 0, 8, profile="shatter", seed=99
    )

    assert first.recipe == second.recipe
    assert _signature(first.events) == _signature(second.events)


def test_source_change_invalidates_a_previously_planned_recipe():
    source = _fixture()
    recipe = plan_rhythmic_rupture(
        source, 0, 8, profile="burst_gap", seed=11
    )
    changed = tuple(
        replace(item, velocity=0.81) if item.event_id == "break-1" else item
        for item in source
    )

    with pytest.raises(ValueError, match="stale"):
        apply_rhythmic_rupture(changed, recipe)


def test_non_target_events_are_preserved_without_rewriting():
    source = _fixture()
    result = compose_rhythmic_rupture(
        source, 0, 8, profile="collapse", seed=7
    )
    original_by_id = {item.event_id: item for item in source}

    for event_id in result.preserved_event_ids:
        if event_id in original_by_id:
            assert next(
                item for item in result.events if item.event_id == event_id
            ) == original_by_id[event_id]


def test_expansion_budget_is_checked_before_application():
    with pytest.raises(ValueError, match="max_generated_events"):
        plan_rhythmic_rupture(
            _fixture(),
            0,
            8,
            profile="shatter",
            seed=9,
            max_generated_events=2,
        )


def test_explicitly_protected_event_cannot_be_omitted_or_expanded():
    source = _fixture()
    recipe = plan_rhythmic_rupture(
        source,
        0,
        8,
        profile="collapse",
        seed=18,
        protected_event_ids=("break-5",),
    )

    assert "break-5" in recipe.protected_event_ids
    assert "break-5" not in recipe.omitted_event_ids
    assert "break-5" not in {
        item.source_event_id for item in recipe.expansions
    }


def test_empty_or_invalid_rupture_windows_are_rejected():
    with pytest.raises(ValueError, match="no source events"):
        plan_rhythmic_rupture(
            _fixture(), 10, 12, profile="shatter", seed=1
        )
    with pytest.raises(ValueError, match="unknown rupture profile"):
        plan_rhythmic_rupture(
            _fixture(), 0, 8, profile="random_noise", seed=1
        )


def test_collapse_preserves_all_events_at_the_final_voice_onset():
    source = [
        _hit("kick-start", 0, voice="kick", anchor=True),
        *[
            _hit(f"kick-{beat}", beat, voice="kick")
            for beat in range(1, 15)
        ],
        _hit("kick-terminal-a", 15, voice="kick"),
        _hit("kick-terminal-b", 15, voice="kick"),
    ]
    result = compose_rhythmic_rupture(
        source, 0, 16, profile="collapse", seed=23
    )

    assert "kick-terminal-a" in result.preserved_event_ids
    assert "kick-terminal-b" in result.preserved_event_ids
    assert result.event_delta == -len(result.omitted_event_ids)
