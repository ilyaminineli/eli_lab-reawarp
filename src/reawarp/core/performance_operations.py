"""Production operation that develops one M28 phrase and rerenders its Score."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

from reawarp.composition.performance_quality import (
    QUALITY_METRICS,
    evaluate_phrase_events,
    rank_phrase_candidates,
)
from reawarp.composition.phrases import (
    PhrasePlan,
    build_phrase_candidate_batch,
    freeze_phrase_candidate,
)
from reawarp.core.project import ReawarpProject


_SCORE_STEM_ALIASES = {
    "hat": "hats",
    "break": "synthetic_break",
}
_SPECIALIST_STEMS = {"ambience", "noise_texture"}
_EXECUTABLE_M28_OPERATIONS = {
    "no_change",
    "transposition",
    "inversion",
    "retrograde",
    "augmentation",
    "diminution",
    "fragmentation",
    "extension",
    "truncation",
    "displacement",
}


def _cancel(cancel_event: Any | None, stage: str) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise RuntimeError(f"phrase development cancelled during {stage}")


def _channels_like(audio: np.ndarray, reference: np.ndarray) -> np.ndarray:
    result = np.asarray(audio, dtype=np.float32)
    reference = np.asarray(reference)
    if result.ndim == 1:
        result = result[:, None]
    if result.ndim != 2 or result.shape[1] not in (1, 2):
        raise ValueError("Score renderer must return mono or stereo audio")
    target_channels = 1 if reference.ndim == 1 else int(reference.shape[1])
    if target_channels not in (1, 2):
        raise ValueError("project stem must be mono or stereo")
    if result.shape[1] != target_channels:
        if target_channels == 1:
            result = np.mean(result, axis=1, keepdims=True, dtype=np.float32)
        else:
            result = np.repeat(result, 2, axis=1)
    if reference.ndim == 1:
        result = result[:, 0]
    return np.ascontiguousarray(result, dtype=np.float32)


class PhraseDevelopmentOperation:
    """Apply a selected, auditable M28 phrase candidate to a detached project."""

    operation_id = "develop_phrase"
    operation_version = "1"

    def __init__(self, engine: Any | None = None) -> None:
        if engine is None:
            from reawarp.core.engine import ReawarpEngine
            engine = ReawarpEngine()
        self.engine = engine

    def apply(
        self,
        project: ReawarpProject,
        decision: Any,
        brief: Any,
        state: Any,
        cancel_event: Any | None = None,
    ):
        from reawarp.core.performance_runner import PerformanceExecutionResult

        if not isinstance(project, ReawarpProject):
            raise TypeError("phrase development requires a ReawarpProject")
        if decision.target_kind != "phrase" or not decision.target_id:
            raise ValueError("develop_phrase requires a phrase target")
        _cancel(cancel_event, "start")

        source_score = project.to_score()
        phrase_plan = PhrasePlan.from_score(source_score)
        phrase = next(
            (item for item in phrase_plan.phrases
             if item.phrase_id == decision.target_id),
            None,
        )
        if phrase is None:
            raise ValueError(f"unknown phrase ID: {decision.target_id}")
        if phrase.phrase_id in set(brief.frozen_phrase_ids) | set(state.frozen_phrase_ids):
            raise ValueError(
                f"cannot develop frozen phrase {phrase.phrase_id!r}")

        parameters = decision.parameters
        try:
            count = int(parameters.get("candidate_count", 4))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("candidate_count must be an integer") from exc
        if isinstance(parameters.get("candidate_count", 4), bool) or not 1 <= count <= 16:
            raise ValueError("candidate_count must be between 1 and 16")
        operations = tuple(str(item)
                           for item in parameters.get("operations", ()))
        if not operations or set(operations) - _EXECUTABLE_M28_OPERATIONS:
            unsupported = sorted(set(operations) - _EXECUTABLE_M28_OPERATIONS)
            raise ValueError(
                "phrase operation contains unsupported M28 transformations"
                + (": " + ", ".join(unsupported) if unsupported else "")
            )
        raw_weights = parameters.get("quality_weights")
        if not isinstance(raw_weights, Mapping):
            raise ValueError("quality_weights must be an object")
        weights = {key: float(raw_weights[key]) for key in QUALITY_METRICS}
        target_density = float(parameters.get("target_density", brief.density))

        candidate_batch = build_phrase_candidate_batch(
            source_score,
            phrase.phrase_id,
            count=count,
            root_seed=decision.seed,
            development_policy="one_principal_change",
            operations=operations,
        )
        _cancel(cancel_event, "candidate generation")

        source_ids = set(phrase.event_ids)
        source_events = tuple(
            event for event in source_score.events if event.event_id in source_ids
        )
        evaluations: dict[str, dict[str, float]] = {}
        candidates_by_id = {
            item.candidate_id: item for item in candidate_batch.candidates
        }
        for candidate in candidate_batch.candidates:
            _cancel(cancel_event, "candidate evaluation")
            target_ids = set(candidate.target_event_ids)
            target_events = tuple(
                event for event in candidate.candidate_score.events
                if event.event_id in target_ids
            )
            evaluations[candidate.candidate_id] = evaluate_phrase_events(
                source_events,
                target_events,
                phrase_duration_beats=phrase.duration_beats,
                target_density=target_density,
            )

        ranking = rank_phrase_candidates(evaluations, weights)
        selected_id = ranking[0]
        selected = candidates_by_id[selected_id]
        metrics = evaluations[selected_id]
        _cancel(cancel_event, "candidate selection")

        frozen_score, freeze_record = freeze_phrase_candidate(
            source_score,
            selected,
            selection_note=(
                f"Autonomous {brief.profile} selection; "
                + ", ".join(f"{key}={metrics[key]:.3f}" for key in QUALITY_METRICS)
            ),
        )
        _cancel(cancel_event, "phrase freeze")

        rendered = self.engine.render_score(
            frozen_score,
            config=project.config,
            frame_count=project.frame_count,
            cancel_event=cancel_event,
        )
        _cancel(cancel_event, "Score render")
        rendered_stems = rendered.stems
        score_voices = {
            str(event.voice_id)
            for event in source_score.events
            if event.kind not in {"marker", "control"}
        }
        score_voices.update(
            str(event.voice_id)
            for event in frozen_score.events
            if event.kind not in {"marker", "control"}
        )
        output_stems = dict(project.stems)
        replaced_stems: list[str] = []
        preserved_specialist_stems: list[str] = []
        frame_count = project.frame_count

        for voice_id in sorted(score_voices):
            stem_name = _SCORE_STEM_ALIASES.get(voice_id, voice_id)
            if stem_name in _SPECIALIST_STEMS:
                preserved_specialist_stems.append(stem_name)
                continue
            source_audio = project.stems.get(stem_name)
            if source_audio is None:
                source_audio = next(iter(project.stems.values()), None)
            if source_audio is None:
                raise ValueError(
                    "project must contain at least one aligned stem")
            if stem_name in rendered_stems:
                audio = _channels_like(rendered_stems[stem_name], source_audio)
            elif voice_id in rendered_stems:
                audio = _channels_like(rendered_stems[voice_id], source_audio)
            else:
                audio = np.zeros_like(source_audio, dtype=np.float32)
            if len(audio) != frame_count or not np.isfinite(audio).all():
                raise ValueError(
                    f"rerendered Score stem {stem_name!r} is invalid or misaligned")
            output_stems[stem_name] = np.ascontiguousarray(
                audio, dtype=np.float32)
            replaced_stems.append(stem_name)

        from reawarp.core.score_generation import score_to_legacy_project_events

        legacy_events = score_to_legacy_project_events(frozen_score)
        metadata = dict(project.metadata)
        development_record = {
            "operation": self.operation_id,
            "operation_version": self.operation_version,
            "phrase_id": phrase.phrase_id,
            "candidate_batch_id": candidate_batch.batch_id,
            "candidate_ids": [item.candidate_id for item in candidate_batch.candidates],
            "selected_candidate_id": selected_id,
            "transformation": freeze_record["transformation"],
            "quality_metrics": dict(metrics),
            "quality_weights": weights,
            "ranked_candidate_ids": list(ranking),
            "source_score_fingerprint": candidate_batch.base_score_fingerprint,
            "frozen_score_fingerprint": freeze_record["frozen_score_fingerprint"],
        }
        metadata["performance_last_development"] = development_record
        metadata["event_count"] = len(legacy_events)
        metadata["render_stems"] = list(output_stems)
        metadata["performance_development_history"] = (
            list(metadata.get("performance_development_history", ()))
            + [development_record]
        )[-64:]

        output_project = ReawarpProject(
            config=project.config,
            sample_rate=project.sample_rate,
            stems=output_stems,
            events=legacy_events,
            metadata=metadata,
            score=frozen_score,
        )
        return PerformanceExecutionResult(
            project=output_project,
            position_beats=phrase.end_beats,
            current_section_id=phrase.parent_section_id,
            current_phrase_id=phrase.phrase_id,
            active_motif_ids=tuple(phrase.motif_ids),
            candidate_ids=tuple(
                item.candidate_id for item in candidate_batch.candidates),
            selected_candidate_id=selected_id,
            diagnostics={
                "quality_metrics": metrics,
                "quality_weights": weights,
                "ranked_candidate_ids": list(ranking),
                "transformation": freeze_record["transformation"],
                "replaced_score_stems": sorted(set(replaced_stems)),
                "preserved_specialist_stems": sorted(set(preserved_specialist_stems)),
            },
        )


def register_builtin_performance_operations(
    registry: Any,
    *,
    engine: Any | None = None,
) -> tuple[str, ...]:
    from reawarp.core.performance_runner import PerformanceOperationRegistry

    if not isinstance(registry, PerformanceOperationRegistry):
        raise TypeError("registry must be a PerformanceOperationRegistry")
    registry.register(PhraseDevelopmentOperation(engine=engine))
    return registry.available_operations()


__all__ = [
    "PhraseDevelopmentOperation",
    "register_builtin_performance_operations",
]
