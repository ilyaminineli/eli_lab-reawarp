"""Bounded, detached orchestration for Autonomous Performance sessions.

Musical choices are supplied by a registered PerformancePolicyProvider.
Production operations are supplied by an explicit operation registry (M43/M44
adapters). This module owns the session loop, source isolation, invariants,
cancellation and checkpoint/resume; it does not invent musical behaviour.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, replace
from fractions import Fraction
from time import perf_counter
from typing import Any, Callable, Mapping, Protocol

import numpy as np

from reawarp.composition.performance import (
    PerformanceBrief,
    PerformanceDecision,
    PerformanceRecord,
    PerformanceState,
)
from reawarp.composition.performance_director import PerformanceDirector
from reawarp.composition.performance_providers import (
    PerformancePolicyUnavailableError,
    PerformanceSnapshot,
)
from reawarp.composition.section_memory import (
    SectionMemory,
    section_memory_from_score,
)
from reawarp.core.project import ReawarpProject
from reawarp.variations import clone_project, project_fingerprint


class PerformanceExecutionUnavailableError(RuntimeError):
    """Raised when a policy proposes an operation with no production adapter."""


class PerformanceOperationProvider(Protocol):
    operation_id: str
    operation_version: str

    def apply(
        self,
        project: ReawarpProject,
        decision: PerformanceDecision,
        brief: PerformanceBrief,
        state: PerformanceState,
        cancel_event: Any | None = None,
    ) -> "PerformanceExecutionResult | ReawarpProject": ...


def _cancelled(cancel_event: Any | None, operation: str) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise RuntimeError(f"performance {operation} cancelled")


def _json_object(value: Mapping[str, Any], name: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must be a JSON object")
    try:
        return json.loads(
            json.dumps(
                dict(value),
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
                default=str,
            )
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{name} must contain finite JSON-compatible values") from exc


def _fraction(value: Any, name: str) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a non-negative rational beat")
    try:
        result = value if isinstance(value, Fraction) else Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(
            f"{name} must be a non-negative rational beat") from exc
    if result < 0:
        raise ValueError(f"{name} must be a non-negative rational beat")
    return result


def _score_fingerprint(project: ReawarpProject) -> str:
    payload = json.dumps(
        project.to_score().to_dict(),
        sort_keys=True,
        ensure_ascii=False,
        default=str,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True, slots=True)
class PerformanceExecutionResult:
    """A fully rendered or symbolically updated candidate returned by an operation."""

    project: ReawarpProject
    position_beats: Fraction | None = None
    current_section_id: str | None = None
    current_phrase_id: str | None = None
    active_motif_ids: tuple[str, ...] | None = None
    active_sound_object_ids: tuple[str, ...] | None = None
    macro_state: Mapping[str, Any] | None = None
    section_memory: Mapping[str, Any] | None = None
    budget_consumption: Mapping[str, Any] | None = None
    candidate_ids: tuple[str, ...] = ()
    selected_candidate_id: str | None = None
    diagnostics: Mapping[str, Any] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if not isinstance(self.project, ReawarpProject):
            raise TypeError(
                "performance execution result requires a ReawarpProject")
        if self.position_beats is not None:
            object.__setattr__(
                self,
                "position_beats",
                _fraction(self.position_beats, "execution position"),
            )
        for name in ("current_section_id", "current_phrase_id"):
            value = getattr(self, name)
            if value is not None and not str(value).strip():
                raise ValueError(f"{name} cannot be empty")
        for name in ("active_motif_ids", "active_sound_object_ids"):
            values = getattr(self, name)
            if values is not None:
                normalized = tuple(str(item).strip() for item in values)
                if any(not item for item in normalized) or len(normalized) != len(set(normalized)):
                    raise ValueError(
                        f"{name} must contain unique non-empty IDs")
                object.__setattr__(self, name, normalized)
        candidates = tuple(str(item).strip() for item in self.candidate_ids)
        if any(not item for item in candidates) or len(candidates) != len(set(candidates)):
            raise ValueError(
                "execution candidate_ids must be unique and non-empty")
        object.__setattr__(self, "candidate_ids", candidates)
        if self.selected_candidate_id is not None:
            selected = str(self.selected_candidate_id).strip()
            if not selected or selected not in candidates:
                raise ValueError(
                    "selected_candidate_id must occur in candidate_ids")
            object.__setattr__(self, "selected_candidate_id", selected)
        if self.macro_state is not None:
            object.__setattr__(
                self, "macro_state", _json_object(
                    self.macro_state, "execution macro_state")
            )
        if self.section_memory is not None:
            memory = (
                self.section_memory
                if isinstance(self.section_memory, SectionMemory)
                else SectionMemory.from_dict(self.section_memory)
            )
            object.__setattr__(self, "section_memory", memory.to_dict())
        if self.budget_consumption is not None:
            object.__setattr__(
                self,
                "budget_consumption",
                _json_object(self.budget_consumption,
                             "execution budget_consumption"),
            )
        object.__setattr__(
            self,
            "diagnostics",
            _json_object(self.diagnostics or {}, "execution diagnostics"),
        )


class PerformanceOperationRegistry:
    """Allow-listed adapters from validated decisions to existing Reawarp services."""

    def __init__(self) -> None:
        self._providers: dict[str, PerformanceOperationProvider] = {}

    def register(self, provider: PerformanceOperationProvider) -> None:
        operation = str(provider.operation_id).strip()
        version = str(provider.operation_version).strip()
        if not operation or not version:
            raise ValueError("performance operation identity cannot be empty")
        key = f"{operation}@{version}"
        if key in self._providers:
            raise ValueError(
                f"performance operation already registered: {key}")
        if any(character.isspace() for character in operation):
            raise ValueError(
                "performance operation ID cannot contain whitespace")
        self._providers[key] = provider

    def resolve(self, operation: str, version: str) -> PerformanceOperationProvider:
        key = f"{str(operation).strip()}@{str(version).strip()}"
        provider = self._providers.get(key)
        if provider is None:
            raise PerformanceExecutionUnavailableError(
                f"performance operation provider unavailable: {key}"
            )
        return provider

    def available_operations(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))

    def execute(
        self,
        project: ReawarpProject,
        decision: PerformanceDecision,
        brief: PerformanceBrief,
        state: PerformanceState,
        *,
        cancel_event: Any | None = None,
    ) -> PerformanceExecutionResult:
        """Apply an operation to a detached candidate and discard it on failure."""
        _cancelled(cancel_event, "operation")
        before = project_fingerprint(project)
        provider = self.resolve(decision.operation, decision.operation_version)
        candidate = clone_project(project)
        result = provider.apply(
            candidate, decision, brief, state, cancel_event=cancel_event
        )
        _cancelled(cancel_event, "operation")
        if project_fingerprint(project) != before:
            raise RuntimeError(
                "performance operation mutated its committed input project"
            )
        if isinstance(result, PerformanceExecutionResult):
            execution = result
        elif isinstance(result, ReawarpProject):
            execution = PerformanceExecutionResult(project=result)
        else:
            raise TypeError(
                "performance operation must return ReawarpProject or PerformanceExecutionResult"
            )
        if execution.project is project:
            raise RuntimeError(
                "performance operation returned the committed input project"
            )
        if execution.project.sample_rate != project.sample_rate:
            raise ValueError(
                "performance operation cannot change the project sample rate")
        if execution.project.frame_count != project.frame_count:
            raise ValueError(
                "performance operation cannot change the project frame count")
        return execution


class PerformanceExecutionBackend(Protocol):
    def create_initial_project(
        self,
        brief: PerformanceBrief,
        source_project: ReawarpProject | None,
        *,
        cancel_event: Any | None = None,
    ) -> ReawarpProject: ...

    def build_snapshot(
        self,
        project: ReawarpProject,
        brief: PerformanceBrief,
        state: PerformanceState,
    ) -> PerformanceSnapshot: ...

    def execute_decision(
        self,
        project: ReawarpProject,
        decision: PerformanceDecision,
        brief: PerformanceBrief,
        state: PerformanceState,
        *,
        cancel_event: Any | None = None,
    ) -> PerformanceExecutionResult: ...


class ReawarpPerformanceBackend:
    """Production backend using existing engine, Score, memory and clone services."""

    VERSION = "1"

    def __init__(
        self,
        *,
        operation_registry: PerformanceOperationRegistry | None = None,
        engine: Any | None = None,
    ) -> None:
        self.operation_registry = operation_registry or PerformanceOperationRegistry()
        if engine is None:
            from reawarp.core.engine import ReawarpEngine

            engine = ReawarpEngine()
        self.engine = engine

    def create_initial_project(
        self,
        brief: PerformanceBrief,
        source_project: ReawarpProject | None,
        *,
        cancel_event: Any | None = None,
    ) -> ReawarpProject:
        _cancelled(cancel_event, "initialisation")
        if brief.source_mode == "from_material":
            if source_project is None:
                raise ValueError(
                    "source project is required for from_material sessions")
            actual = project_fingerprint(source_project)
            if actual != brief.source_project_fingerprint:
                raise ValueError(
                    "source project fingerprint does not match the performance brief"
                )
            project = clone_project(source_project)
        else:
            if source_project is not None:
                raise ValueError(
                    "from_scratch sessions cannot receive a source project")
            project = self.engine.generate(
                config=brief.generation_config,
                cancel_event=cancel_event,
            )
        _cancelled(cancel_event, "initialisation")
        if not isinstance(project, ReawarpProject):
            raise TypeError("performance backend must create a ReawarpProject")
        if project is source_project:
            raise RuntimeError(
                "performance backend returned the read-only source project")
        if project.sample_rate <= 0 or project.frame_count <= 0:
            raise ValueError("performance backend produced an empty project")
        return project

    def build_snapshot(
        self,
        project: ReawarpProject,
        brief: PerformanceBrief,
        state: PerformanceState,
    ) -> PerformanceSnapshot:
        score = project.to_score()
        if state.section_memory is not None:
            memory = SectionMemory.from_dict(state.section_memory)
        else:
            try:
                memory = section_memory_from_score(score)
            except (TypeError, ValueError, KeyError):
                memory = SectionMemory()
        if not memory.states:
            try:
                memory = section_memory_from_score(score)
            except (TypeError, ValueError, KeyError):
                pass

        phrase_ids: tuple[str, ...] = ()
        phrase_summaries: list[dict[str, Any]] = []
        if isinstance(score.metadata.get("m28_phrase_plan"), dict):
            try:
                from reawarp.composition.phrases import PhrasePlan

                phrase_plan = PhrasePlan.from_score(score)
                event_by_id = {item.event_id: item for item in score.events}
                phrase_ids = tuple(
                    item.phrase_id for item in phrase_plan.phrases)
                for phrase in phrase_plan.phrases:
                    phrase_events = tuple(
                        event_by_id[event_id]
                        for event_id in phrase.event_ids
                        if event_id in event_by_id
                    )
                    roles = sorted({
                        str(event.voice_id) for event in phrase_events
                    }) or sorted(str(role) for role in phrase.roles)
                    phrase_summaries.append({
                        "phrase_id": phrase.phrase_id,
                        "start_beats": str(phrase.start_beats),
                        "end_beats": str(phrase.end_beats),
                        "function": phrase.function,
                        "state": phrase.state,
                        "parent_section_id": phrase.parent_section_id,
                        "motif_ids": list(phrase.motif_ids),
                        "roles": roles,
                        "event_count": len(phrase_events),
                    })
            except (TypeError, ValueError, KeyError):
                phrase_ids = ()
                phrase_summaries = []

        section_ids = tuple(item.section_id for item in memory.states)
        motif_ids = tuple(
            sorted(
                {
                    motif_id
                    for section in memory.states
                    for motif_id in section.motif_ids
                }
            )
        )
        aliases = {
            "hats": "hat",
            "synthetic_break": "break",
            "noise_texture": "texture",
        }
        active_roles = tuple(
            sorted(
                {
                    aliases.get(str(name), str(name))
                    for name in project.stems
                    if aliases.get(str(name), str(name)) in brief.output_roles
                }
            )
        )
        sound_objects = project.metadata.get("sound_objects", {})
        if isinstance(sound_objects, Mapping):
            sound_object_ids = tuple(sorted(str(key) for key in sound_objects))
        elif isinstance(sound_objects, (list, tuple)):
            sound_object_ids = tuple(sorted(str(item)
                                     for item in sound_objects))
        else:
            sound_object_ids = ()

        tempo = float(score.tempo_map.bpm_at(state.position_beats))
        diagnostics = {
            "sample_rate": project.sample_rate,
            "frame_count": project.frame_count,
            "duration_seconds": project.duration,
            "tempo_bpm": tempo,
            "stem_names": sorted(project.stems),
            "engine_version": getattr(self.engine, "VERSION", "unknown"),
            "phrase_summaries": phrase_summaries,
        }
        return PerformanceSnapshot(
            performance_id=brief.performance_id,
            revision=state.revision,
            project_fingerprint=project_fingerprint(project),
            score_fingerprint=_score_fingerprint(project),
            position_beats=state.position_beats,
            current_section_id=state.current_section_id,
            current_phrase_id=state.current_phrase_id,
            available_operations=self.operation_registry.available_operations(),
            section_ids=section_ids,
            phrase_ids=phrase_ids,
            active_motif_ids=motif_ids,
            active_sound_object_ids=sound_object_ids,
            active_roles=active_roles,
            source_asset_hashes=brief.source_asset_hashes,
            section_memory=memory.to_dict(),
            diagnostics=diagnostics,
        )

    def execute_decision(
        self,
        project: ReawarpProject,
        decision: PerformanceDecision,
        brief: PerformanceBrief,
        state: PerformanceState,
        *,
        cancel_event: Any | None = None,
    ) -> PerformanceExecutionResult:
        return self.operation_registry.execute(
            project,
            decision,
            brief,
            state,
            cancel_event=cancel_event,
        )


@dataclass(frozen=True, slots=True)
class PerformanceResult:
    project: ReawarpProject
    state: PerformanceState
    record: PerformanceRecord
    checkpoint_path: Any | None = None
    checkpoint_error: str | None = None


class PerformanceRunner:
    """Bounded offline session orchestration with deterministic resume semantics."""

    VERSION = "1"

    def __init__(
        self,
        director: PerformanceDirector,
        backend: PerformanceExecutionBackend | None = None,
        *,
        checkpoint_store: Any | None = None,
        checkpoint_interval: int = 4,
        progress: Callable[[PerformanceState,
                            PerformanceDecision | None], None] | None = None,
    ) -> None:
        if not isinstance(director, PerformanceDirector):
            raise TypeError(
                "performance runner requires a PerformanceDirector")
        if isinstance(checkpoint_interval, bool) or not isinstance(
            checkpoint_interval, int
        ) or checkpoint_interval < 1:
            raise ValueError("checkpoint_interval must be a positive integer")
        if progress is not None and not callable(progress):
            raise TypeError("progress must be callable")
        self.director = director
        self.backend = backend or ReawarpPerformanceBackend()
        if checkpoint_store is None:
            from reawarp.core.performance_checkpoint import PerformanceCheckpointStore

            checkpoint_store = PerformanceCheckpointStore()
        self.checkpoint_store = checkpoint_store
        self.checkpoint_interval = checkpoint_interval
        self.progress = progress

    def run(
        self,
        brief: PerformanceBrief,
        *,
        source_project: ReawarpProject | None = None,
        checkpoint_path: str | None = None,
        cancel_event: Any | None = None,
        progress: Callable[[PerformanceState,
                            PerformanceDecision | None], None] | None = None,
    ) -> PerformanceResult:
        if not isinstance(brief, PerformanceBrief):
            raise TypeError("brief must be a PerformanceBrief")
        self._require_policy(brief)
        source_fingerprint = None
        source_snapshot = None
        if brief.source_mode == "from_material":
            if source_project is None:
                raise ValueError(
                    "source project is required for from_material sessions")
            source_fingerprint = project_fingerprint(source_project)
            if source_fingerprint != brief.source_project_fingerprint:
                raise ValueError(
                    "source project fingerprint does not match the performance brief"
                )
            source_snapshot = clone_project(source_project, readonly=True)
            if project_fingerprint(source_project) != source_fingerprint:
                raise RuntimeError(
                    "source project changed while creating its snapshot")
        elif source_project is not None:
            raise ValueError(
                "from_scratch sessions cannot receive a source project")

        _cancelled(cancel_event, "start")
        project = self.backend.create_initial_project(
            brief,
            source_snapshot,
            cancel_event=cancel_event,
        )
        if source_snapshot is not None and project is source_snapshot:
            raise RuntimeError(
                "performance backend returned the read-only source snapshot")
        if source_project is not None and project_fingerprint(source_project) != source_fingerprint:
            raise RuntimeError(
                "performance backend mutated the original source project")

        from reawarp.composition.section_memory import SectionMemory

        state = PerformanceState(
            performance_id=brief.performance_id,
            status="generating",
            locked_roles=brief.locked_roles,
            pinned_motif_ids=brief.pinned_motif_ids,
            frozen_phrase_ids=brief.frozen_phrase_ids,
            section_memory=SectionMemory().to_dict(),
            source_project_fingerprint=source_fingerprint,
            project_fingerprint=project_fingerprint(project),
            budget_consumption={"decisions": 0,
                                "sections": 0, "sections_seen": []},
        )
        return self._drive(
            project,
            brief,
            state,
            decisions=(),
            source_project=source_project,
            source_fingerprint=source_fingerprint,
            checkpoint_path=checkpoint_path,
            cancel_event=cancel_event,
            progress=progress,
        )

    def resume(
        self,
        checkpoint_path: str,
        *,
        cancel_event: Any | None = None,
        progress: Callable[[PerformanceState,
                            PerformanceDecision | None], None] | None = None,
    ) -> PerformanceResult:
        project, state, record = self.checkpoint_store.load(checkpoint_path)
        brief = record.brief
        self._require_policy(brief)
        if state.status == "completed":
            return PerformanceResult(
                project=project,
                state=state,
                record=record,
                checkpoint_path=checkpoint_path,
            )
        if state.status not in {"checkpointed", "cancelled", "failed", "generating"}:
            raise ValueError(
                f"performance checkpoint cannot resume from state {state.status!r}"
            )
        state = replace(state, status="generating", stop_reason="")
        return self._drive(
            project,
            brief,
            state,
            decisions=record.decisions,
            source_project=None,
            source_fingerprint=record.source_project_fingerprint,
            checkpoint_path=checkpoint_path,
            cancel_event=cancel_event,
            progress=progress,
        )

    def _require_policy(self, brief: PerformanceBrief) -> None:
        if brief.profile not in self.director.available_profiles:
            raise PerformancePolicyUnavailableError(
                f"performance policy provider unavailable for profile {brief.profile!r}"
            )

    def _record(
        self,
        brief: PerformanceBrief,
        state: PerformanceState,
        decisions: tuple[PerformanceDecision, ...],
        project: ReawarpProject,
        source_fingerprint: str | None,
        *,
        diagnostics: Mapping[str, Any] | None = None,
    ) -> PerformanceRecord:
        return PerformanceRecord(
            performance_id=brief.performance_id,
            brief=brief,
            state=state,
            decisions=decisions,
            source_project_fingerprint=source_fingerprint,
            output_project_fingerprint=project_fingerprint(project),
            source_asset_hashes=brief.source_asset_hashes,
            engine_versions={
                "reawarp": "0.12.0",
                "performance_runner": self.VERSION,
                "performance_backend": str(
                    getattr(self.backend, "VERSION", "external")
                ),
            },
            diagnostics=dict(diagnostics or {}),
            stop_reason=state.stop_reason,
        )

    def _save_checkpoint(
        self,
        project: ReawarpProject,
        brief: PerformanceBrief,
        state: PerformanceState,
        decisions: tuple[PerformanceDecision, ...],
        source_fingerprint: str | None,
        checkpoint_path: str | None,
    ):
        if checkpoint_path is None:
            return None
        record = self._record(
            brief,
            state,
            decisions,
            project,
            source_fingerprint,
        )
        return self.checkpoint_store.save(
            project,
            state,
            record,
            checkpoint_path,
            cancel_event=None,
        )

    def _drive(
        self,
        project: ReawarpProject,
        brief: PerformanceBrief,
        state: PerformanceState,
        *,
        decisions: tuple[PerformanceDecision, ...],
        source_project: ReawarpProject | None,
        source_fingerprint: str | None,
        checkpoint_path: str | None,
        cancel_event: Any | None,
        progress: Callable[[PerformanceState, PerformanceDecision | None], None] | None,
    ) -> PerformanceResult:
        started = perf_counter()
        committed_project = project
        committed_state = state
        committed_decisions = tuple(decisions)
        latest_checkpoint = None
        checkpoint_error: str | None = None
        notify = progress or self.progress

        def finish(status: str, reason: str) -> PerformanceResult:
            nonlocal committed_state, latest_checkpoint, checkpoint_error
            committed_state = replace(
                committed_state,
                status=status,
                stop_reason=reason,
                project_fingerprint=project_fingerprint(committed_project),
                budget_consumption={
                    **dict(committed_state.budget_consumption),
                    "decisions": committed_state.decision_index,
                    "wall_seconds": round(perf_counter() - started, 6),
                },
            )
            elapsed = round(perf_counter() - started, 6)

            def make_record() -> PerformanceRecord:
                diagnostics = {"elapsed_wall_seconds": elapsed}
                if checkpoint_error is not None:
                    diagnostics["checkpoint_error"] = checkpoint_error
                return self._record(
                    brief,
                    committed_state,
                    committed_decisions,
                    committed_project,
                    source_fingerprint,
                    diagnostics=diagnostics,
                )

            # A checkpoint is a recovery aid, not the render itself. If its
            # storage fails, retain the completed in-memory project and stop
            # trying to write to the same full/unavailable volume.
            record = make_record()
            if checkpoint_path is not None and checkpoint_error is None:
                try:
                    latest_checkpoint = self.checkpoint_store.save(
                        committed_project,
                        committed_state,
                        record,
                        checkpoint_path,
                        cancel_event=None,
                    )
                except Exception as exc:
                    checkpoint_error = f"{type(exc).__name__}: {exc}"
                    record = make_record()

            return PerformanceResult(
                project=committed_project,
                state=committed_state,
                record=record,
                checkpoint_path=latest_checkpoint,
                checkpoint_error=checkpoint_error,
            )

        try:
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    return finish("cancelled", "cancel_requested")
                elapsed = perf_counter() - started
                if elapsed >= brief.max_wall_seconds:
                    return finish("completed", "wall_budget_reached")
                if committed_state.decision_index >= brief.max_decisions:
                    return finish("completed", "decision_budget_reached")
                if self._duration_reached(
                    committed_project, brief, committed_state.position_beats
                ):
                    return finish("completed", "duration_reached")
                sections_seen = tuple(
                    committed_state.budget_consumption.get("sections_seen", ())
                )
                if len(sections_seen) >= brief.max_sections:
                    return finish("completed", "section_budget_reached")

                snapshot = self.backend.build_snapshot(
                    committed_project, brief, committed_state
                )
                if snapshot.performance_id != brief.performance_id:
                    raise ValueError(
                        "backend snapshot belongs to a different performance")
                if snapshot.revision != committed_state.revision:
                    raise ValueError(
                        "backend snapshot revision does not match committed state")
                current_fingerprint = project_fingerprint(committed_project)
                if snapshot.project_fingerprint != current_fingerprint:
                    raise ValueError(
                        "backend snapshot project fingerprint is stale")
                if (
                    committed_state.project_fingerprint is not None
                    and committed_state.project_fingerprint != current_fingerprint
                ):
                    raise ValueError(
                        "committed project fingerprint does not match state")

                decision = self.director.next_decision(
                    brief, committed_state, snapshot
                )
                if decision is None:
                    return finish("completed", "policy_complete")

                _cancelled(cancel_event, "decision execution")
                execution = self.backend.execute_decision(
                    committed_project,
                    decision,
                    brief,
                    committed_state,
                    cancel_event=cancel_event,
                )
                _cancelled(cancel_event, "decision commit")
                if not isinstance(execution, PerformanceExecutionResult):
                    raise TypeError(
                        "performance backend must return PerformanceExecutionResult"
                    )
                candidate_project = execution.project
                candidate_fingerprint = project_fingerprint(candidate_project)
                applied_parameters = dict(decision.parameters)
                operation_diagnostics = dict(execution.diagnostics or {})
                for source_key, record_key in (
                    ("quality_metrics", "selected_quality_metrics"),
                    ("quality_weights", "selected_quality_weights"),
                    ("ranked_candidate_ids", "ranked_candidate_ids"),
                    ("transformation", "selected_transformation"),
                ):
                    value = operation_diagnostics.get(source_key)
                    if value is not None:
                        applied_parameters[record_key] = value
                applied = replace(
                    decision,
                    outcome="applied",
                    parameters=applied_parameters,
                    candidate_ids=(
                        execution.candidate_ids or decision.candidate_ids
                    ),
                    selected_candidate_id=(
                        execution.selected_candidate_id
                        or decision.selected_candidate_id
                    ),
                )
                next_decisions = committed_decisions + (applied,)
                if len(next_decisions) != committed_state.decision_index + 1:
                    raise RuntimeError(
                        "performance decision history lost commit ordering")

                previous_section = committed_state.current_section_id
                new_section = (
                    execution.current_section_id
                    if execution.current_section_id is not None
                    else previous_section
                )
                budget = dict(committed_state.budget_consumption)
                seen_sections = list(budget.get("sections_seen", ()))
                if new_section is not None and new_section not in seen_sections:
                    seen_sections.append(new_section)
                budget.update(
                    {
                        "decisions": committed_state.decision_index + 1,
                        "sections": len(seen_sections),
                        "sections_seen": seen_sections,
                    }
                )
                seed_counters = dict(committed_state.seed_counters)
                seed_counters[decision.seed_stream] = (
                    int(seed_counters.get(decision.seed_stream, 0)) + 1
                )
                operation_diagnostics = dict(execution.diagnostics or {})
                operation_record = {
                    "action_id": applied.action_id,
                    "decision_index": applied.decision_index,
                    "operation": applied.operation,
                    "operation_version": applied.operation_version,
                    "target_kind": applied.target_kind,
                    "target_id": applied.target_id,
                    "candidate_ids": list(applied.candidate_ids),
                    "selected_candidate_id": applied.selected_candidate_id,
                    "quality_metrics": operation_diagnostics.get(
                        "quality_metrics", {}
                    ),
                    "quality_weights": operation_diagnostics.get(
                        "quality_weights", {}
                    ),
                }
                recent_operations = (
                    committed_state.recent_operations + (operation_record,)
                )[-12:]
                next_state = replace(
                    committed_state,
                    revision=committed_state.revision + 1,
                    status="generating",
                    current_section_id=new_section,
                    current_phrase_id=(
                        execution.current_phrase_id
                        if execution.current_phrase_id is not None
                        else committed_state.current_phrase_id
                    ),
                    position_beats=(
                        execution.position_beats
                        if execution.position_beats is not None
                        else committed_state.position_beats
                    ),
                    macro_state=(
                        execution.macro_state
                        if execution.macro_state is not None
                        else committed_state.macro_state
                    ),
                    active_motif_ids=(
                        execution.active_motif_ids
                        if execution.active_motif_ids is not None
                        else committed_state.active_motif_ids
                    ),
                    active_sound_object_ids=(
                        execution.active_sound_object_ids
                        if execution.active_sound_object_ids is not None
                        else committed_state.active_sound_object_ids
                    ),
                    section_memory=(
                        execution.section_memory
                        if execution.section_memory is not None
                        else committed_state.section_memory
                    ),
                    decision_index=committed_state.decision_index + 1,
                    decision_ids=committed_state.decision_ids +
                    (applied.action_id,),
                    recent_operations=recent_operations,
                    seed_counters=seed_counters,
                    project_fingerprint=candidate_fingerprint,
                    budget_consumption=budget,
                    stop_reason="",
                )

                # Commit only after the operation has returned a detached,
                # validated project and cancellation has been checked.
                committed_project = candidate_project
                committed_state = next_state
                committed_decisions = next_decisions
                if notify is not None:
                    notify(committed_state, applied)

                section_boundary = (
                    committed_state.current_section_id != previous_section
                )
                if (
                    checkpoint_path is not None
                    and (
                        committed_state.decision_index % self.checkpoint_interval == 0
                        or section_boundary
                    )
                ):
                    checkpoint_state = replace(
                        committed_state, status="checkpointed"
                    )
                    if checkpoint_error is None:
                        try:
                            latest_checkpoint = self._save_checkpoint(
                                committed_project,
                                brief,
                                checkpoint_state,
                                committed_decisions,
                                source_fingerprint,
                                checkpoint_path,
                            )
                        except Exception as exc:
                            # Preserve the last committed project and continue
                            # offline. The UI receives this warning with the
                            # eventual result; no repeated writes are attempted.
                            checkpoint_error = f"{type(exc).__name__}: {exc}"
                    committed_state = replace(
                        checkpoint_state, status="generating"
                    )
                # Loop boundaries are cancellation-safe: the previous
                # committed project/state remain intact until the next action.
        except Exception as exc:
            if cancel_event is not None and cancel_event.is_set():
                return finish("cancelled", "cancel_requested")
            try:
                failed = finish("failed", f"{type(exc).__name__}: {exc}")
            except Exception:
                # Preserve the operation failure rather than obscuring it with
                # a secondary checkpoint I/O error.
                raise exc
            del failed
            raise

    @staticmethod
    def _duration_reached(
        project: ReawarpProject,
        brief: PerformanceBrief,
        position_beats: Fraction,
    ) -> bool:
        if position_beats <= 0:
            return False
        try:
            seconds = float(project.to_score().beat_to_seconds(position_beats))
        except (AttributeError, TypeError, ValueError, ZeroDivisionError):
            return False
        return math.isfinite(seconds) and seconds >= brief.duration_seconds
