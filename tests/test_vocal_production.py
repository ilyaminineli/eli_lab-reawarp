from __future__ import annotations

import json
from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest

from reawarp.config import GenerationConfig
from reawarp.core.engine import ReawarpEngine
from reawarp.export.wav import read_wav, write_wav
from reawarp.score import Score, is_vocal_event, vocal_events
from reawarp.score.hiro import HIRO_INTERCHANGE_FORMAT, HIRO_INTERCHANGE_SCHEMA_VERSION
from reawarp.vocal_production import VocalProductionSession


def hiro_document(*, voice_id: str = "vocal") -> dict:
    return {
        "format": HIRO_INTERCHANGE_FORMAT,
        "schema_version": HIRO_INTERCHANGE_SCHEMA_VERSION,
        "title": "声の断片",
        "timebase": {
            "unit": "quarter_note_beats",
            "source_resolution": 480,
            "meter": {"numerator": 7, "denominator": 8},
        },
        "tempo_map": [
            {"at_beats": "0", "bpm": 120, "interpolation_to_next": "step"},
            {"at_beats": "8", "bpm": 137, "interpolation_to_next": "step"},
        ],
        "key_signature": "D minor",
        "voices": [{"voice_id": voice_id, "role": "lead_vocal", "language": "ja"}],
        "events": [
            {
                "event_id": "hiro-000000",
                "voice_id": voice_id,
                "onset_beats": "0",
                "duration_beats": "1/2",
                "kind": "note",
                "pitch": 60.5,
                "velocity": 0.76,
                "articulation": "default",
                "parameters": {
                    "lyric": "あ",
                    "phoneme": "a",
                    "section_index": 0,
                    "line_index": 0,
                    "accent": True,
                    "source_application": "hiro-ust",
                    "source_note_index": 0,
                },
                "tags": ["vocal", "japanese-lyric"],
                "source_id": "hiro-note-000000",
                "tuning_id": "12tet",
            },
            {
                "event_id": "hiro-000001",
                "voice_id": voice_id,
                "onset_beats": "1/2",
                "duration_beats": "3/8",
                "kind": "note",
                "pitch": 60,
                "velocity": 0.63,
                "articulation": "staccato",
                "parameters": {
                    "lyric": "っ",
                    "phoneme": "っ",
                    "section_index": 0,
                    "line_index": 0,
                    "accent": False,
                    "source_application": "hiro-ust",
                    "source_note_index": 1,
                },
                "tags": ["vocal", "japanese-lyric"],
                "source_id": "hiro-note-000001",
                "tuning_id": "12tet",
            },
        ],
        "sections": [
            {
                "name": "Verse 1",
                "start_beats": "0",
                "end_beats": "32",
                "index": 0,
                "family": "verse",
                "role": "verse",
            }
        ],
        "metadata": {
            "source_application": "hiro-ust",
            "source_schema_version": 1,
            "pitch_unit": "midi_semitones",
            "duration_unit": "quarter_note_beats",
            "lyric_metadata_policy": "preserve_in_event_parameters",
        },
    }


@pytest.fixture
def source_score() -> Score:
    return Score.from_hiro_interchange(hiro_document())


@pytest.fixture
def generation_config() -> GenerationConfig:
    return GenerationConfig(
        sample_rate=22_050,
        synth_palette="subtractive",
        include_texture=False,
        include_ambience=False,
    )


def test_accompaniment_generation_keeps_hiro_alignment_immutable(
    source_score: Score, generation_config: GenerationConfig
):
    before = tuple(event.to_dict() for event in vocal_events(source_score))
    session = VocalProductionSession.from_vocal_score(source_score)
    developed = session.with_accompaniment(
        config=generation_config,
        seed=7318,
        counterline_policy="support",
    )

    assert developed.verify_vocal_lock()
    assert tuple(event.to_dict() for event in developed.vocal_score.events) == before
    assert session.accompaniment_score is None
    accompaniment = developed.accompaniment_score
    assert accompaniment is not None
    assert not any(is_vocal_event(event) for event in accompaniment.events)
    assert any(event.voice_id == "bass" for event in accompaniment.events)
    assert accompaniment.metadata["vocal_guidance"]["source_vocal_fingerprint"] == (
        developed.vocal_fingerprint
    )
    assert developed.generation_config.meter_numerator == 7
    assert developed.generation_config.meter_denominator == 8
    assert developed.generation_config.melody_scale == "natural_minor"


def test_locked_vocal_score_property_returns_a_detached_copy(source_score: Score):
    session = VocalProductionSession.from_vocal_score(source_score)
    detached = session.vocal_score
    detached.events[0].parameters["lyric"] = "改変"

    assert session.vocal_score.events[0].parameters["lyric"] == "あ"
    assert session.verify_vocal_lock()


def test_combined_score_contains_identical_vocal_records_and_hiro_timebase(
    source_score: Score, generation_config: GenerationConfig
):
    session = VocalProductionSession.from_vocal_score(source_score).with_accompaniment(
        config=generation_config, seed=19, counterline_policy="answer_gaps"
    )
    combined = session.combined_score()

    assert tuple(event.to_dict() for event in vocal_events(combined)) == tuple(
        event.to_dict() for event in vocal_events(source_score)
    )
    assert combined.tempo_map.to_dict() == source_score.tempo_map.to_dict()
    assert combined.meter_map.to_dict() == source_score.meter_map.to_dict()
    assert combined.meter_map.at(0).bar_length_beats == Fraction(7, 2)
    assert combined.metadata["vocal_production"]["source_fingerprint"] == (
        session.vocal_fingerprint
    )


def test_session_json_round_trip_preserves_both_score_layers(
    source_score: Score, generation_config: GenerationConfig, tmp_path
):
    session = VocalProductionSession.from_vocal_score(source_score).with_accompaniment(
        config=generation_config, seed="hiro-session", counterline_policy="support"
    )
    path = session.save(tmp_path / "song.vocal-session.json")
    restored = VocalProductionSession.load(path)

    assert restored.vocal_fingerprint == session.vocal_fingerprint
    assert restored.verify_vocal_lock()
    assert restored.vocal_score.to_dict() == session.vocal_score.to_dict()
    assert restored.accompaniment_score.to_dict() == session.accompaniment_score.to_dict()


def test_vocal_revision_requires_confirmation_and_discards_old_arrangement(
    source_score: Score, generation_config: GenerationConfig
):
    session = VocalProductionSession.from_vocal_score(source_score).with_accompaniment(
        config=generation_config, seed=7
    )
    first = source_score.events[0]
    revised_first = replace(
        first,
        parameters={**first.parameters, "lyric": "い", "phoneme": "i"},
    )
    revised_score = replace(
        source_score, events=(revised_first, *source_score.events[1:])
    )

    with pytest.raises(ValueError, match="confirm_vocal_edit=True"):
        session.accept_vocal_revision(revised_score)
    revised = session.accept_vocal_revision(
        revised_score,
        confirm_vocal_edit=True,
        reason="phoneme correction in HIRO",
    )

    assert revised.vocal_fingerprint != session.vocal_fingerprint
    assert not revised.has_accompaniment
    assert revised.vocal_score.events[0].parameters["phoneme"] == "i"
    assert revised.metadata["accepted_vocal_revision"]["accompaniment_invalidated"]


def test_counterline_off_removes_reawarp_melody_without_touching_vocals(
    source_score: Score, generation_config: GenerationConfig
):
    session = VocalProductionSession.from_vocal_score(source_score).with_accompaniment(
        config=generation_config,
        seed=11,
        counterline_policy="off",
    )
    accompaniment = session.accompaniment_score

    assert accompaniment is not None
    assert not any(event.voice_id == "melody" for event in accompaniment.events)
    assert len(vocal_events(session.vocal_score)) == 2


def test_vocal_voice_named_melody_never_uses_synth_fallback(
    generation_config: GenerationConfig
):
    score = Score.from_hiro_interchange(hiro_document(voice_id="melody"))
    engine = ReawarpEngine()

    result = engine.render_score(
        score,
        frame_count=16_000,
        config=replace(generation_config, duration=5.0),
    )

    assert len(result.schedule) == 2
    assert result.performance["rendered_event_count"] == 0
    assert "melody" not in result.stems


def test_vocal_renderer_can_only_be_attached_explicitly():
    score = Score.from_hiro_interchange(hiro_document(voice_id="melody"))

    def voice_renderer(scheduled, sample_rate, controls):
        return np.full(scheduled.duration_frames, 0.05, dtype=np.float32)

    result = ReawarpEngine().render_score(
        score,
        sample_rate=8_000,
        frame_count=12_000,
        vocal_renderers={"melody": voice_renderer},
    )

    assert "melody" in result.stems
    assert result.performance["rendered_event_count"] == 2


def test_render_project_adds_external_vocal_audio_without_warping_or_shifting(
    source_score: Score, generation_config: GenerationConfig, tmp_path
):
    session = VocalProductionSession.from_vocal_score(source_score).with_accompaniment(
        config=generation_config,
        seed=23,
        counterline_policy="off",
    )
    source_audio = np.full((4096, 1), 0.12, dtype=np.float32)
    vocal_path = write_wav(tmp_path / "hiro-vocals.wav", source_audio, 22_050, 16)
    expected, _ = read_wav(vocal_path)

    project = session.render_project(
        tmp_path / "rendered",
        vocal_audio_path=vocal_path,
        include_midi=False,
    )

    assert "vocal_audio" in project.stems
    np.testing.assert_allclose(
        project.stems["vocal_audio"][: len(expected)],
        np.repeat(expected, 2, axis=1),
        atol=1e-7,
    )
    assert np.all(project.stems["vocal_audio"][len(expected):] == 0)
    assert tuple(event.to_dict() for event in vocal_events(project.score)) == tuple(
        event.to_dict() for event in vocal_events(source_score)
    )
    vocal_records = [
        event for event in project.events if event.get("event_domain") == "vocal"
    ]
    assert vocal_records[0]["kind"] == "vocal_symbolic_note"
    assert vocal_records[0]["vocal_parameters"]["lyric"] == "あ"
    assert vocal_records[0]["vocal_parameters"]["phoneme"] == "a"
    assert (tmp_path / "rendered" / "stems" / "vocal_audio.wav").exists()
    assert session.verify_vocal_lock()


def test_vocal_audio_sample_rate_mismatch_is_rejected(
    source_score: Score, generation_config: GenerationConfig, tmp_path
):
    session = VocalProductionSession.from_vocal_score(source_score).with_accompaniment(
        config=generation_config, seed=31, counterline_policy="off"
    )
    vocal_path = write_wav(
        tmp_path / "wrong-rate.wav",
        np.zeros((128, 1), dtype=np.float32),
        44_100,
        16,
    )

    with pytest.raises(ValueError, match="no implicit resampling"):
        session.render_project(
            tmp_path / "invalid-rate",
            vocal_audio_path=vocal_path,
            include_midi=False,
        )


def test_vocal_production_cli_creates_and_develops_a_session(tmp_path, monkeypatch):
    from reawarp.cli_vocal_production import main

    hiro_path = tmp_path / "hiro.json"
    hiro_path.write_text(json.dumps(hiro_document(), ensure_ascii=False), encoding="utf-8")
    session_path = tmp_path / "song.session.json"
    developed_path = tmp_path / "song.developed.session.json"

    monkeypatch.setattr(
        "sys.argv",
        ["reawarp-vocal-production", "create", str(hiro_path), "--session", str(session_path)],
    )
    main()
    assert VocalProductionSession.load(session_path).verify_vocal_lock()

    monkeypatch.setattr(
        "sys.argv",
        [
            "reawarp-vocal-production",
            "develop",
            str(session_path),
            "--output",
            str(developed_path),
            "--seed",
            "42",
            "--counterline",
            "off",
        ],
    )
    main()
    developed = VocalProductionSession.load(developed_path)
    assert developed.has_accompaniment
    assert developed.verify_vocal_lock()


def test_vocal_production_cli_revision_requires_explicit_flag(tmp_path, monkeypatch):
    from reawarp.cli_vocal_production import main

    hiro_path = tmp_path / "hiro.json"
    hiro_path.write_text(json.dumps(hiro_document(), ensure_ascii=False), encoding="utf-8")
    revised_path = tmp_path / "hiro-revised.json"
    revised_document = hiro_document()
    revised_document["events"][0]["parameters"]["lyric"] = "い"
    revised_document["events"][0]["parameters"]["phoneme"] = "i"
    revised_path.write_text(
        json.dumps(revised_document, ensure_ascii=False), encoding="utf-8"
    )
    session_path = tmp_path / "song.session.json"
    output = tmp_path / "revision.session.json"
    VocalProductionSession.from_hiro_file(hiro_path).save(session_path)

    monkeypatch.setattr(
        "sys.argv",
        [
            "reawarp-vocal-production",
            "revise",
            str(session_path),
            str(revised_path),
            "--output",
            str(output),
        ],
    )
    with pytest.raises(ValueError, match="confirm_vocal_edit=True"):
        main()
    assert not output.exists()

    monkeypatch.setattr(
        "sys.argv",
        [
            "reawarp-vocal-production",
            "revise",
            str(session_path),
            str(revised_path),
            "--output",
            str(output),
            "--confirm-vocal-edit",
        ],
    )
    main()
    revised_session = VocalProductionSession.load(output)
    assert revised_session.verify_vocal_lock()
    assert revised_session.vocal_score.events[0].parameters["phoneme"] == "i"



def test_7_8_score_planner_uses_sixteen_cells_per_hiro_bar(
    generation_config: GenerationConfig,
):
    from reawarp.core.score_generation import build_score_generation_plan
    from reawarp.score.planner import score_to_legacy_grid_events

    config = replace(
        generation_config,
        bpm=120,
        duration=8.0,
        meter_numerator=7,
        meter_denominator=8,
    )
    plan = build_score_generation_plan(config)
    score = plan.score
    grid_events = [
        event for event in score.events if "step" in event.parameters
    ]

    assert score.meter_map.at(0).bar_length_beats == Fraction(7, 2)
    assert grid_events
    for event in grid_events:
        expected = Fraction(int(event.parameters["step"]) * 7, 32)
        assert event.onset_beats == expected
    projected = score_to_legacy_grid_events(score)
    assert projected
    assert all(record["step"] >= 0 for records in projected.values() for record in records)



def test_hiro_melody_voice_id_does_not_mask_namespaced_reawarp_melody(
    generation_config: GenerationConfig,
):
    from reawarp.score.events import MusicalEvent

    vocal = Score.from_hiro_interchange(hiro_document(voice_id="melody"))
    reawarp_note = MusicalEvent(
        event_id="reawarp-accompaniment-melody-0001",
        voice_id="reawarp_melody",
        onset_beats=Fraction(0),
        duration_beats=Fraction(1, 2),
        kind="note",
        pitch=72.0,
        velocity=0.4,
        parameters={"reawarp_voice_role": "melody"},
        tags=("accompaniment",),
    )
    combined = replace(vocal, events=(*vocal.events, reawarp_note))
    result = ReawarpEngine().render_score(
        combined,
        frame_count=16_000,
        config=replace(generation_config, duration=5.0),
    )

    assert "reawarp_melody" in result.stems
    assert "melody" not in result.stems
    assert result.performance["rendered_event_count"] == 1


def test_hiro_production_page_exposes_locked_lane_and_revision_confirmation(
    source_score: Score, generation_config: GenerationConfig
):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from reawarp.ui.pages.vocal_production import VocalProductionPage

    application = QApplication.instance() or QApplication([])
    page = VocalProductionPage()
    session = VocalProductionSession.from_vocal_score(source_score)
    page.set_session(session, source_name="fixture.hiro.json")

    source_vocals = vocal_events(source_score)
    assert page.vocal_lane.rowCount() == len(source_vocals)
    assert page.vocal_lane.item(0, 4).text() == "a"
    assert page.vocal_lane.item(1, 4).text() == "っ"
    assert not page.vocal_lane.editTriggers()
    assert "LOCKED HIRO LANE" in page.lane_state.text()
    assert session.vocal_fingerprint in page.fingerprint.text()
    assert "NO SOURCE REVISION ACCEPTED" in page.revision_status.text()
    assert page.develop_button.isEnabled()

    page.revision_path.setText("revised.hiro.json")
    assert not page.accept_revision_button.isEnabled()
    page.confirm_revision.setChecked(True)
    assert page.accept_revision_button.isEnabled()

    developed = session.with_accompaniment(
        config=generation_config,
        seed=7318,
        counterline_policy="answer_gaps",
    )
    page.set_session(developed, source_name="fixture.hiro.json")
    assert page.accompaniment_layers.count() > 0
    assert page.render_button.isEnabled()
    assert "ANSWER GAPS" in page.layer_summary.text()
    assert "ACCOMPANIMENT SHA-256" in page.accompaniment_fingerprint.text()
    assert developed.vocal_fingerprint in page.accompaniment_fingerprint.text()
    page.vocal_audio_path.setText("old-source-vocal.wav")
    revised_source = replace(
        source_score,
        events=(
            replace(
                source_score.events[0],
                parameters={**source_score.events[0].parameters, "phoneme": "i"},
            ),
            *source_score.events[1:],
        ),
    )
    revised_session = developed.accept_vocal_revision(
        revised_source, confirm_vocal_edit=True, reason="phoneme revision"
    )
    page.set_session(revised_session, source_name="revised.hiro.json")
    assert not page.vocal_audio_path.text(), "stale vocal WAV must be cleared on source revision"
    assert page.accompaniment_layers.count() == 0
    assert "ACCOMPANIMENT INVALIDATED" in page.revision_status.text()
    assert not page.audition_button.isEnabled()
    page.close()
    application.processEvents()
