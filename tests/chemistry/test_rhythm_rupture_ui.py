"""Smoke and deterministic audition tests for the CHEM-02/03 Qt workspace."""

import os
from fractions import Fraction
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from reawarp.composition.rhythm_research import PolymetricLayer
from reawarp.score.model import Score
from reawarp.score.time import TempoMap
from reawarp.ui.pages.rhythm_rupture import (
    RhythmRupturePage,
    make_layers,
)


class _Player:
    def start(self, *_args, **_kwargs):
        raise RuntimeError("Playback is intentionally not invoked in this smoke test.")

    def stop(self):
        pass


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance()
    if instance is None:
        instance = QApplication([])
    return instance


def _layers():
    return (
        PolymetricLayer(
            voice_id="kick",
            cycle_beats=4,
            steps_per_cycle=16,
            pulses=4,
            protected_step_indices=(0, 8),
            accent_step_indices=(0, 8),
        ),
        PolymetricLayer(
            voice_id="snare",
            cycle_beats=5,
            steps_per_cycle=10,
            pulses=3,
            phase_beats=Fraction(1, 4),
            phase_drift_per_cycle=Fraction(1, 8),
            dropout_probability=0.08,
        ),
        PolymetricLayer(
            voice_id="hat",
            cycle_beats=Fraction(7, 2),
            steps_per_cycle=14,
            pulses=7,
            ghost_probability=0.12,
            max_ghosts_per_cycle=2,
        ),
    )


def test_workspace_starts_in_a_safe_empty_state(app):
    page = RhythmRupturePage(_Player())

    assert page.tabs.count() == 2
    assert page.layer_table.rowCount() == 3
    assert not page.weave_version.isEnabled()
    assert not page.rupture_version.isEnabled()
    assert page.rupture_source.currentData() == "reference"
    assert not page.weave_play.isEnabled()
    assert not page.rupture_play.isEnabled()

    page.close()


def test_layer_table_accepts_exact_rational_cycle_and_phase_values(app):
    page = RhythmRupturePage(_Player())
    layers = make_layers(page._layer_rows())

    assert [item.voice_id for item in layers] == ["kick", "snare", "hat"]
    assert layers[1].cycle_beats == Fraction(5)
    assert layers[1].phase_beats == Fraction(1, 4)
    assert layers[1].phase_drift_per_cycle == Fraction(1, 8)
    assert layers[2].cycle_beats == Fraction(7, 2)

    page.close()


def test_phase_weave_comparison_is_deterministic_and_audible(app):
    settings = {
        "seed": 4312,
        "end": Fraction(16),
        "bpm": 92.0,
        "budget": 4096,
        "layers": _layers(),
    }
    first = RhythmRupturePage._build_weave_comparison(settings, Event())
    second = RhythmRupturePage._build_weave_comparison(settings, Event())

    assert first["before"].event_count > 0
    assert first["after"].event_count > 0
    assert first["after"].alignment_period_beats > 0
    assert first["before"].events != first["after"].events
    assert first["before_audio"].shape[1] == 2
    assert first["after_audio"].shape[1] == 2
    assert first["before_audio"].size > 0
    assert first["after_audio"].size > 0
    assert first["before"].events == second["before"].events
    assert first["after"].events == second["after"].events
    assert (first["before_audio"] == second["before_audio"]).all()
    assert (first["after_audio"] == second["after_audio"]).all()


def test_rupture_comparison_keeps_source_and_returns_audio_pair(app):
    page = RhythmRupturePage(_Player())
    layers = make_layers(page._layer_rows(), static=True)
    settings = {
        "source_kind": "reference",
        "start": Fraction(0),
        "end": Fraction(16),
        "seed": "test-rupture",
        "profile": "stutter_return",
        "budget": 32,
        "protected": (),
        "layers": layers,
        "project_score": None,
        "latest_weave": None,
        "reference_seed": 4312,
        "tempo_map": TempoMap.constant(92.0),
    }
    result = page._build_rupture_comparison(settings, Event())

    assert len(result["source_events"]) >= 4
    assert result["result"].recipe.profile == "stutter_return"
    assert result["result"].recipe.seed == "test-rupture"
    assert result["result"].recipe.expansions
    assert result["before_audio"].shape == result["after_audio"].shape
    assert result["before_audio"].shape[1] == 2
    assert result["after_audio"].size > 0
    assert all(
        event.event_id not in result["result"].omitted_event_ids
        for event in result["source_events"]
        if "anchor" in event.tags
    )

    page.close()


def test_current_project_score_is_exposed_as_a_detached_source_option(app):
    page = RhythmRupturePage(_Player())
    page.set_project_score(
        Score(
            title="UI test source",
            tempo_map=TempoMap.constant(108.0),
        )
    )

    choices = {
        page.rupture_source.itemData(index)
        for index in range(page.rupture_source.count())
    }
    assert "project" in choices

    page.set_project_score(None)
    choices = {
        page.rupture_source.itemData(index)
        for index in range(page.rupture_source.count())
    }
    assert "project" not in choices
    page.close()
