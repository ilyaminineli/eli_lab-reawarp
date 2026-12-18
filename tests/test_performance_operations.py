from dataclasses import replace
from fractions import Fraction
import numpy as np

from reawarp.composition.performance import (
    PerformanceBrief, PerformanceDecision, PerformanceState,
)
from reawarp.composition.performance_quality import QUALITY_METRICS
from reawarp.core.engine import ReawarpEngine
from reawarp.core.performance_operations import PhraseDevelopmentOperation
from reawarp.core.project import ReawarpProject
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.config import GenerationConfig
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score


def _project(config, events, phrase):
    plan = PhrasePlan(phrases=(phrase,), motif_families=())
    metadata = {
        "sample_rate": config.sample_rate,
        "frame_count": config.frame_count,
        "duration_seconds": config.duration,
        "render_stems": ["melody"],
        "m28_phrase_plan": plan.to_dict(),
    }
    score = Score(title="Performance phrase fixture",
                  events=events, metadata=metadata)
    stems = {
        "melody": np.zeros((config.frame_count, 2), dtype=np.float32),
        "ambience": np.full((config.frame_count, 2), 0.125, dtype=np.float32),
    }
    return ReawarpProject(
        config=config, sample_rate=config.sample_rate, stems=stems,
        events=[], metadata=dict(metadata), score=score,
    )


def _decision(project, phrase_id, operation="transposition"):
    import hashlib
    import json
    payload = json.dumps(
        project.to_score().to_dict(), sort_keys=True, default=str,
        ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")
    fingerprint = hashlib.sha256(payload).hexdigest()
    return PerformanceDecision(
        performance_id="operation-test",
        action_id="action-phrase-01",
        decision_index=1,
        target_kind="phrase",
        target_id=phrase_id,
        operation="develop_phrase",
        operation_version="1",
        reason="Develop the phrase using a bounded transformation.",
        source_revision=0,
        source_fingerprint=fingerprint,
        parameters={
            "candidate_count": 1,
            "operations": [operation],
            "quality_weights": {
                "identity_retention": 0.2, "novelty": 0.3,
                "rhythmic_variety": 0.2, "density_fit": 0.1,
                "anchor_continuity": 0.2,
            },
            "target_density": 0.5,
        },
        seed_stream="performance/test/phrase-01/develop",
        seed=417,
        changed_dimensions=("rhythm",),
        preserved_dimensions=("source_project",),
    )


def test_phrase_operation_freezes_candidate_renders_audio_and_preserves_other_stems():
    config = GenerationConfig(duration=5.0, sample_rate=22_050, seed=417)
    events = (
        MusicalEvent(
            event_id="note-1", voice_id="melody", onset_beats=Fraction(0),
            duration_beats=Fraction(1, 2), kind="note", pitch=60, velocity=0.8,
        ),
        MusicalEvent(
            event_id="note-2", voice_id="melody", onset_beats=Fraction(1),
            duration_beats=Fraction(1, 2), kind="note", pitch=64, velocity=0.8,
        ),
        MusicalEvent(
            event_id="note-3", voice_id="melody", onset_beats=Fraction(3),
            duration_beats=Fraction(1, 2), kind="note", pitch=67, velocity=0.8,
        ),
    )
    phrase = PhraseSpan(
        phrase_id="phrase-1", start_beats=Fraction(0), end_beats=Fraction(4),
        function="presentation", event_ids=tuple(item.event_id for item in events),
        motif_ids=(), roles=("melody",),
        parent_section_id="section-1",
    )
    source = _project(config, events, phrase)
    source_score = source.to_score().to_dict()
    source_audio = source.stems["melody"].copy()
    operation = PhraseDevelopmentOperation(engine=ReawarpEngine())

    result = operation.apply(
        source, _decision(source, phrase.phrase_id), PerformanceBrief(
            performance_id="operation-test", title="Operation test",
            profile="ORGANIC", seed=417,
            base_config=config.to_dict(), duration_seconds=5.0,
        ), PerformanceState(
            performance_id="operation-test", status="generating",
        ),
    )

    assert result.project is not source
    assert result.position_beats == Fraction(4)
    assert result.current_phrase_id == "phrase-1"
    assert result.candidate_ids
    assert result.selected_candidate_id in result.candidate_ids
    assert set(result.diagnostics["quality_metrics"]) == set(QUALITY_METRICS)
    assert "phrase-1" in result.project.to_score(
    ).metadata["m28_phrase_freezes"]
    assert result.project.stems["melody"].shape == source.stems["melody"].shape
    assert np.isfinite(result.project.stems["melody"]).all()
    assert np.any(result.project.stems["melody"])
    assert np.array_equal(
        result.project.stems["ambience"], source.stems["ambience"])
    assert np.array_equal(source.stems["melody"], source_audio)
    assert source.to_score().to_dict() == source_score


def test_phrase_operation_replaces_stale_audio_with_silence_when_a_voice_is_removed():
    config = GenerationConfig(duration=5.0, sample_rate=22_050, seed=417)
    event = MusicalEvent(
        event_id="late-note", voice_id="melody", onset_beats=Fraction(3),
        duration_beats=Fraction(1, 4), kind="note", pitch=64, velocity=0.8,
    )
    phrase = PhraseSpan(
        phrase_id="phrase-1", start_beats=Fraction(0), end_beats=Fraction(4),
        function="presentation", event_ids=(event.event_id,), roles=("melody",),
    )
    source = _project(config, (event,), phrase)
    source.stems["melody"][:] = 0.1
    brief = PerformanceBrief(
        performance_id="operation-test", title="Operation test",
        profile="FRACTURED", seed=417, base_config=config.to_dict(),
        duration_seconds=5.0,
    )
    decision = _decision(source, "phrase-1", operation="truncation")
    result = PhraseDevelopmentOperation(engine=ReawarpEngine()).apply(
        source, decision, brief,
        PerformanceState(performance_id="operation-test", status="generating"),
    )

    assert not np.any(result.project.stems["melody"])
    assert np.any(source.stems["melody"])


def test_phrase_development_displacement_handles_a_sustained_percussion_event_at_phrase_edge():
    config = GenerationConfig(duration=5.0, sample_rate=22_050, seed=417)
    event = MusicalEvent(
        event_id="perc-0000012",
        voice_id="melody",
        onset_beats=Fraction(5, 2),
        duration_beats=Fraction(3, 2),
        kind="note",
        pitch=60,
        velocity=0.8,
    )
    phrase = PhraseSpan(
        phrase_id="phrase-1",
        start_beats=Fraction(0),
        end_beats=Fraction(4),
        function="presentation",
        event_ids=(event.event_id,),
        motif_ids=(),
        roles=("melody",),
        parent_section_id="section-1",
    )
    source = _project(config, (event,), phrase)
    source_score = source.to_score().to_dict()

    result = PhraseDevelopmentOperation(engine=ReawarpEngine()).apply(
        source,
        _decision(source, phrase.phrase_id, operation="displacement"),
        PerformanceBrief(
            performance_id="operation-test",
            title="Displacement boundary test",
            profile="ORGANIC",
            seed=417,
            base_config=config.to_dict(),
            duration_seconds=5.0,
        ),
        PerformanceState(
            performance_id="operation-test",
            status="generating",
        ),
    )

    developed = {
        item.event_id: item for item in result.project.to_score().events
    }[event.event_id]
    assert developed.onset_beats >= phrase.start_beats
    assert developed.end_beats <= phrase.end_beats
    assert developed.duration_beats == event.duration_beats
    assert source.to_score().to_dict() == source_score
    amount = result.diagnostics["transformation"]["amount"]
    assert amount["boundary_policy"] == "clamp_onset_to_fit_event_duration"
    assert amount["event_durations_preserved"] is True
