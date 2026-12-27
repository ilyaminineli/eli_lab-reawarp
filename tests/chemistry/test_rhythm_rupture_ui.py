"""Smoke and deterministic audition tests for the CHEM-02/03 Qt workspace."""

from reawarp.ui.pages.rhythm_rupture import (
    RhythmRupturePage,
    make_layers,
)
from reawarp.score.time import TempoMap
from reawarp.score.model import Score
from reawarp.score.events import MusicalEvent
from reawarp.composition.rhythm_research import PolymetricLayer
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.composition.experimental_material import (
    MATERIAL_METADATA_KEY,
    apply_experimental_material_to_phrase,
)
from PySide6.QtWidgets import QApplication
import pytest
import os

import numpy as np
from fractions import Fraction
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")


class _Player:
    def start(self, *_args, **_kwargs):
        raise RuntimeError(
            "Playback is intentionally not invoked in this smoke test.")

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

    assert page.tabs.count() == 3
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


def test_production_bridge_lists_editable_phrases_and_emits_reproducible_recipe(app):
    from types import SimpleNamespace

    page = RhythmRupturePage(_Player())
    score = PhrasePlan(
        (
            PhraseSpan(
                phrase_id="phrase-A",
                start_beats=Fraction(8),
                end_beats=Fraction(16),
                function="continuation",
            ),
        )
    ).attach_to_score(Score(title="Material bridge source"))
    page.set_project_score(score)

    assert page.material_target.isEnabled()
    assert page.material_target.currentData() == "phrase-A"
    assert not page.commit_weave_button.isEnabled()

    preview_events = (
        MusicalEvent(
            event_id="preview-kick",
            voice_id="kick",
            onset_beats=Fraction(0),
            duration_beats=Fraction(1, 8),
            kind="hit",
        ),
    )
    generated = SimpleNamespace(
        events=preview_events,
        start_beats=Fraction(0),
        end_beats=Fraction(8),
    )
    page._weave_result = {
        "before": generated,
        "after": generated,
        "seed": "bridge-seed",
        "layers": _layers(),
        "max_events": 4096,
    }
    page.weave_version.setCurrentIndex(1)
    emitted = []
    page.materialCommitRequested.connect(emitted.append)
    page._refresh_material_controls()

    assert page.commit_weave_button.isEnabled()
    page._commit_weave()

    assert len(emitted) == 1
    payload = emitted[0]
    assert payload["phrase_id"] == "phrase-A"
    assert payload["mode"] == "replace"
    assert payload["seed"] == "bridge-seed"
    assert payload["algorithm_id"] == "polymetric_phase_weave"
    assert payload["recipe"]["layers"][1]["cycle_beats"] == "5"
    assert payload["recipe"]["variant"] == "after"
    assert payload["source_start_beats"] == Fraction(0)
    assert payload["source_end_beats"] == Fraction(8)

    page.close()


def test_gesture_archive_lists_saved_material_and_emits_review_decision(app):
    source_score = PhrasePlan(
        (
            PhraseSpan(
                phrase_id="phrase-archive",
                start_beats=Fraction(8),
                end_beats=Fraction(12),
                function="continuation",
            ),
        )
    ).attach_to_score(Score(title="Archive UI source"))
    material_events = (
        MusicalEvent(
            event_id="archive-kick",
            voice_id="kick",
            onset_beats=Fraction(0),
            duration_beats=Fraction(1, 8),
            kind="hit",
        ),
    )
    recipe = {
        "format": "eli_lab_reawarp_polymetric_weave_recipe",
        "algorithm_id": "polymetric_phase_weave",
        "algorithm_version": 1,
        "seed": 18,
        "variant": "after",
        "start_beats": "0",
        "end_beats": "4",
        "max_events": 128,
        "layers": [{
            "voice_id": "kick", "cycle_beats": "4", "steps_per_cycle": 16,
            "pulses": 4, "phase_beats": "0", "phase_drift_per_cycle": "0",
            "rotation": 0, "duration_beats": "1/8", "velocity": 0.92,
            "accent_step_indices": [0, 8], "protected_step_indices": [0, 8],
            "accent_boost": 0.08, "velocity_jitter": 0.0,
            "dropout_probability": 0.0, "ghost_probability": 0.0,
            "ghost_velocity_scale": 0.38, "max_ghosts_per_cycle": 0,
        }],
    }
    score = apply_experimental_material_to_phrase(
        source_score, "phrase-archive", material_events,
        source_start_beats=Fraction(0), source_end_beats=Fraction(4),
        algorithm_id="polymetric_phase_weave", algorithm_version=1,
        seed=18, recipe=recipe,
    )
    page = RhythmRupturePage(_Player())
    page.set_project_score(score)

    assert page.tabs.count() == 3
    assert page.archive_table.rowCount() == 1
    assert page.archive_table.item(0, 1).text() == "phrase-archive"
    assert page.archive_table.item(0, 4).text() == "UNREVIEWED"
    assert page.archive_verify_button.isEnabled()

    emitted = []
    page.materialReviewRequested.connect(emitted.append)
    page.archive_decision.setCurrentIndex(
        page.archive_decision.findData("keep"))
    page.archive_notes.setPlainText("Stable anchor.")
    page._save_archive_review()

    assert emitted == [{
        "material_id": score.metadata[MATERIAL_METADATA_KEY][-1]["material_id"],
        "decision": "keep",
        "notes": "Stable anchor.",
    }]
    page.close()


def test_archive_worker_result_selects_after_and_supports_before_after_preview(app):
    from types import SimpleNamespace

    page = RhythmRupturePage(_Player())
    before = np.zeros((128, 2), dtype=np.float32)
    after = np.ones((128, 2), dtype=np.float32)
    replay = SimpleNamespace(
        algorithm_id="polymetric_phase_weave",
        algorithm_version=1,
        seed=12,
        selected_events=(),
        target_phrase_id="phrase-A",
        material_id="material-A",
    )
    result = {
        "replay": replay,
        "material_id": "material-A",
        "algorithm_id": "polymetric_phase_weave",
        "algorithm_version": 1,
        "seed": 12,
        "target_phrase_id": "phrase-A",
        "events": (),
        "before_audio": before,
        "after_audio": after,
        "sample_rate": 48_000,
    }

    page._job_finished("archive", result)

    assert page.archive_version.isEnabled()
    assert page.archive_version.currentData() == "after"
    assert page.archive_preview._duration > 0
    assert page.archive_play_button.isEnabled()

    page.archive_version.setCurrentIndex(
        page.archive_version.findData("before")
    )
    assert page.archive_preview._duration > 0

    page.close()
