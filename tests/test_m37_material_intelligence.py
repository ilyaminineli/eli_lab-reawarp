"""Regression coverage for M37 material-index provenance and retrieval evidence."""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np
import pytest

from reawarp.library import store as store_module
from reawarp.library.store import SampleLibrary


def _write_wave(path: Path, frequency: float = 220.0) -> Path:
    sample_rate = 22_050
    frames = np.arange(sample_rate // 2, dtype=np.float64)
    signal = (0.25 * np.sin(2.0 * np.pi * frequency * frames / sample_rate))
    pcm = np.asarray(np.clip(signal * 32767.0, -32768, 32767), dtype="<i2")
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(pcm.tobytes())
    return path


def _fake_analysis(path: Path, *, centroid: float = 1000.0):
    source_info = {
        "source_sample_rate": 22_050,
        "channels": 1,
        "analysis_sample_rate": 22_050,
        "frames": 11_025,
    }

    class Features:
        duration_seconds = 0.5

        def to_dict(self):
            return {
                "duration_seconds": 0.5,
                "spectral_centroid_hz": centroid,
                "spectral_rolloff85_hz": centroid * 2.0,
                "spectral_flatness": 0.2,
                "rms_dbfs": -12.0,
                "zero_crossing_rate": 0.1,
                "onset_density_per_second": 4.0,
                "onset_interval_cv": 0.2,
                "tempo_bpm": 120.0,
                "rhythm_histogram": [1.0] + [0.0] * 15,
                "analysis_backends": ["numpy"],
            }

    return source_info, Features()


def test_index_persists_versioned_analysis_provenance(tmp_path, monkeypatch):
    source = _write_wave(tmp_path / "kick.wav")
    monkeypatch.setattr(store_module, "analyze_audio_file", _fake_analysis)
    with SampleLibrary(":memory:") as library:
        asset = library.index_file(source, role="kick")
        provenance = asset.analysis_provenance
        assert provenance is not None
        assert provenance["schema_version"] == 1
        assert provenance["extractor"] == "reawarp.numpy"
        assert provenance["extractor_version"] == "1"
        assert provenance["analysis_sample_rate"] == 22_050
        assert provenance["source_sha256"] == asset.sha256
        assert provenance["analysis_backends"] == ["numpy"]


def test_unchanged_source_reuses_matching_cache(tmp_path, monkeypatch):
    source = _write_wave(tmp_path / "hat.wav")
    calls = []

    def analyse(path):
        calls.append(Path(path))
        return _fake_analysis(path)

    monkeypatch.setattr(store_module, "analyze_audio_file", analyse)
    with SampleLibrary(":memory:") as library:
        first = library.index_file(source)
        second = library.index_file(source, tags=("bright",))
        assert len(calls) == 1
        assert first.sha256 == second.sha256
        assert "bright" in second.tags


def test_extractor_version_change_invalidates_cache(tmp_path, monkeypatch):
    source = _write_wave(tmp_path / "snare.wav")
    calls = []

    def analyse(path):
        calls.append(Path(path))
        return _fake_analysis(path, centroid=1000.0 + 100.0 * len(calls))

    monkeypatch.setattr(store_module, "analyze_audio_file", analyse)
    with SampleLibrary(":memory:") as library:
        first = library.index_file(source)
        row = library._connection.execute(
            "SELECT metadata_json FROM assets WHERE asset_id = ?",
            (first.asset_id,),
        ).fetchone()
        metadata = json.loads(row["metadata_json"])
        metadata["analysis_provenance"]["extractor_version"] = "old-version"
        library._connection.execute(
            "UPDATE assets SET metadata_json = ? WHERE asset_id = ?",
            (json.dumps(metadata), first.asset_id),
        )
        library._connection.commit()

        refreshed = library.index_file(source)
        assert len(calls) == 2
        assert refreshed.features["spectral_centroid_hz"] == 1200.0
        assert refreshed.analysis_provenance["extractor_version"] == "1"


def test_legacy_cache_without_provenance_is_reanalysed(tmp_path, monkeypatch):
    source = _write_wave(tmp_path / "legacy.wav")
    monkeypatch.setattr(store_module, "analyze_audio_file", _fake_analysis)
    with SampleLibrary(":memory:") as library:
        original = library.index_file(source)
        library._connection.execute(
            "UPDATE assets SET metadata_json = '{}' WHERE asset_id = ?",
            (original.asset_id,),
        )
        library._connection.commit()
        calls = []

        def analyse(path):
            calls.append(Path(path))
            return _fake_analysis(path, centroid=1450.0)

        monkeypatch.setattr(store_module, "analyze_audio_file", analyse)
        refreshed = library.index_file(source)
        assert len(calls) == 1
        assert refreshed.features["spectral_centroid_hz"] == 1450.0
        assert refreshed.analysis_provenance is not None


def test_similarity_search_exposes_descriptor_evidence(tmp_path, monkeypatch):
    source_a = _write_wave(tmp_path / "reference.wav", 220.0)
    source_b = _write_wave(tmp_path / "candidate.wav", 330.0)
    monkeypatch.setattr(store_module, "analyze_audio_file", _fake_analysis)
    with SampleLibrary(":memory:") as library:
        reference = library.index_file(source_a)
        candidate = library.index_file(source_b)
        matches = library.search(similar_to=reference.asset_id)
        by_id = {item.asset_id: item for item in matches}
        assert by_id[reference.asset_id].similarity == pytest.approx(1.0)
        evidence = by_id[candidate.asset_id].retrieval_evidence
        assert evidence is not None
        assert evidence["method"] == "weighted_descriptor_distance"
        assert evidence["reference_asset_id"] == reference.asset_id
        assert evidence["interpretation"].startswith("descriptor proximity")
        assert evidence["dimensions"]["spectral_centroid_hz"] == 0.0
