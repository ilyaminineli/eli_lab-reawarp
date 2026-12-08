import json

import numpy as np
import pytest

from reawarp.composition.break_genealogy import (
    ReassemblyRecipe,
    analyze_break_genealogy,
    apply_fragment_reassembly,
    compose_fragment_reassembly,
    plan_fragment_reassembly,
    subdivide_fragment,
)


def _genealogy(*, stereo=False):
    sample_rate = 8_000
    mono = np.zeros(8_000, dtype=np.float32)
    for index, start in enumerate((400, 1500, 2600, 3700, 4800, 5900, 7000)):
        count = 220
        time = np.arange(count, dtype=np.float32) / sample_rate
        mono[start:start + count] = 0.7 * np.sin(
            2.0 * np.pi * (180 + index * 13) * time
        )
    audio = (
        np.column_stack((mono, mono * 0.72)).astype(np.float32)
        if stereo
        else mono
    )
    return analyze_break_genealogy(
        audio,
        sample_rate,
        threshold=0.18,
        min_interval_ms=28.0,
        max_fragments=64,
    )


def test_transient_analysis_builds_an_exact_source_partition():
    genealogy = _genealogy()
    fragments = genealogy.leaf_fragments

    assert len(fragments) >= 6
    assert fragments[0].source_start_frame == 0
    assert fragments[-1].source_end_frame == genealogy.frame_count
    assert all(
        left.source_end_frame == right.source_start_frame
        for left, right in zip(fragments, fragments[1:])
    )
    assert all(item.parent_fragment_id == genealogy.source_id for item in fragments)
    assert genealogy.channels == 1


def test_source_fingerprint_and_fragment_ids_are_deterministic():
    first = _genealogy()
    second = _genealogy()

    assert first.source_fingerprint == second.source_fingerprint
    assert first.source_id == second.source_id
    assert [item.fragment_id for item in first.leaf_fragments] == [
        item.fragment_id for item in second.leaf_fragments
    ]


def test_genealogy_manifest_is_json_safe_and_records_source_provenance():
    genealogy = _genealogy()
    payload = genealogy.manifest()

    encoded = json.dumps(payload)
    assert payload["source_id"] == genealogy.source_id
    assert payload["source_fingerprint"] == genealogy.source_fingerprint
    assert payload["leaf_fragment_ids"] == [
        item.fragment_id for item in genealogy.leaf_fragments
    ]
    assert "audio" not in encoded.lower()


def test_subdivision_preserves_parent_and_adds_children_with_ancestry():
    genealogy = _genealogy()
    parent = genealogy.leaf_fragments[2]
    midpoint = (parent.source_start_frame + parent.source_end_frame) // 2
    refined = subdivide_fragment(genealogy, parent.fragment_id, (midpoint,))

    children = tuple(
        item for item in refined.leaf_fragments
        if item.parent_fragment_id == parent.fragment_id
    )
    assert len(children) == 2
    assert refined.fragment(parent.fragment_id) == parent
    assert children[0].source_start_frame == parent.source_start_frame
    assert children[-1].source_end_frame == parent.source_end_frame
    assert refined.ancestry(children[0].fragment_id) == (
        children[0].fragment_id,
        parent.fragment_id,
        genealogy.source_id,
    )


def test_cutup_keeps_source_edges_and_uses_each_leaf_once():
    genealogy = _genealogy()
    result = compose_fragment_reassembly(
        genealogy, mode="cutup", seed=912, edge_fade_ms=0
    )

    placed = [item.fragment_id for item in result.recipe.placements]
    assert placed[0] == genealogy.leaf_fragments[0].fragment_id
    assert placed[-1] == genealogy.leaf_fragments[-1].fragment_id
    assert sorted(placed) == sorted(
        item.fragment_id for item in genealogy.leaf_fragments
    )
    assert result.audio.shape == genealogy.source_audio.shape
    assert result.recipe.output_frames == genealogy.frame_count
    assert result.audio.dtype == np.float32


def test_cutup_is_deterministic_for_source_seed_and_mode():
    genealogy = _genealogy()
    first = plan_fragment_reassembly(genealogy, mode="cutup", seed="same-seed")
    second = plan_fragment_reassembly(genealogy, mode="cutup", seed="same-seed")

    assert first == second
    assert first.recipe_id == second.recipe_id


def test_fracture_builds_asymmetric_clusters_with_intentional_silence():
    genealogy = _genealogy()
    result = compose_fragment_reassembly(
        genealogy, mode="fracture", seed=17, gap_ms=24
    )

    assert len(result.recipe.intentional_gaps) == 2
    assert result.recipe.output_frames > genealogy.frame_count
    for start, end in result.recipe.intentional_gaps:
        assert np.all(result.audio[start:end] == 0.0)
    gestures = {item.gesture for item in result.recipe.placements}
    assert {"opening_anchor", "fracture_cluster_a", "fracture_cluster_b", "return_anchor"} <= gestures


def test_stutter_return_repeats_one_real_fragment_with_a_velocity_contour():
    genealogy = _genealogy()
    result = compose_fragment_reassembly(
        genealogy,
        mode="stutter_return",
        seed=2026,
        stutter_repeats=4,
        gap_ms=20,
    )

    stutters = [
        item for item in result.recipe.placements
        if item.gesture == "stutter_return_fragment"
    ]
    assert len(stutters) == 4
    assert len({item.fragment_id for item in stutters}) == 1
    assert len({item.duration_frames for item in stutters}) > 1
    assert len(result.recipe.intentional_gaps) == 1
    repeated_fragment = genealogy.fragment(stutters[0].fragment_id)
    assert all(
        item.fragment_id == repeated_fragment.fragment_id
        for item in stutters
    )
    assert result.recipe.output_frames > genealogy.frame_count


def test_reverse_call_adds_a_reversed_answer_from_the_same_source_region():
    genealogy = _genealogy()
    result = compose_fragment_reassembly(
        genealogy, mode="reverse_call", seed=83, edge_fade_ms=0
    )

    answer_index = next(
        index for index, item in enumerate(result.recipe.placements)
        if item.gesture == "reversed_answer"
    )
    answer = result.recipe.placements[answer_index]
    assert answer.reverse is True
    source_fragment = genealogy.fragment(answer.fragment_id)
    expected = genealogy.source_audio[
        source_fragment.source_start_frame:source_fragment.source_end_frame
    ][::-1]
    actual = result.audio[answer.start_frame:answer.end_frame]
    np.testing.assert_allclose(actual, expected * answer.gain, atol=1e-6)


def test_reassembly_lineage_maps_every_placement_back_to_source_frames():
    genealogy = _genealogy()
    result = compose_fragment_reassembly(
        genealogy, mode="reverse_call", seed=8
    )

    assert len(result.lineage) == len(result.recipe.placements)
    for record, placement in zip(result.lineage, result.recipe.placements):
        fragment = genealogy.fragment(placement.fragment_id)
        assert record.fragment_id == placement.fragment_id
        assert record.ancestry[-1] == genealogy.source_id
        assert record.source_start_frame == fragment.source_start_frame
        assert record.source_end_frame == fragment.source_end_frame
        assert record.output_start_frame == placement.start_frame
        assert record.output_end_frame == placement.end_frame


def test_recipe_round_trip_keeps_frame_accurate_placements():
    genealogy = _genealogy()
    recipe = plan_fragment_reassembly(
        genealogy, mode="stutter_return", seed="round-trip"
    )

    restored = ReassemblyRecipe.from_dict(recipe.to_dict())
    assert restored == recipe


def test_changed_source_audio_rejects_a_stale_recipe():
    genealogy = _genealogy()
    recipe = plan_fragment_reassembly(genealogy, mode="cutup", seed=7)
    changed_audio = genealogy.source_audio.copy()
    changed_audio[100] = 0.5
    changed = analyze_break_genealogy(
        changed_audio,
        genealogy.sample_rate,
        threshold=0.18,
        min_interval_ms=28.0,
    )

    with pytest.raises(ValueError, match="stale"):
        apply_fragment_reassembly(changed, recipe)


def test_recursive_split_rejects_non_leaf_and_invalid_boundaries():
    genealogy = _genealogy()
    parent = genealogy.leaf_fragments[1]
    midpoint = (parent.source_start_frame + parent.source_end_frame) // 2
    refined = subdivide_fragment(genealogy, parent.fragment_id, (midpoint,))

    with pytest.raises(ValueError, match="leaf"):
        subdivide_fragment(refined, parent.fragment_id, (midpoint + 1,))
    with pytest.raises(ValueError, match="strictly inside"):
        subdivide_fragment(genealogy, parent.fragment_id, (parent.source_start_frame,))


def test_reassembly_rejects_too_few_fragments_and_too_small_output_budget():
    genealogy = _genealogy()
    with pytest.raises(ValueError, match="at least three"):
        plan_fragment_reassembly(
            genealogy,
            mode="cutup",
            seed=1,
            fragment_ids=(genealogy.leaf_fragments[0].fragment_id,
                          genealogy.leaf_fragments[1].fragment_id),
        )

    with pytest.raises(ValueError, match="cannot contain the planned"):
        plan_fragment_reassembly(
            genealogy,
            mode="stutter_return",
            seed=1,
            output_frames=100,
        )


def test_stereo_audio_shape_and_channel_relationship_survive_reassembly():
    genealogy = _genealogy(stereo=True)
    result = compose_fragment_reassembly(
        genealogy, mode="cutup", seed=6, edge_fade_ms=0
    )

    assert result.audio.shape == (genealogy.frame_count, 2)
    np.testing.assert_allclose(
        result.audio[:, 1], result.audio[:, 0] * 0.72, atol=1e-5
    )


def test_source_audio_is_not_mutated_or_made_writable_by_reassembly():
    genealogy = _genealogy()
    original = genealogy.source_audio.copy()
    result = compose_fragment_reassembly(
        genealogy, mode="fracture", seed=91
    )

    assert not genealogy.source_audio.flags.writeable
    np.testing.assert_array_equal(genealogy.source_audio, original)
    assert result.audio.flags.writeable
