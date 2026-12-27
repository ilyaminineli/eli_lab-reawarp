"""Regression coverage for canonical Score time and deterministic random streams."""

from fractions import Fraction

import numpy as np
import pytest

from reawarp.core.random_streams import RandomStreams, derive_seed
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score


def test_score_round_trip_preserves_rational_event_time() -> None:
    event = MusicalEvent(
        event_id="break-hit-01",
        voice_id="break",
        onset_beats=Fraction(2, 3),
        duration_beats=Fraction(1, 5),
        kind="hit",
        velocity=0.72,
    )
    score = Score(title="Rational timing fixture", events=(event,))

    payload = score.to_dict()
    restored = Score.from_dict(payload)

    assert payload["events"][0]["onset_beats"] == "2/3"
    assert payload["events"][0]["duration_beats"] == "1/5"
    assert restored.events[0].onset_beats == Fraction(2, 3)
    assert restored.events[0].duration_beats == Fraction(1, 5)
    assert restored.to_dict() == payload


def test_score_rejects_duplicate_event_identities() -> None:
    event = MusicalEvent(
        event_id="duplicate",
        voice_id="kick",
        onset_beats=Fraction(0),
        duration_beats=Fraction(1, 4),
        kind="hit",
    )

    with pytest.raises(ValueError, match="event_id values must be unique"):
        Score(events=(event, event))


def test_named_random_streams_are_stable_and_independent() -> None:
    baseline = RandomStreams("m35-fixture")
    interleaved = RandomStreams("m35-fixture")

    expected = baseline.get("break").integers(0, 2**31, size=16)
    interleaved.get("kick").integers(0, 2**31, size=31)
    actual = interleaved.get("break").integers(0, 2**31, size=16)

    assert np.array_equal(actual, expected)
    assert derive_seed(123, "performance:section:break") == derive_seed(
        123, "performance:section:break"
    )
    assert derive_seed(123, "performance:section:break") != derive_seed(
        123, "performance:section:kick"
    )
