from dataclasses import replace
from fractions import Fraction

from reawarp.composition.performance import PerformanceBrief, PerformanceState
from reawarp.composition.performance_director import PerformanceDirector
from reawarp.composition.performance_policies import register_builtin_performance_policies
from reawarp.composition.performance_providers import PerformancePolicyRegistry, PerformanceSnapshot
from reawarp.config import GenerationConfig


def _brief(profile):
    return PerformanceBrief(
        performance_id="policy-test",
        title="Policy test",
        profile=profile,
        seed=417,
        base_config=GenerationConfig(duration=12.0, bpm=120.0).to_dict(),
        duration_seconds=12.0,
        chaos=0.72,
        density=0.58,
        mutation=0.66,
        space=0.42,
    )


def _state(position=Fraction(0), decision_index=0):
    return PerformanceState(
        performance_id="policy-test",
        status="generating",
        revision=decision_index,
        position_beats=position,
        decision_index=decision_index,
    )


def _snapshot(position=Fraction(0), revision=0, summaries=None):
    return PerformanceSnapshot(
        performance_id="policy-test",
        revision=revision,
        project_fingerprint="a" * 64,
        score_fingerprint="b" * 64,
        position_beats=position,
        available_operations=("develop_phrase@1",),
        section_ids=("section-1", "section-2"),
        phrase_ids=("phrase-1", "phrase-2", "phrase-silent"),
        active_motif_ids=("motif-a",),
        active_roles=("kick", "melody"),
        diagnostics={
            "phrase_summaries": summaries or [
                {
                    "phrase_id": "phrase-1",
                    "start_beats": "0",
                    "end_beats": "4",
                    "parent_section_id": "section-1",
                    "motif_ids": ["motif-a"],
                    "event_count": 8,
                    "roles": ["melody"],
                },
                {
                    "phrase_id": "phrase-2",
                    "start_beats": "4",
                    "end_beats": "8",
                    "parent_section_id": "section-2",
                    "motif_ids": ["motif-a"],
                    "event_count": 6,
                    "roles": ["melody"],
                },
            ],
        },
    )


def test_builtin_registry_exposes_all_eight_musical_profiles():
    registry = PerformancePolicyRegistry()
    registered = register_builtin_performance_policies(registry)

    assert set(registered) == {
        "CHAOTIC", "ORGANIC", "FRACTURED", "HYPERACTIVE",
        "HYPNOTIC", "ASYMMETRIC", "AMBIENT", "HYBRID",
    }
    assert set(registry.available_profiles()) == set(registered)


def test_profiles_use_distinct_operation_families_and_preference_vectors():
    registry = PerformancePolicyRegistry()
    register_builtin_performance_policies(registry)
    decisions = {}
    for profile in sorted(registry.available_profiles()):
        director = PerformanceDirector(registry)
        decision = director.next_decision(
            _brief(profile), _state(), _snapshot()
        )
        decisions[profile] = decision

    operation_sets = {
        tuple(decision.parameters["operations"])
        for decision in decisions.values()
    }
    weight_vectors = {
        tuple(sorted(decision.parameters["quality_weights"].items()))
        for decision in decisions.values()
    }
    assert len(operation_sets) >= 6
    assert len(weight_vectors) == 8
    assert all(decision.operation ==
               "develop_phrase" for decision in decisions.values())


def test_policy_proposal_is_deterministic_and_advances_by_exact_phrase_boundary():
    registry = PerformancePolicyRegistry()
    register_builtin_performance_policies(registry)
    director = PerformanceDirector(registry)
    brief = _brief("ORGANIC")
    state = _state(position=Fraction(4), decision_index=1)
    snapshot = _snapshot(position=Fraction(4), revision=1)

    first = director.next_decision(brief, state, snapshot)
    second = director.next_decision(brief, state, snapshot)

    assert first == second
    assert first.target_id == "phrase-2"
    assert first.seed_stream.startswith("performance/")
    assert first.parameters["candidate_count"] >= 2


def test_silent_phrase_is_advanced_with_no_change_instead_of_invalid_mutation():
    registry = PerformancePolicyRegistry()
    register_builtin_performance_policies(registry)
    director = PerformanceDirector(registry)
    summaries = [{
        "phrase_id": "phrase-silent",
        "start_beats": "0",
        "end_beats": "4",
        "parent_section_id": "section-1",
        "motif_ids": [],
        "event_count": 0,
        "roles": [],
    }]

    decision = director.next_decision(
        _brief("FRACTURED"), _state(), _snapshot(summaries=summaries)
    )

    assert decision.target_id == "phrase-silent"
    assert decision.parameters["operations"] == ["no_change"]


def test_chaos_macro_shifts_profile_weights_toward_novelty_and_rhythmic_change():
    registry = PerformancePolicyRegistry()
    register_builtin_performance_policies(registry)
    director = PerformanceDirector(registry)

    low = director.next_decision(
        replace(_brief("ORGANIC"), chaos=0.05),
        _state(),
        _snapshot(),
    )
    high = director.next_decision(
        replace(_brief("ORGANIC"), chaos=0.95),
        _state(),
        _snapshot(),
    )

    low_weights = low.parameters["quality_weights"]
    high_weights = high.parameters["quality_weights"]
    assert high_weights["novelty"] > low_weights["novelty"]
    assert high_weights["rhythmic_variety"] > low_weights["rhythmic_variety"]
    assert high_weights["identity_retention"] < low_weights["identity_retention"]


def test_density_mutation_and_space_macros_shape_distinct_policy_controls():
    registry = PerformancePolicyRegistry()
    register_builtin_performance_policies(registry)
    director = PerformanceDirector(registry)

    def decide(**changes):
        return director.next_decision(
            replace(_brief("ORGANIC"), **changes),
            _state(),
            _snapshot(),
        )

    sparse = decide(density=0.15)
    dense = decide(density=0.85)
    assert sparse.parameters["target_density"] == 0.15
    assert dense.parameters["target_density"] == 0.85
    assert (
        sparse.parameters["quality_weights"]["density_fit"]
        != dense.parameters["quality_weights"]["density_fit"]
    )

    low_mutation = decide(mutation=0.1)
    high_mutation = decide(mutation=0.9)
    assert (
        low_mutation.parameters["candidate_count"]
        < high_mutation.parameters["candidate_count"]
    )

    close_space = decide(space=0.1)
    open_space = decide(space=0.9)
    assert (
        close_space.parameters["quality_weights"]["anchor_continuity"]
        < open_space.parameters["quality_weights"]["anchor_continuity"]
    )
