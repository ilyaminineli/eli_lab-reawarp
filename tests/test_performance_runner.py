"""M45 detached performance runner and resume tests."""

from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest

from reawarp.composition.performance import PerformanceBrief
from reawarp.composition.performance_director import PerformanceDirector
from reawarp.composition.performance_providers import (
    PerformanceActionProposal,
    PerformancePolicyRegistry,
    PerformancePolicyUnavailableError,
)
from reawarp.core.performance_checkpoint import PerformanceCheckpointStore
from reawarp.core.performance_runner import (
    PerformanceExecutionResult,
    PerformanceOperationRegistry,
    PerformanceRunner,
    ReawarpPerformanceBackend,
)
from reawarp.variations import clone_project, project_fingerprint


class CountingEngine:
    def __init__(self, project):
        self.project = project
        self.calls = 0

    def generate(self, *, config, cancel_event=None):
        self.calls += 1
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("generation cancelled")
        return clone_project(self.project)


class OneTickPolicy:
    profile_id = "ORGANIC"
    provider_id = "test-organic-policy"
    provider_version = "1"

    def propose_action(self, brief, state, snapshot):
        if state.decision_index >= 1:
            return None
        return PerformanceActionProposal(
            performance_id=brief.performance_id,
            base_revision=state.revision,
            target_kind="performance",
            target_id=None,
            operation="test_tick",
            operation_version="1",
            reason="Apply one deterministic test operation.",
            source_fingerprint=snapshot.project_fingerprint,
            parameters={"amount": 0.125},
            seed_stream="performance/test/tick/1",
            changed_dimensions=("stem_audio",),
            preserved_dimensions=("source_project",),
        )


class TickOperation:
    operation_id = "test_tick"
    operation_version = "1"

    def __init__(self, cancel_after_apply=False):
        self.calls = 0
        self.cancel_after_apply = cancel_after_apply

    def apply(self, project, decision, brief, state, cancel_event=None):
        self.calls += 1
        project.stems["kick"][0, 0] = np.float32(
            decision.parameters["amount"]
        )
        if self.cancel_after_apply:
            cancel_event.set()
        return project


def _brief(**overrides):
    values = {
        "performance_id": "runner-session-01",
        "title": "Runner integration fixture",
        "profile": "ORGANIC",
        "seed": 417,
        "base_config": {
            "bpm": 137,
            "duration": 5.0,
            "sample_rate": 22_050,
            "seed": 417,
        },
        "duration_seconds": 5.0,
        "tempo_bounds": (60.0, 220.0),
        "output_roles": ("kick", "snare", "hat", "break"),
        "max_decisions": 8,
    }
    values.update(overrides)
    return PerformanceBrief(**values)


def _director():
    policies = PerformancePolicyRegistry()
    policies.register(OneTickPolicy())
    return PerformanceDirector(policies)


def _backend(project, operation=None):
    operations = PerformanceOperationRegistry()
    if operation is not None:
        operations.register(operation)
    engine = CountingEngine(project)
    backend = ReawarpPerformanceBackend(
        operation_registry=operations,
        engine=engine,
    )
    return backend, engine


def test_run_executes_only_registered_operations_and_checkpoints_result(
    small_project, tmp_path
) -> None:
    source = clone_project(small_project)
    source_fingerprint = project_fingerprint(source)
    operation = TickOperation()
    backend, engine = _backend(small_project, operation)
    runner = PerformanceRunner(
        _director(),
        backend,
        checkpoint_store=PerformanceCheckpointStore(),
    )

    result = runner.run(
        _brief(),
        checkpoint_path=tmp_path / "session",
    )

    assert engine.calls == 1
    assert operation.calls == 1
    assert result.state.status == "completed"
    assert result.state.decision_index == 1
    assert len(result.record.decisions) == 1
    assert result.record.decisions[0].outcome == "applied"
    assert result.project.stems["kick"][0, 0] == np.float32(0.125)
    assert project_fingerprint(source) == source_fingerprint
    assert result.checkpoint_path is not None
    assert (tmp_path / "session" / "latest.json").is_file()


def test_missing_policy_fails_before_project_generation(small_project) -> None:
    backend, engine = _backend(small_project, TickOperation())
    runner = PerformanceRunner(
        PerformanceDirector(PerformancePolicyRegistry()),
        backend,
    )

    with pytest.raises(PerformancePolicyUnavailableError, match="ORGANIC"):
        runner.run(_brief())

    assert engine.calls == 0


def test_missing_operation_fails_without_mutating_generated_project(
    small_project,
) -> None:
    class AdvertisesMissingOperationBackend(ReawarpPerformanceBackend):
        def build_snapshot(self, project, brief, state):
            snapshot = super().build_snapshot(project, brief, state)
            return replace(
                snapshot,
                available_operations=("test_tick@1",),
            )

    engine = CountingEngine(small_project)
    backend = AdvertisesMissingOperationBackend(
        operation_registry=PerformanceOperationRegistry(),
        engine=engine,
    )
    runner = PerformanceRunner(_director(), backend)

    with pytest.raises(RuntimeError, match="operation provider unavailable"):
        runner.run(_brief())

    assert engine.calls == 1


def test_from_material_requires_matching_source_fingerprint_and_is_detached(
    small_project,
) -> None:
    source = clone_project(small_project)
    original_fingerprint = project_fingerprint(source)
    wrong_brief = _brief(
        source_mode="from_material",
        source_project_fingerprint="f" * 64,
    )
    backend, engine = _backend(small_project, TickOperation())
    runner = PerformanceRunner(_director(), backend)

    with pytest.raises(ValueError, match="source project fingerprint"):
        runner.run(wrong_brief, source_project=source)
    assert engine.calls == 0
    assert project_fingerprint(source) == original_fingerprint

    brief = _brief(
        source_mode="from_material",
        source_project_fingerprint=original_fingerprint,
    )
    result = runner.run(brief, source_project=source)

    assert result.project is not source
    assert result.state.source_project_fingerprint == original_fingerprint
    assert project_fingerprint(source) == original_fingerprint


def test_cancel_during_operation_discards_uncommitted_candidate_and_saves_safe_state(
    small_project, tmp_path
) -> None:
    from threading import Event

    operation = TickOperation(cancel_after_apply=True)
    backend, engine = _backend(small_project, operation)
    runner = PerformanceRunner(
        _director(),
        backend,
        checkpoint_store=PerformanceCheckpointStore(),
    )
    cancelled = Event()

    result = runner.run(
        _brief(),
        checkpoint_path=tmp_path / "cancelled-session",
        cancel_event=cancelled,
    )

    assert engine.calls == 1
    assert operation.calls == 1
    assert result.state.status == "cancelled"
    assert result.state.decision_index == 0
    assert result.record.decisions == ()
    assert result.project.stems["kick"][0, 0] == np.float32(0.0)
    restored_project, restored_state, restored_record = (
        PerformanceCheckpointStore().load_latest(tmp_path / "cancelled-session")
    )
    assert restored_state == result.state
    assert restored_record == result.record
    assert project_fingerprint(
        restored_project) == project_fingerprint(result.project)


def test_resume_continues_from_last_committed_decision_without_repeating_it(
    small_project, tmp_path
) -> None:
    operation = TickOperation()
    backend, engine = _backend(small_project, operation)
    store = PerformanceCheckpointStore()
    runner = PerformanceRunner(
        _director(),
        backend,
        checkpoint_store=store,
        checkpoint_interval=1,
    )
    root = tmp_path / "resumable-session"

    first = runner.run(_brief(), checkpoint_path=root)
    assert first.state.decision_index == 1
    assert operation.calls == 1

    resumed = runner.resume(root)

    assert engine.calls == 1
    assert operation.calls == 1
    assert resumed.state.status == "completed"
    assert resumed.state.decision_index == 1
    assert len(resumed.record.decisions) == 1
    assert resumed.record.decisions[0].action_id == first.record.decisions[0].action_id


def test_runner_rejects_source_mode_without_source_project(small_project) -> None:
    backend, _ = _backend(small_project, TickOperation())
    runner = PerformanceRunner(_director(), backend)
    brief = _brief(
        source_mode="from_material",
        source_project_fingerprint="a" * 64,
    )

    with pytest.raises(ValueError, match="source project is required"):
        runner.run(brief)


def test_runner_preserves_fractional_beat_position_in_backend_result(small_project) -> None:
    class PositionOperation(TickOperation):
        def apply(self, project, decision, brief, state, cancel_event=None):
            self.calls += 1
            project.stems["kick"][0, 0] = 0.125
            return project

    operation = PositionOperation()
    backend, _ = _backend(small_project, operation)
    runner = PerformanceRunner(_director(), backend)

    result = runner.run(_brief())

    # The production runner must not quantize its state clock to float frames.
    assert isinstance(result.state.position_beats, Fraction)


class CandidateTickOperation(TickOperation):
    def apply(self, project, decision, brief, state, cancel_event=None):
        self.calls += 1
        project.stems["kick"][0, 0] = np.float32(
            decision.parameters["amount"]
        )
        return PerformanceExecutionResult(
            project=project,
            candidate_ids=("phrase-candidate-a", "phrase-candidate-b"),
            selected_candidate_id="phrase-candidate-b",
            diagnostics={
                "quality_metrics": {
                    "identity_retention": 0.8,
                    "novelty": 0.4,
                    "rhythmic_variety": 0.6,
                    "density_fit": 0.7,
                    "anchor_continuity": 0.9,
                },
                "quality_weights": {
                    "identity_retention": 0.2,
                    "novelty": 0.2,
                    "rhythmic_variety": 0.2,
                    "density_fit": 0.2,
                    "anchor_continuity": 0.2,
                },
            },
        )


def test_runner_persists_selected_phrase_candidate_and_quality_history(small_project):
    operation = CandidateTickOperation()
    backend, _engine = _backend(small_project, operation)
    runner = PerformanceRunner(_director(), backend)

    result = runner.run(_brief())

    decision = result.record.decisions[0]
    assert decision.candidate_ids == (
        "phrase-candidate-a", "phrase-candidate-b"
    )
    assert decision.selected_candidate_id == "phrase-candidate-b"
    assert decision.parameters["selected_quality_metrics"]["anchor_continuity"] == 0.9
    assert result.state.recent_operations[-1]["selected_candidate_id"] == (
        "phrase-candidate-b"
    )
    assert result.state.recent_operations[-1]["quality_metrics"][
        "anchor_continuity"
    ] == 0.9


@pytest.mark.parametrize("checkpoint_interval", (1, 4))
def test_checkpoint_storage_failure_does_not_discard_completed_render(
    small_project, checkpoint_interval
):
    class FullDiskCheckpointStore:
        def __init__(self):
            self.calls = 0

        def save(self, *args, **kwargs):
            self.calls += 1
            raise OSError(28, "No space left on device")

    operation = TickOperation()
    backend, _engine = _backend(small_project, operation)
    checkpoint_store = FullDiskCheckpointStore()
    runner = PerformanceRunner(
        _director(),
        backend,
        checkpoint_store=checkpoint_store,
        checkpoint_interval=checkpoint_interval,
    )

    result = runner.run(
        _brief(),
        checkpoint_path="unwritable-performance-checkpoint",
    )

    assert operation.calls == 1
    assert result.state.status == "completed"
    assert result.state.decision_index == 1
    assert result.project.stems["kick"][0, 0] == np.float32(0.125)
    assert result.checkpoint_path is None
    assert "No space left on device" in result.checkpoint_error
    assert result.record.diagnostics["checkpoint_error"] == result.checkpoint_error
    # An intermediate failure disables further writes for this session, so
    # finalisation cannot obscure the completed render with a second ENOSPC.
    assert checkpoint_store.calls == 1

