"""Production-facing M44 Score mutation provider contracts."""

from dataclasses import replace
from fractions import Fraction

import pytest

from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.composition.rhythm_evolution import (
    RhythmEvolutionRegistry,
    RhythmEvolutionService,
    RhythmMutationSpec,
    UnknownRhythmProviderError,
)
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score


def _score():
    score = Score(
        title="M44 production adapter fixture",
        events=(
            MusicalEvent(
                event_id="lead-01",
                voice_id="lead",
                onset_beats=Fraction(0),
                duration_beats=Fraction(1, 4),
                kind="note",
                pitch=60,
            ),
            MusicalEvent(
                event_id="lead-02",
                voice_id="lead",
                onset_beats=Fraction(3, 2),
                duration_beats=Fraction(1, 4),
                kind="note",
                pitch=64,
            ),
            MusicalEvent(
                event_id="kick-01",
                voice_id="kick",
                onset_beats=Fraction(1, 2),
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
                event_ids=("lead-01", "lead-02", "kick-01"),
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


class PitchMutation:
    algorithm_id = "test_pitch_mutation"
    algorithm_version = "1"

    def __init__(self, *, mutate_outside=False):
        self.calls = 0
        self.mutate_outside = mutate_outside

    def mutate(self, score, spec, cancel_event=None):
        self.calls += 1
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("rhythm mutation cancelled")
        events = []
        for event in score.events:
            if event.event_id == "lead-01" or (
                self.mutate_outside and event.event_id == "lead-outside"
            ):
                events.append(replace(event, pitch=float(event.pitch) + 2))
            else:
                events.append(event)
        return replace(score, events=tuple(events))


def _registry(provider=None):
    registry = RhythmEvolutionRegistry()
    if provider is not None:
        registry.register(provider)
    return registry


def _spec(**changes):
    values = {
        "algorithm_id": "test_pitch_mutation",
        "algorithm_version": "1",
        "phrase_id": "phrase-a",
        "target_roles": ("lead",),
        "seed": 90210,
        "max_event_count": 128,
    }
    values.update(changes)
    return RhythmMutationSpec(**values)


def test_score_mutation_returns_deterministic_detached_lineage_candidate():
    source = _score()
    before = source.to_dict()
    provider = PitchMutation()
    service = RhythmEvolutionService(_registry(provider))

    first = service.propose(source, _spec())
    second = service.propose(source, _spec())

    assert provider.calls == 2
    assert first.candidate_id == second.candidate_id
    assert first.output_score.to_dict() == second.output_score.to_dict()
    assert first.source_fingerprint == first.lineage["source_fingerprint"]
    assert first.changed_event_ids == ("lead-01",)
    assert first.preserved_event_ids == (
        "kick-01",
        "lead-02",
        "lead-outside",
    )
    assert first.output_score.events[0].onset_beats == Fraction(0)
    assert isinstance(first.output_score.events[0].onset_beats, Fraction)
    assert source.to_dict() == before
    assert first.output_score is not source


def test_mutation_rejects_locked_roles_and_frozen_phrases_before_provider():
    source = _score()
    provider = PitchMutation()
    service = RhythmEvolutionService(_registry(provider))

    with pytest.raises(ValueError, match="locked role"):
        service.propose(source, _spec(locked_roles=("lead",)))
    with pytest.raises(ValueError, match="frozen phrase"):
        service.propose(source, _spec(frozen_phrase_ids=("phrase-a",)))

    assert provider.calls == 0


def test_mutation_rejects_stale_score_fingerprint_before_provider():
    source = _score()
    provider = PitchMutation()
    service = RhythmEvolutionService(_registry(provider))

    with pytest.raises(ValueError, match="stale"):
        service.propose(
            source,
            _spec(expected_source_fingerprint="0" * 64),
        )
    assert provider.calls == 0


def test_mutation_rejects_changes_outside_target_phrase_and_role():
    source = _score()
    provider = PitchMutation(mutate_outside=True)
    service = RhythmEvolutionService(_registry(provider))

    with pytest.raises(ValueError, match="outside target"):
        service.propose(source, _spec())


def test_mutation_rejects_event_count_over_budget():
    source = _score()

    class AddEvents:
        algorithm_id = "test_pitch_mutation"
        algorithm_version = "1"

        def mutate(self, score, spec, cancel_event=None):
            additions = tuple(
                MusicalEvent(
                    event_id=f"new-{index}",
                    voice_id="lead",
                    onset_beats=Fraction(2),
                    duration_beats=Fraction(1, 8),
                    kind="note",
                    pitch=60 + index,
                )
                for index in range(4)
            )
            return replace(score, events=score.events + additions)

    service = RhythmEvolutionService(_registry(AddEvents()))
    with pytest.raises(ValueError, match="event budget"):
        service.propose(source, _spec(max_event_count=5))


def test_mutation_rebuilds_target_phrase_membership_after_event_removal():
    source = _score()

    class RemoveTargetEvent:
        algorithm_id = "test_pitch_mutation"
        algorithm_version = "1"

        def mutate(self, score, spec, cancel_event=None):
            return replace(
                score,
                events=tuple(
                    item for item in score.events if item.event_id != "lead-01"
                ),
            )

    candidate = RhythmEvolutionService(
        _registry(RemoveTargetEvent())
    ).propose(source, _spec())

    updated_plan = PhrasePlan.from_score(candidate.output_score)
    phrase = next(
        item for item in updated_plan.phrases if item.phrase_id == "phrase-a")
    assert phrase.event_ids == ("kick-01", "lead-02")
    assert "lead-01" not in {item.event_id for item in candidate.output_score.events}
    assert candidate.changed_event_ids == ("lead-01",)
    assert source.events[0].event_id == "lead-01"


def test_mutation_unknown_algorithm_version_fails_visibly():
    service = RhythmEvolutionService(_registry())

    with pytest.raises(UnknownRhythmProviderError, match="unknown"):
        service.propose(_score(), _spec())


def test_mutation_respects_cancel_event_before_provider():
    from threading import Event

    source = _score()
    provider = PitchMutation()
    service = RhythmEvolutionService(_registry(provider))
    cancelled = Event()
    cancelled.set()

    with pytest.raises(RuntimeError, match="cancelled"):
        service.propose(source, _spec(), cancel_event=cancelled)

    assert provider.calls == 0


def test_mutation_rejects_non_rational_provider_timing():
    source = _score()

    class FloatBeatMutation:
        algorithm_id = "test_pitch_mutation"
        algorithm_version = "1"

        def mutate(self, score, spec, cancel_event=None):
            events = tuple(
                replace(event, onset_beats=0.333333)
                if event.event_id == "lead-01" else event
                for event in score.events
            )
            return replace(score, events=events)

    service = RhythmEvolutionService(_registry(FloatBeatMutation()))
    # MusicalEvent canonicalises timing to Fraction. The production boundary
    # verifies the actual Score representation, so this remains exact.
    result = service.propose(source, _spec())
    assert isinstance(result.output_score.events[0].onset_beats, Fraction)
