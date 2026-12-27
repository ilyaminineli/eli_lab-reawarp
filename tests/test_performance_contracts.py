"""M45 performance-session schema and provenance contracts."""

from fractions import Fraction

import pytest

from reawarp.composition.performance import (
    PERFORMANCE_PROFILES,
    PerformanceBrief,
    PerformanceDecision,
    PerformanceRecord,
    PerformanceState,
)
from reawarp.composition.section_memory import SectionMemory
from reawarp.config import GenerationConfig


SOURCE_FINGERPRINT = "a" * 64
OUTPUT_FINGERPRINT = "b" * 64


def _brief(**overrides) -> PerformanceBrief:
    values = {
        "performance_id": "performance-test-001",
        "title": "A bounded autonomous session",
        "profile": "ORGANIC",
        "seed": 417,
        "base_config": GenerationConfig(bpm=132, duration=30).to_dict(),
        "duration_seconds": 30,
        "tempo_bounds": (110, 150),
        "chaos": 0.25,
        "density": 0.6,
        "mutation": 0.4,
        "space": 0.7,
        "output_roles": ("kick", "snare", "hat", "ambience"),
        "locked_roles": ("kick",),
        "pinned_motif_ids": ("motif-anchor",),
        "frozen_phrase_ids": ("phrase-frozen",),
        "max_sections": 12,
        "max_decisions": 96,
    }
    values.update(overrides)
    return PerformanceBrief(**values)


def _decision(**overrides) -> PerformanceDecision:
    values = {
        "performance_id": "performance-test-001",
        "action_id": "action-0001",
        "decision_index": 1,
        "target_kind": "phrase",
        "target_id": "phrase-2",
        "operation": "preserve",
        "operation_version": "1",
        "reason": "Retain the established motif before changing its response.",
        "source_revision": 3,
        "source_fingerprint": SOURCE_FINGERPRINT,
        "parameters": {"scope": "phrase"},
        "mutable_fields": (),
        "changed_dimensions": (),
        "preserved_dimensions": ("rhythm", "motif_identity"),
        "seed_stream": "performance/section-2/phrase-2/preserve",
        "seed": 90210,
        "candidate_ids": ("candidate-01",),
        "selected_candidate_id": "candidate-01",
        "outcome": "applied",
    }
    values.update(overrides)
    return PerformanceDecision(**values)


def test_performance_brief_round_trip_and_profile_vocabulary() -> None:
    brief = _brief()
    restored = PerformanceBrief.from_dict(brief.to_dict())

    assert PERFORMANCE_PROFILES == {
        "CHAOTIC",
        "ORGANIC",
        "FRACTURED",
        "HYPERACTIVE",
        "HYPNOTIC",
        "ASYMMETRIC",
        "AMBIENT",
        "HYBRID",
    }
    assert restored == brief
    assert restored.generation_config.bpm == 132
    assert restored.duration_seconds == 30
    assert restored.locked_roles == ("kick",)


def test_performance_brief_rejects_unbounded_duration_and_unknown_profile() -> None:
    with pytest.raises(ValueError, match="180"):
        _brief(duration_seconds=181)
    with pytest.raises(ValueError, match="profile"):
        _brief(profile="RANDOM")


def test_from_material_brief_requires_a_source_fingerprint() -> None:
    with pytest.raises(ValueError, match="source project fingerprint"):
        _brief(source_mode="from_material")
    brief = _brief(
        source_mode="from_material",
        source_project_fingerprint=SOURCE_FINGERPRINT,
    )
    assert brief.source_project_fingerprint == SOURCE_FINGERPRINT


def test_performance_state_preserves_rational_position_and_section_memory() -> None:
    memory = SectionMemory().to_dict()
    state = PerformanceState(
        performance_id="performance-test-001",
        revision=4,
        status="checkpointed",
        current_section_id="section-2",
        current_phrase_id="phrase-2",
        position_beats=Fraction(37, 8),
        macro_state={
            "energy": 0.4,
            "density": 0.6,
            "tension": 0.7,
            "brightness": 0.5,
            "spatial_intent": 0.8,
            "rhythmic_instability": 0.2,
        },
        active_motif_ids=("motif-anchor",),
        locked_roles=("kick",),
        pinned_motif_ids=("motif-anchor",),
        frozen_phrase_ids=("phrase-frozen",),
        section_memory=memory,
        decision_index=3,
        decision_ids=("action-0001", "action-0002", "action-0003"),
        seed_counters={"section-2/phrase-2": 3},
        source_project_fingerprint=SOURCE_FINGERPRINT,
        project_fingerprint=OUTPUT_FINGERPRINT,
    )

    restored = PerformanceState.from_dict(state.to_dict())

    assert restored == state
    assert restored.position_beats == Fraction(37, 8)
    assert restored.section_memory["schema_version"] == 1


def test_state_rejects_macro_values_outside_unit_interval_and_invalid_memory() -> None:
    with pytest.raises(ValueError, match="density"):
        PerformanceState(
            performance_id="performance-test-001",
            macro_state={"density": 1.1},
        )
    with pytest.raises(ValueError, match="section memory"):
        PerformanceState(
            performance_id="performance-test-001",
            section_memory={"format": "not-section-memory"},
        )


def test_performance_decision_round_trip_records_seed_and_lineage() -> None:
    decision = _decision()
    restored = PerformanceDecision.from_dict(decision.to_dict())

    assert restored == decision
    assert restored.seed == 90210
    assert restored.seed_stream.endswith("preserve")
    assert restored.selected_candidate_id == "candidate-01"


def test_performance_decision_rejects_conflicting_dimensions_and_bad_hash() -> None:
    with pytest.raises(ValueError, match="both changed and preserved"):
        _decision(
            changed_dimensions=("rhythm",),
            preserved_dimensions=("rhythm",),
        )
    with pytest.raises(ValueError, match="SHA-256"):
        _decision(source_fingerprint="not-a-fingerprint")


def test_performance_record_round_trip_validates_its_session_identity() -> None:
    brief = _brief()
    state = PerformanceState(
        performance_id=brief.performance_id,
        revision=1,
        status="completed",
        decision_index=1,
        decision_ids=("action-0001",),
        project_fingerprint=OUTPUT_FINGERPRINT,
    )
    record = PerformanceRecord(
        performance_id=brief.performance_id,
        brief=brief,
        state=state,
        decisions=(_decision(),),
        output_project_fingerprint=OUTPUT_FINGERPRINT,
        source_asset_hashes=(SOURCE_FINGERPRINT,),
        engine_versions={"reawarp": "0.12.0", "director": "1"},
        render_hashes={"master": OUTPUT_FINGERPRINT},
        stop_reason="duration_reached",
        human_review_notes=("Return of the opening motif is audible.",),
    )

    restored = PerformanceRecord.from_dict(record.to_dict())

    assert restored == record
    assert restored.decisions[0].action_id == "action-0001"
    assert restored.stop_reason == "duration_reached"


def test_performance_record_rejects_cross_session_decisions() -> None:
    brief = _brief()
    state = PerformanceState(performance_id=brief.performance_id)
    wrong_session_decision = _decision(performance_id="another-performance")

    with pytest.raises(ValueError, match="different performance"):
        PerformanceRecord(
            performance_id=brief.performance_id,
            brief=brief,
            state=state,
            decisions=(wrong_session_decision,),
        )


def test_performance_models_reject_unknown_schema_versions() -> None:
    payload = _brief().to_dict()
    payload["schema_version"] = 999

    with pytest.raises(ValueError, match="unsupported performance brief schema"):
        PerformanceBrief.from_dict(payload)
