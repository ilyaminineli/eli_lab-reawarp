import json

import numpy as np
import pytest

from reawarp.composition.break_lab import (
    _level_match,
    measure_level,
    run_source_break_listening_lab,
)
from reawarp.export.wav import write_wav


def _break_audio(sample_rate=8_000):
    audio = np.zeros(sample_rate * 2, dtype=np.float32)
    for index, start in enumerate((300, 1250, 2200, 3150, 4100, 5050, 6000, 6950, 7900, 8850, 9800, 10750, 11700, 12650, 13600, 14550)):
        count = 180
        t = np.arange(count, dtype=np.float32) / sample_rate
        audio[start:start + count] = (
            0.68 * np.sin(2 * np.pi * (140 + 17 * index) * t)
        )
    return audio


def test_active_rms_ignores_intentional_silence_for_level_matching():
    source = _break_audio()
    with_gap = np.concatenate(
        (source[:len(source) // 2], np.zeros(2_000), source[len(source) // 2:]))
    source_metrics = measure_level(source)
    gap_metrics = measure_level(with_gap)

    assert abs(source_metrics.active_rms_dbfs -
               gap_metrics.active_rms_dbfs) < 0.05
    assert gap_metrics.active_frames == source_metrics.active_frames


def test_level_match_targets_source_active_rms_and_respects_peak_ceiling():
    source = _break_audio() * 1.8
    variant = np.concatenate((source[:4000], np.zeros(500), source[4000:]))
    reference, matched, reports = _level_match(
        source,
        {"variant": variant},
        peak_ceiling_dbfs=-1.0,
        max_makeup_gain_db=12.0,
        gate_db=-48.0,
    )

    assert np.max(np.abs(reference)) <= 10 ** (-1.0 / 20.0) + 1e-6
    assert np.max(np.abs(matched["variant"])) <= 10 ** (-1.0 / 20.0) + 1e-6
    assert abs(reports["variant"]["level_delta_db"]) < 0.05
    assert reports["variant"]["match_status"] == "matched"


def test_silent_source_is_rejected_for_active_level_matching():
    with pytest.raises(ValueError, match="source audio is silent"):
        _level_match(
            np.zeros(100, dtype=np.float32),
            {"variant": np.zeros(100, dtype=np.float32)},
            peak_ceiling_dbfs=-1.0,
            max_makeup_gain_db=12.0,
            gate_db=-48.0,
        )


def test_lab_renders_five_wavs_manifest_and_visual_report(tmp_path):
    source = _break_audio()
    source_path = tmp_path / "test_break.wav"
    write_wav(source_path, source, 8_000, bit_depth=24)
    output_dir = tmp_path / "lab"

    result = run_source_break_listening_lab(
        source_path,
        output_dir,
        seed=4312,
        threshold=0.18,
        min_interval_ms=28,
        gap_ms=18,
        bit_depth=24,
    )

    assert result["fragment_count"] >= 4
    assert len(result["tracks"]) == 6
    assert result["report_path"].is_file()
    assert result["manifest_path"].is_file()
    for filename in (
        "source_reference.wav",
        "01_cutup.wav",
        "02_fracture.wav",
        "03_stutter_return.wav",
        "04_reverse_call.wav",
        "05_cutup_crossfade.wav",
    ):
        assert (output_dir / filename).is_file()

    manifest = json.loads(result["manifest_path"].read_text(encoding="utf-8"))
    report = result["report_path"].read_text(encoding="utf-8")
    assert manifest["format"] == "eli_lab_reawarp_source_break_listening_lab"
    assert manifest["source"]["fingerprint"] == result["source_fingerprint"]
    assert len(manifest["fragments"]) == result["fragment_count"]
    assert all("waveform" not in track for track in manifest["tracks"])
    assert all("recipe" in track for track in manifest["tracks"][1:])
    cutup = manifest["tracks"][1]
    handoff = manifest["tracks"][5]
    assert handoff["mode"] == "cutup_crossfade"
    assert len(handoff["transitions"]) == len(handoff["lineage"]) - 1
    assert all(item["curve"] ==
               "equal_power" for item in handoff["transitions"])
    assert [
        item["fragment_id"] for item in cutup["lineage"]
    ] == [
        item["fragment_id"] for item in handoff["lineage"]
    ]
    assert "Source Break Listening Lab" in report
    assert "Equal-power handoffs" in report
    assert "Export listening notes" in report
    assert "output_start_frame" in report
    assert "source_reference.wav" in report


def test_lab_preserves_bundled_source_catalog_identity_in_manifest_and_report(tmp_path):
    source_path = tmp_path / "catalogued.wav"
    write_wav(source_path, _break_audio(), 8_000, bit_depth=24)
    catalog = {
        "collection": "samples/Breaks",
        "family": "org_2",
        "variant": 7,
        "relative_path": "Breaks/org_2/org_2_7.wav",
    }

    result = run_source_break_listening_lab(
        source_path,
        tmp_path / "catalogued-lab",
        seed=4312,
        source_catalog=catalog,
    )
    manifest = json.loads(result["manifest_path"].read_text(encoding="utf-8"))
    report = result["report_path"].read_text(encoding="utf-8")

    assert manifest["source"]["catalog"] == catalog
    assert "Break family" in report
    assert '"family":"org_2"' in report
    assert 'metaPairs.splice(1,0,["Break family"' in report
    assert 'padStart(2,"0")' in report


def test_lab_rejects_non_wav_input_and_invalid_settings(tmp_path):
    source_path = tmp_path / "not_audio.mp3"
    source_path.write_bytes(b"not wav")

    with pytest.raises(ValueError, match="WAV files only"):
        run_source_break_listening_lab(source_path, tmp_path / "out")

    wav_path = tmp_path / "silent.wav"
    write_wav(wav_path, np.zeros(1000, dtype=np.float32), 8_000)
    with pytest.raises(ValueError, match="silent"):
        run_source_break_listening_lab(wav_path, tmp_path / "silent-out")


def test_report_exposes_a_b_fragment_audition_switching_and_loop_controls(tmp_path):
    source_path = tmp_path / "ab_source.wav"
    write_wav(source_path, _break_audio(), 8_000, bit_depth=24)
    result = run_source_break_listening_lab(
        source_path,
        tmp_path / "ab-lab",
        seed=4312,
    )
    report = result["report_path"].read_text(encoding="utf-8")

    assert "Focused A/B fragment audition" in report
    assert 'id="ab-variant"' in report
    assert 'id="ab-fragment"' in report
    assert 'id="ab-play-a"' in report
    assert 'id="ab-play-b"' in report
    assert 'id="ab-switch"' in report
    assert 'id="ab-loop"' in report
    assert 'id="ab-position"' in report
    assert 'function playABSide(side,normalizedPosition)' in report
    assert 'source_start_frame' in report
    assert 'output_start_frame' in report
    assert 'chip.addEventListener("click"' in report
    assert 'abPlayer.currentTime=(abRegion.start+' in report


def test_lab_rerun_with_same_source_and_seed_reproduces_manifest(tmp_path):
    source_path = tmp_path / "repeatable.wav"
    write_wav(source_path, _break_audio(), 8_000, bit_depth=24)

    first = run_source_break_listening_lab(
        source_path, tmp_path / "first", seed="repeatable-experiment"
    )
    second = run_source_break_listening_lab(
        source_path, tmp_path / "second", seed="repeatable-experiment"
    )

    first_manifest = json.loads(
        first["manifest_path"].read_text(encoding="utf-8"))
    second_manifest = json.loads(
        second["manifest_path"].read_text(encoding="utf-8"))
    assert first_manifest == second_manifest
    assert [track["recipe"] for track in first["tracks"][1:]] == [
        track["recipe"] for track in second["tracks"][1:]
    ]


def test_variant_manifest_lists_all_four_gesture_modes_in_fixed_order(tmp_path):
    source_path = tmp_path / "ordered.wav"
    write_wav(source_path, _break_audio(), 8_000, bit_depth=24)
    result = run_source_break_listening_lab(
        source_path, tmp_path / "ordered-lab", seed=55
    )
    manifest = json.loads(result["manifest_path"].read_text(encoding="utf-8"))

    assert [track["mode"] for track in manifest["tracks"]] == [
        "source_reference",
        "cutup",
        "fracture",
        "stutter_return",
        "reverse_call",
        "cutup_crossfade",
    ]
    assert all(track["lineage"] for track in result["tracks"][1:])
