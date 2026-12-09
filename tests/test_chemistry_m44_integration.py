"""Integration tests for chemistry M44 providers and existing candidate lifecycles."""

from dataclasses import dataclass, replace
from fractions import Fraction
from types import SimpleNamespace

import numpy as np
import pytest

from reawarp.composition.chemistry_adapters import (
    ChemistryBreakGenealogyProvider,
    ChemistryRuptureProvider,
    register_chemistry_m44_providers,
)
from reawarp.composition.phrases import (
    PhrasePlan,
    PhraseSpan,
    freeze_phrase_candidate,
)
from reawarp.composition.rhythm_evolution import (
    RhythmEvolutionRegistry,
    RhythmEvolutionService,
    RhythmMutationSpec,
)
from reawarp.core.performance_runner import PerformanceOperationRegistry
from reawarp.core.project import ReawarpProject
from reawarp.core.random_streams import derive_seed
from reawarp.m44_candidate_lifecycle import (
    rhythm_candidate_to_phrase_batch,
    break_candidate_to_variation_batch,
)
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.transforms.break_evolution import (
    BreakEvolutionRegistry,
    BreakEvolutionService,
    BreakMutationSpec,
)
from reawarp.variations import project_fingerprint


class _RuptureRecipe:
    recipe_id = "chem03-test-rupture"
    rationale = "An asymmetric burst followed by deliberate negative space."

    def to_dict(self):
        return {
            "format": "eli_lab_reawarp_rupture_recipe",
            "algorithm_id": "rhythmic_rupture_grammar",
            "algorithm_version": 1,
            "recipe_id": self.recipe_id,
            "profile": "shatter",
            "seed": 417,
            "start_beats": "0",
            "end_beats": "4",
            "source_fingerprint": "recipe-source-fingerprint",
            "protected_event_ids": ["lead-anchor"],
            "omitted_event_ids": [],
            "silence_windows": [{"start_beats": "2", "end_beats": "3"}],
            "expansions": [],
            "rationale": self.rationale,
            "max_generated_events": 32,
        }


class FakeRuptureResearchAPI:
    RUPTURE_ALGORITHM_ID = "rhythmic_rupture_grammar"
    RUPTURE_ALGORITHM_VERSION = 1

    def __init__(self):
        self.calls = []

    def compose_rhythmic_rupture(
        self,
        events,
        start_beats,
        end_beats,
        *,
        profile,
        seed,
        protected_event_ids=(),
        max_generated_events=32,
    ):
        self.calls.append({
            "events": tuple(events),
            "start": start_beats,
            "end": end_beats,
            "profile": profile,
            "seed": seed,
            "protected": tuple(protected_event_ids),
            "max_generated_events": max_generated_events,
        })
        by_id = {event.event_id: event for event in events}
        anchor = by_id["lead-anchor"]
        parent = by_id["lead-hit"]
        derived = replace(
            parent,
            event_id="chem-rupture-derived-01",
            onset_beats=Fraction(1, 8),
            duration_beats=Fraction(1, 8),
            velocity=0.62,
            source_id=parent.event_id,
            tags=tuple(dict.fromkeys((*parent.tags, "derived", "rupture"))),
        )
        result_events = tuple(sorted(
            (anchor, derived),
            key=lambda item: (item.onset_beats, item.voice_id, item.event_id),
        ))
        return SimpleNamespace(
            events=result_events,
            recipe=_RuptureRecipe(),
            preserved_event_ids=("lead-anchor",),
            omitted_event_ids=(),
            derived_event_ids=("chem-rupture-derived-01",),
            event_delta=0,
        )


@dataclass(frozen=True)
class FakeFragment:
    fragment_id: str
    source_start_frame: int
    source_end_frame: int


class FakeGenealogy:
    def __init__(self, audio, sample_rate):
        self.source_audio = np.asarray(audio, dtype=np.float32).copy()
        self.source_id = "break-source-fixture"
        self.source_fingerprint = "a" * 64
        self.sample_rate = sample_rate
        self.frame_count = len(audio)
        self.fragments = (
            FakeFragment("fragment-a", 0, len(audio) // 2),
            FakeFragment("fragment-b", len(audio) // 2, len(audio)),
        )
        self.leaf_fragments = self.fragments

    def manifest(self):
        return {
            "format": "eli_lab_reawarp_break_genealogy",
            "source_id": self.source_id,
            "source_fingerprint": self.source_fingerprint,
            "sample_rate": self.sample_rate,
            "frame_count": self.frame_count,
            "fragments": [
                {
                    "fragment_id": item.fragment_id,
                    "source_start_frame": item.source_start_frame,
                    "source_end_frame": item.source_end_frame,
                }
                for item in self.fragments
            ],
        }


class _BreakRecipe:
    recipe_id = "chem03-test-break-recipe"
    output_frames = 256

    def to_dict(self):
        return {
            "format": "eli_lab_reawarp_break_reassembly_recipe",
            "algorithm_id": "break_fragment_genealogy",
            "algorithm_version": 1,
            "recipe_id": self.recipe_id,
            "source_id": "break-source-fixture",
            "source_fingerprint": "a" * 64,
            "sample_rate": 8_000,
            "output_frames": self.output_frames,
            "mode": "reverse_call",
            "seed": 417,
            "placements": [],
            "intentional_gaps": [],
            "transitions": [],
            "rationale": "A reversed fragment answers the source call.",
        }


@dataclass(frozen=True)
class FakeFragmentLineage:
    fragment_id: str
    source_start_frame: int
    source_end_frame: int
    output_start_frame: int
    output_end_frame: int
    gesture: str
    reverse: bool
    ancestry: tuple[str, ...] = ("fragment-a", "break-source-fixture")


class FakeBreakResearchAPI:
    BREAK_GENEALOGY_ALGORITHM_ID = "break_fragment_genealogy"
    BREAK_GENEALOGY_ALGORITHM_VERSION = 1

    def __init__(self):
        self.calls = []

    def analyze_break_genealogy(
        self, audio, sample_rate, *, threshold=0.18,
        min_interval_ms=28.0, max_fragments=64
    ):
        self.calls.append(("analyze", sample_rate, threshold, max_fragments))
        return FakeGenealogy(audio, sample_rate)

    def plan_fragment_reassembly(
        self,
        genealogy,
        *,
        mode,
        seed,
        fragment_ids=None,
        output_frames=None,
        max_placements=128,
        stutter_repeats=4,
        gap_ms=18.0,
        crossfade_ms=0.0,
        crossfade_curve="equal_power",
    ):
        self.calls.append((
            "plan", mode, seed, output_frames, max_placements, stutter_repeats
        ))
        recipe = _BreakRecipe()
        recipe.output_frames = int(output_frames or genealogy.frame_count)
        return recipe

    def apply_fragment_reassembly(
        self, genealogy, recipe, *, edge_fade_ms=1.5
    ):
        self.calls.append(("apply", edge_fade_ms))
        audio = np.asarray(
            genealogy.source_audio[::-1], dtype=np.float32).copy()
        return SimpleNamespace(
            audio=audio,
            recipe=recipe,
            lineage=(
                FakeFragmentLineage(
                    "fragment-a",
                    0,
                    len(audio) // 2,
                    len(audio) // 2,
                    len(audio),
                    "reversed_answer",
                    True,
                ),
                FakeFragmentLineage(
                    "fragment-b",
                    len(audio) // 2,
                    len(audio),
                    0,
                    len(audio) // 2,
                    "source_call",
                    False,
                ),
            ),
        )


def _score_with_phrase():
    score = Score(
        title="Chemistry adapter fixture",
        events=(
            MusicalEvent(
                event_id="lead-hit",
                voice_id="lead",
                onset_beats=Fraction(0),
                duration_beats=Fraction(1, 4),
                kind="note",
                pitch=60,
            ),
            MusicalEvent(
                event_id="lead-anchor",
                voice_id="lead",
                onset_beats=Fraction(1, 2),
                duration_beats=Fraction(1, 4),
                kind="note",
                pitch=64,
                tags=("anchor",),
            ),
            MusicalEvent(
                event_id="kick-01",
                voice_id="kick",
                onset_beats=Fraction(1),
                duration_beats=Fraction(0),
                kind="hit",
            ),
            MusicalEvent(
                event_id="lead-outside",
                voice_id="lead",
                onset_beats=Fraction(9, 2),
                duration_beats=Fraction(1, 4),
                kind="note",
                pitch=67,
            ),
        ),
    )
    plan = PhrasePlan(
        phrases=(
            PhraseSpan(
                phrase_id="phrase-a",
                start_beats=Fraction(0),
                end_beats=Fraction(4),
                function="presentation",
                roles=("lead", "kick"),
                event_ids=("lead-hit", "lead-anchor", "kick-01"),
            ),
            PhraseSpan(
                phrase_id="phrase-b",
                start_beats=Fraction(4),
                end_beats=Fraction(8),
                function="response",
                roles=("lead",),
                event_ids=("lead-outside",),
            ),
        )
    )
    return plan.attach_to_score(score)


def test_chemistry_rupture_provider_enters_m28_candidate_and_freeze_lifecycle():
    research = FakeRuptureResearchAPI()
    provider = ChemistryRuptureProvider(research_api=research)
    registry = RhythmEvolutionRegistry()
    registry.register(provider)
    service = RhythmEvolutionService(registry)
    source = _score_with_phrase()
    before = source.to_dict()

    mutation = service.propose(
        source,
        RhythmMutationSpec(
            algorithm_id="rhythmic_rupture_grammar",
            algorithm_version="1",
            phrase_id="phrase-a",
            target_roles=("lead",),
            seed=417,
            protected_event_ids=("lead-anchor",),
            parameters={
                "profile": "shatter",
                "max_generated_events": 32,
            },
        ),
    )

    assert research.calls[0]["profile"] == "shatter"
    assert research.calls[0]["protected"] == ("lead-anchor",)
    assert mutation.recipe["recipe_id"] == "chem03-test-rupture"
    assert mutation.changed_event_ids == (
        "chem-rupture-derived-01",
        "lead-hit",
    )
    assert "kick-01" in mutation.preserved_event_ids
    assert source.to_dict() == before

    batch = rhythm_candidate_to_phrase_batch(source, mutation)
    assert len(batch.candidates) == 1
    phrase_candidate = batch.candidates[0]
    assert phrase_candidate.operation == "rhythmic_rupture"
    assert phrase_candidate.target_event_ids == (
        "chem-rupture-derived-01",
        "lead-anchor",
        "kick-01",
    )
    frozen, freeze_record = freeze_phrase_candidate(
        source,
        phrase_candidate,
        selection_note="Keep the shatter gesture; anchor remains intact.",
    )
    frozen_plan = PhrasePlan.from_score(frozen)
    frozen_phrase = next(
        item for item in frozen_plan.phrases if item.phrase_id == "phrase-a"
    )
    assert set(frozen_phrase.event_ids) == {
        "chem-rupture-derived-01",
        "lead-anchor",
        "kick-01",
    }
    assert freeze_record["candidate_id"] == phrase_candidate.candidate_id
    assert freeze_record["transformation"]["operation"] == "rhythmic_rupture"
    assert next(
        item for item in frozen.events if item.event_id == "lead-anchor"
    ) == next(
        item for item in source.events if item.event_id == "lead-anchor"
    )


def test_rupture_provider_rejects_missing_research_dependency_visibly():
    provider = ChemistryRuptureProvider(
        research_api=SimpleNamespace(
            RUPTURE_ALGORITHM_ID="wrong",
            RUPTURE_ALGORITHM_VERSION=1,
        )
    )
    with pytest.raises(RuntimeError, match="research API"):
        provider.validate_research_api()


def test_break_genealogy_provider_maps_recipe_and_fragment_ancestry():
    research = FakeBreakResearchAPI()
    provider = ChemistryBreakGenealogyProvider(research_api=research)
    registry = BreakEvolutionRegistry()
    registry.register(provider)
    service = BreakEvolutionService(registry)
    time = np.arange(256, dtype=np.float32) / 8_000
    source = np.column_stack((
        np.sin(2 * np.pi * 110 * time),
        np.sin(2 * np.pi * 220 * time),
    ))
    before = source.copy()

    candidate = service.reassemble(
        source,
        8_000,
        BreakMutationSpec(
            algorithm_id="break_fragment_genealogy",
            algorithm_version="1",
            seed=417,
            source_windows=((0, 256),),
            max_output_frames=256,
            recipe={
                "mode": "reverse_call",
                "output_frames": 256,
                "threshold": 0.2,
                "min_interval_ms": 20,
                "max_fragments": 32,
                "crossfade_ms": 2.0,
                "edge_fade_ms": 1.0,
            },
        ),
    )

    assert [item[0] for item in research.calls] == ["analyze", "plan", "apply"]
    assert candidate.audio.shape == source.shape
    assert candidate.audio.flags.writeable is False
    assert candidate.recipe["research_recipe"]["recipe_id"] == (
        "chem03-test-break-recipe"
    )
    assert len(candidate.placements) == 2
    assert candidate.placements[0].transform == "reversed_answer:reverse"
    assert candidate.diagnostics["genealogy"]["source_id"] == (
        "break-source-fixture"
    )
    assert np.array_equal(source, before)


def test_break_candidate_enters_existing_variation_batch_and_preserves_unselected_audio(
    small_project,
):
    research = FakeBreakResearchAPI()
    provider = ChemistryBreakGenealogyProvider(research_api=research)
    registry = BreakEvolutionRegistry()
    registry.register(provider)
    service = BreakEvolutionService(registry)
    stem = small_project.stems["kick"]
    start, end = 128, 384
    source_region = stem[start:end].copy()

    mutation = service.reassemble(
        source_region,
        small_project.sample_rate,
        BreakMutationSpec(
            algorithm_id="break_fragment_genealogy",
            algorithm_version="1",
            seed=901,
            source_windows=((0, end - start),),
            max_output_frames=end - start,
            recipe={
                "mode": "reverse_call",
                "output_frames": end - start,
            },
        ),
    )
    base_fingerprint = project_fingerprint(small_project)
    batch = break_candidate_to_variation_batch(
        small_project,
        "kick",
        mutation,
        region_start_frame=start,
        label="Chemistry / reverse call",
    )

    assert len(batch.candidates) == 1
    candidate = batch.candidates[0]
    assert candidate.record.mode == "stems"
    assert candidate.record.selection_state == "unreviewed"
    assert candidate.record.changed_parameters["chemistry"]["recipe"][
        "research_recipe"
    ]["recipe_id"] == "chem03-test-break-recipe"
    assert candidate.project.metadata["m23_candidate"]["candidate_id"] == (
        candidate.record.candidate_id
    )
    assert np.array_equal(
        candidate.project.stems["kick"][:start], stem[:start]
    )
    assert np.array_equal(
        candidate.project.stems["kick"][end:], stem[end:]
    )
    assert np.array_equal(
        candidate.project.stems["kick"][start:end], mutation.audio
    )
    assert project_fingerprint(small_project) == base_fingerprint


def test_break_candidate_rejects_stale_region_before_creating_variation(
    small_project,
):
    region = small_project.stems["kick"][100:356].copy()
    provider = FakeBreakResearchAPI()
    service_registry = BreakEvolutionRegistry()
    service_registry.register(
        ChemistryBreakGenealogyProvider(research_api=provider)
    )
    mutation = BreakEvolutionService(service_registry).reassemble(
        region,
        small_project.sample_rate,
        BreakMutationSpec(
            algorithm_id="break_fragment_genealogy",
            algorithm_version="1",
            seed=4,
            source_windows=((0, len(region)),),
            max_output_frames=len(region),
            recipe={"mode": "reverse_call", "output_frames": len(region)},
        ),
    )
    changed = small_project.stems["kick"].copy()
    changed[100, 0] = 0.5
    small_project.stems["kick"] = changed

    with pytest.raises(ValueError, match="source fingerprint"):
        break_candidate_to_variation_batch(
            small_project, "kick", mutation, region_start_frame=100
        )


def test_default_adapter_registration_is_explicit_and_idempotent_when_missing():
    rhythm = RhythmEvolutionRegistry()
    breaks = BreakEvolutionRegistry()
    status = register_chemistry_m44_providers(
        rhythm,
        breaks,
        rupture_api=FakeRuptureResearchAPI(),
        break_api=FakeBreakResearchAPI(),
    )

    assert status["rhythm_registered"] is True
    assert status["break_registered"] is True
    assert "rhythmic_rupture_grammar@1" in rhythm.available_algorithms()
    assert "break_fragment_genealogy@1" in breaks.available_algorithms()
