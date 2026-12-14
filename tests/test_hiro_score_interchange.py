from __future__ import annotations

import json
from fractions import Fraction

import numpy as np
import pytest

from reawarp.score import (
    HIRO_INTERCHANGE_FORMAT,
    HIRO_INTERCHANGE_SCHEMA_VERSION,
    MusicalEvent,
    Score,
    ScoreRenderer,
    is_vocal_event,
    load_hiro_interchange,
    score_from_hiro_interchange,
    vocal_events,
    vocal_sections,
    vocal_voice_ids,
)


def hiro_document():
    return {
        "format": HIRO_INTERCHANGE_FORMAT,
        "schema_version": HIRO_INTERCHANGE_SCHEMA_VERSION,
        "title": "声の断片",
        "timebase": {
            "unit": "quarter_note_beats",
            "source_resolution": 480,
            "meter": {
                "numerator": 7,
                "denominator": 8,
                "ticks_per_meter_beat": 240,
            },
        },
        "tempo_map": [
            {"at_beats": "0", "bpm": 120, "interpolation_to_next": "step"},
            {"at_beats": "8", "bpm": 137, "interpolation_to_next": "step"},
        ],
        "key_signature": "D minor",
        "voices": [{"voice_id": "vocal", "role": "lead_vocal", "language": "ja"}],
        "events": [
            {
                "event_id": "hiro-000000",
                "voice_id": "vocal",
                "onset_beats": "0",
                "duration_beats": "1/2",
                "kind": "note",
                "pitch": 60.5,
                "velocity": 96 / 127,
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
                "voice_id": "vocal",
                "onset_beats": "1/2",
                "duration_beats": "3/8",
                "kind": "note",
                "pitch": 60,
                "velocity": 80 / 127,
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
                "end_beats": "7/8",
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


def test_hiro_interchange_import_maps_exact_score_time_and_vocal_metadata():
    score = score_from_hiro_interchange(hiro_document())

    assert score.title == "声の断片"
    assert score.ppq == 480
    assert score.tempo_map.bpm_at(0) == 120
    assert score.tempo_map.bpm_at(8) == 137
    assert score.meter_map.at(0).numerator == 7
    assert score.meter_map.at(0).denominator == 8

    first, geminate = vocal_events(score)
    assert first.onset_beats == Fraction(0)
    assert first.duration_beats == Fraction(1, 2)
    assert first.pitch == 60.5
    assert first.parameters["lyric"] == "あ"
    assert first.parameters["phoneme"] == "a"
    assert first.parameters["accent"] is True
    assert first.parameters["section_id"] == "hiro-section-000"
    assert first.parameters["section_name"] == "Verse 1"
    assert first.parameters["section_family"] == "verse"
    assert first.parameters["section_role"] == "verse"
    assert first.parameters["vocal_role"] == "lead_vocal"
    assert first.parameters["vocal_language"] == "ja"
    assert geminate.onset_beats == Fraction(1, 2)
    assert geminate.duration_beats == Fraction(3, 8)
    assert geminate.articulation == "staccato"
    assert is_vocal_event(first)
    assert vocal_voice_ids(score) == ("vocal",)
    assert vocal_sections(score)[0]["name"] == "Verse 1"


def test_score_classmethod_and_file_loader_use_the_same_adapter(tmp_path):
    document = hiro_document()
    direct = Score.from_hiro_interchange(document)
    source = tmp_path / "hiro-score.json"
    source.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")

    loaded = Score.from_hiro_file(source)
    loaded_by_helper = load_hiro_interchange(source)

    assert loaded.to_dict() == direct.to_dict()
    assert loaded_by_helper.to_dict() == direct.to_dict()


def test_imported_vocal_events_round_trip_through_native_score_json(tmp_path):
    score = score_from_hiro_interchange(hiro_document())
    path = score.save(tmp_path / "reawarp-score.json")
    restored = Score.load(path)

    assert restored.to_dict() == score.to_dict()
    assert [event.parameters["phoneme"] for event in vocal_events(restored)] == [
        "a", "っ"
    ]


def test_vocal_lyric_metadata_survives_reawarp_midi_round_trip(tmp_path):
    score = score_from_hiro_interchange(hiro_document())
    midi_path = score.export_midi(tmp_path / "hiro-vocal.mid")

    restored = Score.from_midi(midi_path)
    events = vocal_events(restored)

    assert [event.parameters["lyric"] for event in events] == ["あ", "っ"]
    assert [event.parameters["phoneme"] for event in events] == ["a", "っ"]
    assert [event.pitch for event in events] == [60.5, 60.0]
    assert vocal_voice_ids(restored) == ("vocal",)


def test_hiro_import_cli_writes_a_native_reawarp_score(tmp_path, monkeypatch):
    from reawarp.cli_hiro import main

    source = tmp_path / "hiro.json"
    output = tmp_path / "reawarp.json"
    source.write_text(json.dumps(hiro_document(), ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        ["reawarp-import-hiro", str(source), "--output", str(output)],
    )

    main()
    imported = Score.load(output)

    assert len(vocal_events(imported)) == 2
    assert imported.metadata["source_application"] == "hiro-ust"


def test_vocal_events_are_not_sent_to_generic_instrument_fallback():
    score = score_from_hiro_interchange(hiro_document())
    called = []

    def generic_note_renderer(scheduled, sample_rate, controls):
        called.append(scheduled.event.event_id)
        return np.zeros(scheduled.duration_frames, dtype=np.float32)

    result = ScoreRenderer().render(
        score,
        8_000,
        voice_renderers={"note": generic_note_renderer},
    )

    assert len(result.schedule) == 2
    assert result.stems == {}
    assert result.performance["rendered_event_count"] == 0
    assert called == []


def test_vocal_events_can_use_an_explicit_vocal_renderer():
    score = score_from_hiro_interchange(hiro_document())
    called = []

    def vocal_renderer(scheduled, sample_rate, controls):
        called.append(scheduled.event.event_id)
        return np.full(scheduled.duration_frames, 0.1, dtype=np.float32)

    result = ScoreRenderer().render(
        score,
        8_000,
        voice_renderers={"vocal": vocal_renderer},
    )

    assert called == ["hiro-000000", "hiro-000001"]
    assert "vocal" in result.stems
    assert np.any(result.stems["vocal"])


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda data: data.update(format="unknown"), "format"),
        (lambda data: data.update(schema_version=99), "schema"),
        (lambda data: data["events"][0].update(duration_beats="0"), "positive"),
        (lambda data: data["events"][0].update(voice_id="missing"), "unknown voice"),
        (lambda data: data["events"][0].update(kind="grain"), "not a vocal note"),
    ],
)
def test_hiro_interchange_rejects_invalid_contracts(mutate, message):
    document = hiro_document()
    mutate(document)
    with pytest.raises(ValueError, match=message):
        score_from_hiro_interchange(document)


def test_vocal_marker_is_explicit_and_does_not_match_an_instrument_note():
    instrument = MusicalEvent(
        event_id="synth-note",
        voice_id="melody",
        onset_beats=0,
        duration_beats=1,
        kind="note",
        pitch=60,
    )
    assert not is_vocal_event(instrument)
