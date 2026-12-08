"""Regression coverage for M28 phrase candidate lineage and Score invariants."""

from dataclasses import replace
from fractions import Fraction

import pytest

from reawarp.composition.phrases import (
    PhrasePlan,
    PhraseSpan,
    build_phrase_candidate_batch,
    freeze_phrase_candidate,
)
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score


def _score_with_phrase() -> Score:
    events = (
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
            onset_beats=Fraction(5),
            duration_beats=Fraction(1, 4),
            kind="hit",
        ),
    )
    score = Score(title="Phrase candidate fixture", events=events)
    phrase = PhraseSpan(
        phrase_id="phrase-a",
        start_beats=Fraction(0),
        end_beats=Fraction(4),
        function="presentation",
        roles=("lead",),
        event_ids=("lead-01", "lead-02"),
    )
    return PhrasePlan(phrases=(phrase,)).attach_to_score(score)


def test_phrase_candidates_are_reproducible_and_freeze_only_the_target_phrase() -> None:
    score = _score_with_phrase()
    original_payload = score.to_dict()
    outside_event = next(
        event.to_dict() for event in score.events if event.event_id == "kick-01"
    )

    first_batch = build_phrase_candidate_batch(
        score,
        "phrase-a",
        count=2,
        root_seed=90210,
        operations=("transposition",),
        batch_id="m35-regression",
    )
    replay_batch = build_phrase_candidate_batch(
        score,
        "phrase-a",
        count=2,
        root_seed=90210,
        operations=("transposition",),
        batch_id="m35-regression",
    )

    assert [item.seed for item in first_batch.candidates] == [
        item.seed for item in replay_batch.candidates
    ]
    assert [
        item.candidate_score.to_dict() for item in first_batch.candidates
    ] == [
        item.candidate_score.to_dict() for item in replay_batch.candidates
    ]

    candidate = first_batch.candidates[0]
    frozen_score, record = freeze_phrase_candidate(
        score, candidate, selection_note="M35 regression fixture"
    )

    frozen_events = {event.event_id: event for event in frozen_score.events}
    assert frozen_events["lead-01"].pitch != 60.0
    assert frozen_events["lead-02"].onset_beats == Fraction(3, 2)
    assert frozen_events["kick-01"].to_dict() == outside_event
    assert score.to_dict() == original_payload
    assert record["candidate_id"] == candidate.candidate_id
    assert record["seed"] == candidate.seed


def test_phrase_freeze_rejects_a_stale_score_revision() -> None:
    score = _score_with_phrase()
    candidate = build_phrase_candidate_batch(
        score,
        "phrase-a",
        count=1,
        root_seed=5,
        operations=("transposition",),
        batch_id="stale-fixture",
    ).candidates[0]
    edited_score = replace(score, title="Edited after candidate creation")

    with pytest.raises(ValueError, match="candidate base Score is stale"):
        freeze_phrase_candidate(edited_score, candidate)


def test_displacement_keeps_sustained_events_inside_phrase_boundaries():
    events = (
        MusicalEvent(
            event_id="perc-0000012",
            voice_id="kick",
            onset_beats=Fraction(5, 2),
            duration_beats=Fraction(3, 2),
            kind="hit",
        ),
        MusicalEvent(
            event_id="perc-late-tail",
            voice_id="kick",
            onset_beats=Fraction(15, 4),
            duration_beats=Fraction(1, 2),
            kind="hit",
        ),
    )
    phrase = PhraseSpan(
        phrase_id="phrase-displacement-edge",
        start_beats=Fraction(0),
        end_beats=Fraction(4),
        function="presentation",
        roles=("kick",),
        event_ids=tuple(item.event_id for item in events),
    )
    score = PhrasePlan(phrases=(phrase,)).attach_to_score(
        Score(title="Displacement boundary fixture", events=events)
    )

    batch = build_phrase_candidate_batch(
        score,
        phrase.phrase_id,
        count=4,
        root_seed=731,
        operations=("displacement",),
    )

    assert len(batch.candidates) == 4
    for candidate in batch.candidates:
        transformed = {
            item.event_id: item
            for item in candidate.candidate_score.events
            if item.event_id in set(candidate.target_event_ids)
        }
        assert set(transformed) == {item.event_id for item in events}
        assert all(
            item.onset_beats >= phrase.start_beats
            and item.end_beats <= phrase.end_beats
            for item in transformed.values()
        )
        assert transformed["perc-0000012"].duration_beats == Fraction(3, 2)
        amount = candidate.transformation.amount
        assert amount["boundary_policy"] == "clamp_onset_to_fit_event_duration"


def test_displacement_clips_only_events_longer_than_the_phrase():
    event = MusicalEvent(
        event_id="sustained-phrase-event",
        voice_id="lead",
        onset_beats=Fraction(1, 2),
        duration_beats=Fraction(5),
        kind="note",
        pitch=60,
    )
    phrase = PhraseSpan(
        phrase_id="phrase-long-event",
        start_beats=Fraction(0),
        end_beats=Fraction(4),
        function="presentation",
        roles=("lead",),
        event_ids=(event.event_id,),
    )
    score = PhrasePlan(phrases=(phrase,)).attach_to_score(
        Score(title="Long event displacement fixture", events=(event,))
    )

    candidate = build_phrase_candidate_batch(
        score,
        phrase.phrase_id,
        count=1,
        root_seed=19,
        operations=("displacement",),
    ).candidates[0]
    transformed = next(
        item for item in candidate.candidate_score.events
        if item.event_id == event.event_id
    )

    assert transformed.onset_beats == phrase.start_beats
    assert transformed.duration_beats == phrase.duration_beats
    assert transformed.end_beats == phrase.end_beats
    assert candidate.transformation.amount["clipped_duration_event_ids"] == [
        event.event_id
    ]
