"""M45 policy-provider and deterministic director integration contracts."""

from fractions import Fraction

import pytest

from reawarp.composition.performance import (
    PerformanceBrief,
    PerformanceDecision,
    PerformanceState,
)
from reawarp.composition.performance_director import (
    PerformanceDirector,
    PerformancePolicyUnavailableError,
)
from reawarp.composition.performance_providers import (
    PerformanceActionProposal,
    PerformancePolicyRegistry,
    PerformanceSnapshot,
)
from reawarp.config import GenerationConfig
from reawarp.core.random_streams import derive_seed


PROJECT_FINGERPRINT = "c" * 64
SCORE_FINGERPRINT = "d" * 64


class OrganicPolicy:
    profile_id = "ORGANIC"
    provider_id = "chemistry-organic"
    provider_version = "1"

    def propose_action(self, brief, state, snapshot):
        return PerformanceActionProposal(
            performance_id=brief.performance_id,
            base_revision=state.revision,
            target_kind="phrase",
            target_id="phrase-2",
            operation="develop_phrase",
            operation_version="1",
            reason="Develop the established phrase while retaining its motif identity.",
            source_fingerprint=snapshot.project_fingerprint,
            parameters={"variation": "moderate"},
            seed_stream="performance/section-2/phrase-2/develop",
            mutable_fields=("rhythm", "register"),
            changed_dimensions=("rhythm",),
            preserved_dimensions=("motif_identity",),
        )


def _brief(**changes):
    values = {
        "performance_id": "director-session-01",
        "title": "Organic session",
        "profile": "ORGANIC",
        "seed": 417,
        "base_config": GenerationConfig(bpm=132, duration=24).to_dict(),
        "output_roles": ("kick", "snare", "hat", "ambience"),
        "locked_roles": ("kick",),
        "pinned_motif_ids": ("motif-anchor",),
        "frozen_phrase_ids": ("phrase-frozen",),
        "max_decisions": 16,
    }
    values.update(changes)
    return PerformanceBrief(**values)


def _state(**changes):
    values = {
        "performance_id": "director-session-01",
        "revision": 4,
        "status": "generating",
        "current_section_id": "section-2",
        "current_phrase_id": "phrase-2",
        "position_beats": Fraction(16),
        "active_motif_ids": ("motif-anchor",),
        "locked_roles": ("kick",),
        "pinned_motif_ids": ("motif-anchor",),
        "frozen_phrase_ids": ("phrase-frozen",),
        "decision_index": 2,
        "decision_ids": ("action-0001", "action-0002"),
        "seed_counters": {"performance/section-2": 2},
        "project_fingerprint": PROJECT_FINGERPRINT,
    }
    values.update(changes)
    return PerformanceState(**values)


def _snapshot(**changes):
    values = {
        "performance_id": "director-session-01",
        "revision": 4,
        "project_fingerprint": PROJECT_FINGERPRINT,
        "score_fingerprint": SCORE_FINGERPRINT,
        "position_beats": Fraction(16),
        "current_section_id": "section-2",
        "current_phrase_id": "phrase-2",
        "available_operations": ("develop_phrase@1", "preserve@1"),
        "section_ids": ("section-1", "section-2"),
        "phrase_ids": ("phrase-1", "phrase-2", "phrase-frozen"),
        "active_motif_ids": ("motif-anchor", "motif-secondary"),
        "active_sound_object_ids": ("object-ambient",),
        "active_roles": ("kick", "snare", "hat", "ambience"),
        "diagnostics": {"project_revision": 4},
    }
    values.update(changes)
    return PerformanceSnapshot(**values)


def _director(policy=None):
    registry = PerformancePolicyRegistry()
    if policy is not None:
        registry.register(policy)
    return PerformanceDirector(registry)


def test_director_compiles_a_deterministic_decision_from_policy_proposal() -> None:
    brief, state, snapshot = _brief(), _state(), _snapshot()
    director = _director(OrganicPolicy())

    first = director.next_decision(brief, state, snapshot)
    second = director.next_decision(brief, state, snapshot)

    assert isinstance(first, PerformanceDecision)
    assert first == second
    assert first.decision_index == 3
    assert first.source_revision == 4
    assert first.source_fingerprint == PROJECT_FINGERPRINT
    assert first.seed == derive_seed(
        brief.seed, "performance/section-2/phrase-2/develop"
    )
    assert first.target_id == "phrase-2"
    assert first.changed_dimensions == ("rhythm",)
    assert first.preserved_dimensions == ("motif_identity",)


def test_policy_registry_reports_missing_chemistry_profile_as_unavailable() -> None:
    with pytest.raises(PerformancePolicyUnavailableError, match="ORGANIC"):
        _director().next_decision(_brief(), _state(), _snapshot())


def test_director_rejects_locked_roles_and_frozen_phrases() -> None:
    class LockedRolePolicy:
        profile_id = "ORGANIC"
        provider_id = "test-policy"
        provider_version = "1"

        def propose_action(self, brief, state, snapshot):
            return PerformanceActionProposal(
                performance_id=brief.performance_id,
                base_revision=state.revision,
                target_kind="role",
                target_id="kick",
                operation="mutate_role",
                operation_version="1",
                reason="Attempt a locked role mutation.",
                source_fingerprint=snapshot.project_fingerprint,
                seed_stream="performance/section-2/kick/mutate",
                changed_dimensions=("rhythm",),
            )

    with pytest.raises(ValueError, match="locked role"):
        _director(LockedRolePolicy()).next_decision(
            _brief(), _state(), _snapshot()
        )

    class FrozenPhrasePolicy(OrganicPolicy):
        def propose_action(self, brief, state, snapshot):
            proposal = super().propose_action(brief, state, snapshot)
            return PerformanceActionProposal(
                **{
                    **proposal.__dict__,
                    "target_id": "phrase-frozen",
                }
            )

    with pytest.raises(ValueError, match="frozen phrase"):
        _director(FrozenPhrasePolicy()).next_decision(
            _brief(), _state(), _snapshot()
        )


def test_director_rejects_stale_revision_and_source_fingerprint() -> None:
    director = _director(OrganicPolicy())
    with pytest.raises(ValueError, match="revision"):
        director.next_decision(
            _brief(), _state(), _snapshot(revision=3)
        )
    with pytest.raises(ValueError, match="fingerprint"):
        director.next_decision(
            _brief(),
            _state(),
            _snapshot(project_fingerprint="e" * 64),
        )


def test_director_rejects_unregistered_operation_and_decision_budget() -> None:
    class UnknownOperationPolicy(OrganicPolicy):
        def propose_action(self, brief, state, snapshot):
            proposal = super().propose_action(brief, state, snapshot)
            data = proposal.to_dict()
            data["operation"] = "invented_operation"
            return PerformanceActionProposal.from_dict(data)

    with pytest.raises(ValueError, match="not available"):
        _director(UnknownOperationPolicy()).next_decision(
            _brief(), _state(), _snapshot()
        )

    with pytest.raises(ValueError, match="decision budget"):
        _director(OrganicPolicy()).next_decision(
            _brief(max_decisions=2), _state(), _snapshot()
        )


def test_pinned_motif_must_preserve_its_identity() -> None:
    class PinnedMotifPolicy:
        profile_id = "ORGANIC"
        provider_id = "test-pinned"
        provider_version = "1"

        def propose_action(self, brief, state, snapshot):
            return PerformanceActionProposal(
                performance_id=brief.performance_id,
                base_revision=state.revision,
                target_kind="motif",
                target_id="motif-anchor",
                operation="transform_motif",
                operation_version="1",
                reason="Test a motif transformation.",
                source_fingerprint=snapshot.project_fingerprint,
                seed_stream="performance/section-2/motif-anchor/transform",
                changed_dimensions=("motif_identity",),
            )

    with pytest.raises(ValueError, match="pinned motif identity"):
        _director(PinnedMotifPolicy()).next_decision(
            _brief(), _state(), _snapshot()
        )


def test_policy_receives_detached_session_snapshots() -> None:
    class MutatingPolicy(OrganicPolicy):
        def propose_action(self, brief, state, snapshot):
            state.seed_counters["tampered"] = 99
            snapshot.diagnostics["tampered"] = True
            return super().propose_action(brief, state, snapshot)

    state = _state()
    snapshot = _snapshot()
    _director(MutatingPolicy()).next_decision(_brief(), state, snapshot)

    assert "tampered" not in state.seed_counters
    assert "tampered" not in snapshot.diagnostics


def test_policy_registry_rejects_duplicate_profile_registration() -> None:
    registry = PerformancePolicyRegistry()
    registry.register(OrganicPolicy())

    with pytest.raises(ValueError, match="already registered"):
        registry.register(OrganicPolicy())
