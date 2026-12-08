"""End-to-end M45 autonomous phrase development runtime test."""

from fractions import Fraction

import numpy as np

from reawarp.composition.performance import PerformanceBrief
from reawarp.composition.performance_director import PerformanceDirector
from reawarp.composition.performance_policies import register_builtin_performance_policies
from reawarp.composition.performance_providers import PerformancePolicyRegistry
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.config import GenerationConfig
from reawarp.core.engine import ReawarpEngine
from reawarp.core.performance_operations import register_builtin_performance_operations
from reawarp.core.performance_runner import (
    PerformanceOperationRegistry,
    PerformanceRunner,
    ReawarpPerformanceBackend,
)
from reawarp.core.project import ReawarpProject
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.variations import project_fingerprint


def _two_phrase_project():
    config = GenerationConfig(duration=5.0, bpm=120.0,
                              sample_rate=22_050, seed=417)
    events = (
        MusicalEvent(
            event_id="p1-note-1", voice_id="melody",
            onset_beats=Fraction(0), duration_beats=Fraction(1, 2),
            kind="note", pitch=60, velocity=0.8,
        ),
        MusicalEvent(
            event_id="p1-note-2", voice_id="melody",
            onset_beats=Fraction(1), duration_beats=Fraction(1, 2),
            kind="note", pitch=64, velocity=0.8,
        ),
        MusicalEvent(
            event_id="p2-note-1", voice_id="melody",
            onset_beats=Fraction(2), duration_beats=Fraction(1, 2),
            kind="note", pitch=62, velocity=0.8,
        ),
        MusicalEvent(
            event_id="p2-note-2", voice_id="melody",
            onset_beats=Fraction(3), duration_beats=Fraction(1, 2),
            kind="note", pitch=67, velocity=0.8,
        ),
    )
    phrases = (
        PhraseSpan(
            phrase_id="phrase-one", start_beats=Fraction(0), end_beats=Fraction(2),
            function="presentation", event_ids=("p1-note-1", "p1-note-2"),
            roles=("melody",), parent_section_id="section-one",
        ),
        PhraseSpan(
            phrase_id="phrase-two", start_beats=Fraction(2), end_beats=Fraction(4),
            function="continuation", event_ids=("p2-note-1", "p2-note-2"),
            roles=("melody",), parent_section_id="section-one",
        ),
    )
    metadata = {
        "sample_rate": config.sample_rate,
        "frame_count": config.frame_count,
        "duration_seconds": config.duration,
        "render_stems": ["melody"],
        "synth_palette": config.synth_palette,
        "m28_phrase_plan": PhrasePlan(phrases=phrases).to_dict(),
    }
    score = Score(title="Autonomous two-phrase test",
                  events=events, metadata=metadata)
    project = ReawarpProject(
        config=config,
        sample_rate=config.sample_rate,
        stems={
            "melody": np.zeros((config.frame_count, 2), dtype=np.float32),
            "ambience": np.full((config.frame_count, 2), 0.03, dtype=np.float32),
        },
        events=[],
        metadata=dict(metadata),
        score=score,
    )
    return project


def test_builtin_performance_runner_develops_complete_detached_two_phrase_track():
    source = _two_phrase_project()
    source_fingerprint = project_fingerprint(source)
    source_ambience = source.stems["ambience"].copy()

    policies = PerformancePolicyRegistry()
    register_builtin_performance_policies(policies)
    operations = PerformanceOperationRegistry()
    engine = ReawarpEngine()
    register_builtin_performance_operations(operations, engine=engine)
    backend = ReawarpPerformanceBackend(
        operation_registry=operations,
        engine=engine,
    )
    runner = PerformanceRunner(PerformanceDirector(policies), backend)

    brief = PerformanceBrief(
        performance_id="autonomous-two-phrase",
        title="Autonomous two-phrase track",
        profile="ORGANIC",
        seed=417,
        base_config=source.config.to_dict(),
        duration_seconds=5.0,
        source_mode="from_material",
        source_project_fingerprint=source_fingerprint,
        output_roles=("melody",),
        max_decisions=8,
    )
    result = runner.run(brief, source_project=source)

    assert result.state.status == "completed"
    assert result.state.decision_index == 2
    assert len(result.record.decisions) == 2
    assert [item.target_id for item in result.record.decisions] == [
        "phrase-one", "phrase-two",
    ]
    assert all(item.outcome == "applied" for item in result.record.decisions)
    assert all(
        item.selected_candidate_id in item.candidate_ids for item in result.record.decisions)
    assert all(
        "selected_quality_metrics" in item.parameters for item in result.record.decisions)
    score = result.project.to_score()
    assert set(score.metadata["m28_phrase_freezes"]) == {
        "phrase-one", "phrase-two"}
    assert result.project.stems["melody"].shape == source.stems["melody"].shape
    assert np.isfinite(result.project.stems["melody"]).all()
    assert np.any(result.project.stems["melody"])
    assert np.array_equal(result.project.stems["ambience"], source_ambience)
    assert project_fingerprint(source) == source_fingerprint
