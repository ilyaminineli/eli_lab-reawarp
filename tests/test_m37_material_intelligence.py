"""Regression coverage for M37 material-index provenance and retrieval evidence."""

from __future__ import annotations

import json
import hashlib
import sys
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from reawarp.library import features as feature_module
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
    with SampleLibrary(":memory:", analyzer=_fake_analysis) as library:
        asset = library.index_file(source, role="kick")
        provenance = asset.analysis_provenance
        assert provenance is not None
        assert provenance["schema_version"] == 1
        assert provenance["extractor"] == "reawarp.numpy"
        assert provenance["extractor_version"] == "2"
        assert provenance["analysis_sample_rate"] == 22_050
        assert provenance["analysis_config_sha256"] == feature_module.DEFAULT_ANALYSIS_CONFIG.fingerprint
        assert provenance["analysis_config"]["spectral_frame_length"] == 2_048
        assert provenance["analysis_config"]["spectral_hop_length"] == 1_024
        assert provenance["analysis_config"]["transient_threshold"] == 0.20
        assert provenance["available_backends"]["numpy"] == np.__version__
        assert "librosa" in provenance["available_backends"]
        assert provenance["source_sha256"] == asset.sha256
        assert provenance["analysis_backends"] == ["numpy"]


def test_unchanged_source_reuses_matching_cache(tmp_path, monkeypatch):
    source = _write_wave(tmp_path / "hat.wav")
    calls = []

    def analyse(path):
        calls.append(Path(path))
        return _fake_analysis(path)

    with SampleLibrary(":memory:", analyzer=analyse) as library:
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

    with SampleLibrary(":memory:", analyzer=analyse) as library:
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
        assert refreshed.analysis_provenance["extractor_version"] == "2"


def test_legacy_cache_without_provenance_is_reanalysed(tmp_path, monkeypatch):
    source = _write_wave(tmp_path / "legacy.wav")
    with SampleLibrary(":memory:", analyzer=_fake_analysis) as library:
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

        library._analyze_audio_file = analyse
        refreshed = library.index_file(source)
        assert len(calls) == 1
        assert refreshed.features["spectral_centroid_hz"] == 1450.0
        assert refreshed.analysis_provenance is not None


def test_similarity_search_exposes_descriptor_evidence(tmp_path, monkeypatch):
    source_a = _write_wave(tmp_path / "reference.wav", 220.0)
    source_b = _write_wave(tmp_path / "candidate.wav", 330.0)
    with SampleLibrary(":memory:", analyzer=_fake_analysis) as library:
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
        assert {
            "duration_seconds",
            "spectral_centroid_hz",
            "spectral_flatness",
            "spectral_rolloff85_hz",
            "rms_dbfs",
            "zero_crossing_rate",
            "onset_density_per_second",
            "onset_interval_cv",
            "rhythm_histogram_l1",
            "tempo_bpm",
        }.issubset(evidence["dimensions"])


def test_analysis_configuration_is_complete_and_fingerprint_stable():
    config = feature_module.DEFAULT_ANALYSIS_CONFIG
    payload = config.to_dict()
    required = {
        "schema_version",
        "extractor_id",
        "extractor_version",
        "analysis_sample_rate",
        "audio_reader_preference",
        "audio_decode_dtype",
        "audio_channel_mix",
        "audio_non_finite_policy",
        "audio_clip_policy",
        "audio_resampler_preference",
        "audio_target_length_policy",
        "scipy_resample_window",
        "scipy_resample_padtype",
        "scipy_edge_policy",
        "numpy_interpolation_policy",
        "spectral_frame_length",
        "spectral_hop_length",
        "spectral_max_frames",
        "spectral_window",
        "spectral_transform",
        "spectral_power_exponent",
        "spectral_rolloff_fraction",
        "spectral_epsilon",
        "spectral_short_clip_policy",
        "spectral_frame_selection",
        "spectral_flatness_excludes_dc",
        "energy_accumulation_dtype",
        "zero_crossing_definition",
        "transient_algorithm",
        "transient_window_shape",
        "transient_frame_count_policy",
        "transient_peak_policy",
        "transient_threshold",
        "transient_min_interval_ms",
        "transient_window_ms",
        "transient_hop_ms",
        "transient_silence_threshold",
        "transient_rms_epsilon",
        "transient_minimum_flux",
        "transient_minimum_window_samples",
        "transient_minimum_hop_samples",
        "amplitude_floor",
        "rhythm_interval_epsilon",
        "rhythm_min_interval_seconds",
        "rhythm_min_duration_seconds",
        "tempo_octave_fold",
        "tempo_estimator",
        "interval_cv_definition",
        "rhythm_phase_reference",
        "rhythm_histogram_normalization",
        "rhythm_histogram_bins",
        "rhythm_cycle_beats",
        "tempo_min_bpm",
        "tempo_max_bpm",
        "non_finite_audio_policy",
        "optional_librosa_enabled",
        "librosa_min_frames",
        "librosa_hpss_kernel_size",
        "librosa_hpss_power",
        "librosa_hpss_margin",
        "librosa_hpss_mask",
        "librosa_hpss_n_fft",
        "librosa_hpss_hop_length",
        "librosa_hpss_win_length",
        "librosa_hpss_window",
        "librosa_hpss_center",
        "librosa_hpss_pad_mode",
        "librosa_onset_fft_size",
        "librosa_onset_hop_length",
        "librosa_onset_lag",
        "librosa_onset_max_size",
        "librosa_onset_detrend",
        "librosa_onset_center",
        "librosa_onset_reference",
        "librosa_onset_aggregate",
        "librosa_onset_top_db",
        "librosa_mel_n_mels",
        "librosa_mel_fmin_hz",
        "librosa_mel_fmax_hz",
        "librosa_mel_power",
        "librosa_mel_htk",
        "librosa_mel_norm",
        "librosa_detect_wait",
        "librosa_detect_pre_max",
        "librosa_detect_post_max",
        "librosa_detect_pre_avg",
        "librosa_detect_post_avg",
        "librosa_detect_delta",
        "librosa_detect_sparse",
        "librosa_detect_normalize",
        "librosa_onset_backtrack",
        "optional_backend_failure_policy",
    }
    assert required.issubset(payload)
    assert len(config.fingerprint) == 64
    assert config.fingerprint == feature_module.AudioAnalysisConfig().fingerprint


def test_descriptor_configuration_change_invalidates_cache(tmp_path, monkeypatch):
    source = _write_wave(tmp_path / "configuration.wav")
    calls = []

    def analyse(path):
        calls.append(Path(path))
        return _fake_analysis(path, centroid=800.0 + 100.0 * len(calls))

    with SampleLibrary(":memory:", analyzer=analyse) as library:
        original = library.index_file(source)
        row = library._connection.execute(
            "SELECT metadata_json FROM assets WHERE asset_id = ?",
            (original.asset_id,),
        ).fetchone()
        metadata = json.loads(row["metadata_json"])
        metadata["analysis_provenance"]["analysis_config_sha256"] = "0" * 64
        library._connection.execute(
            "UPDATE assets SET metadata_json = ? WHERE asset_id = ?",
            (json.dumps(metadata), original.asset_id),
        )
        library._connection.commit()

        refreshed = library.index_file(source)
        assert len(calls) == 2
        assert refreshed.features["spectral_centroid_hz"] == 1000.0
        assert refreshed.analysis_provenance["analysis_config_sha256"] == (
            feature_module.DEFAULT_ANALYSIS_CONFIG.fingerprint
        )


def test_index_directory_indexes_mixed_assets_and_project_stems(tmp_path, monkeypatch):
    root = tmp_path / "mixed-library"
    root.mkdir()
    loose = _write_wave(root / "loose.wav")
    nested_dir = root / "field-recordings"
    nested_dir.mkdir()
    nested = _write_wave(nested_dir / "field.wav")

    project_dir = root / "project-export"
    stems_dir = project_dir / "stems"
    stems_dir.mkdir(parents=True)
    stem = _write_wave(stems_dir / "lead.wav")
    # Project-owned audio not listed as a stem must not be double-indexed.
    _write_wave(project_dir / "unlisted.wav")
    (project_dir / "project.json").write_text(
        json.dumps({"config": {"seed": 17}, "metadata": {}, "stems": ["lead"]}),
        encoding="utf-8",
    )

    with SampleLibrary(":memory:", analyzer=_fake_analysis) as library:
        report = library.index_directory(root)
        assert report["projects_indexed"] == 1
        assert report["assets_indexed"] == 3
        assert report["errors"] == []
        # index_directory reports aggregate counts; verify canonical source paths.
        assets = library._connection.execute(
            "SELECT path, role, asset_type FROM assets ORDER BY path"
        ).fetchall()
        paths = {Path(row["path"]) for row in assets}
        assert {loose.resolve(), nested.resolve(), stem.resolve()} == paths
        assert project_dir.joinpath("unlisted.wav").resolve() not in paths
        assert any(row["role"] == "lead" and row["asset_type"] == "stem" for row in assets)


def test_index_sample_corpus_preserves_bundled_and_iro_manifest_identity(
    tmp_path, monkeypatch
):
    root = tmp_path / "samples"
    drums = root / "Drums"
    iro_folder = root / "Iro" / "sound-fx-211"
    drums.mkdir(parents=True)
    iro_folder.mkdir(parents=True)
    bundled = _write_wave(drums / "kick.wav")
    iro_audio = _write_wave(iro_folder / "texture.wav")
    iro_record = SimpleNamespace(
        path=iro_audio.resolve(),
        asset_id="sound-fx-211:texture.wav",
        role="event_texture",
        family="metallic_swarm",
        pack="sound-fx-211",
        articulation="granulated",
        seed=211,
        midi_note=None,
        source_feature_index=9,
        metadata={"source_asset": "fixture", "transformation": "grain"},
    )
    with SampleLibrary(
        ":memory:",
        analyzer=_fake_analysis,
        iro_asset_loader=lambda: [iro_record],
    ) as library:
        report = library.index_sample_corpus(root)
        assert report["discovered"] == 2
        assert report["indexed"] == 2
        assert report["errors"] == []
        assets = {
            Path(row["path"]): library.get_asset(row["asset_id"])
            for row in library._connection.execute(
                "SELECT path, asset_id FROM assets"
            ).fetchall()
        }
        kick_asset = assets[bundled.resolve()]
        iro_asset = assets[iro_audio.resolve()]
        assert kick_asset.role == "kick"
        assert "samples-corpus" in kick_asset.tags
        assert iro_asset.role == "event_texture"
        assert "pack-sound-fx-211" in iro_asset.tags
        assert "family-metallic_swarm" in iro_asset.tags
        assert iro_asset.metadata["pack"] == "sound-fx-211"
        assert iro_asset.metadata["family"] == "metallic_swarm"
        assert iro_asset.metadata["articulation"] == "granulated"
        assert iro_asset.metadata["iro_asset_id"] == iro_record.asset_id
        assert iro_asset.metadata["iro_source_feature_index"] == 9


def test_library_evidence_formatter_explains_descriptor_proximity():
    from types import SimpleNamespace

    from reawarp.ui.pages.library import LibraryPage

    asset = SimpleNamespace(
        similarity=0.82,
        retrieval_evidence={
            "distance": 0.2195,
            "dimensions": {
                "duration_seconds": 0.12,
                "spectral_centroid_hz": 230.0,
                "tempo_bpm": 4.0,
            },
        },
        analysis_provenance={
            "extractor": "reawarp.numpy",
            "extractor_version": "2",
            "analysis_config_sha256": "a" * 64,
            "analysis_backends": ["numpy"],
            "backend_versions": {"numpy": "2.0"},
        },
        features={
            "analysis_io": {
                "decoder": "soundfile",
                "decoder_version": "0.12.1",
                "resampler": "scipy.signal.resample_poly",
                "resampler_version": "1.11.4",
                "source_sample_rate": 44_100,
                "target_sample_rate": 22_050,
            }
        },
    )
    text = LibraryPage._asset_evidence_text(asset)
    assert "DESCRIPTOR PROXIMITY" in text
    assert "not material identity" in text
    assert "or artistic quality" in text
    assert "centroid: Δ 230.000 Hz" in text
    assert "tempo: Δ 4.000 BPM" in text
    assert "config aaaaaaaaaaaa" in text
    assert "SOURCE IO" in text
    assert "\n" in text
    assert "\\n" not in text
    assert "soundfile 0.12.1" in text
    assert "scipy.signal.resample_poly 1.11.4" in text


def test_optional_backend_installation_invalidates_numpy_only_cache(
    tmp_path, monkeypatch
):
    source = _write_wave(tmp_path / "optional-backend.wav")
    calls = []
    librosa_version = None

    def analyse(path):
        calls.append(Path(path))
        return _fake_analysis(path)

    def provenance_provider(*args, **kwargs):
        result = feature_module.analysis_provenance_for(*args, **kwargs)
        if librosa_version is not None:
            result["available_backends"]["librosa"] = librosa_version
        return result

    with SampleLibrary(
        ":memory:",
        analyzer=analyse,
        provenance_provider=provenance_provider,
    ) as library:
        first = library.index_file(source)
        assert first.analysis_provenance["available_backends"]["librosa"] is None

        librosa_version = "0.10.test"
        refreshed = library.index_file(source)

        assert len(calls) == 2
        assert refreshed.analysis_provenance["available_backends"]["librosa"] == (
            "0.10.test"
        )


def test_analysis_records_decoder_and_resampler_provenance(tmp_path):
    source = _write_wave(tmp_path / "io-provenance.wav")
    info, features = feature_module.analyze_audio_file(source)
    assert info["source_sample_rate"] == 22_050
    assert features.analysis_io["source_sample_rate"] == 22_050
    assert features.analysis_io["target_sample_rate"] == 22_050
    assert features.analysis_io["decoder"] in {"soundfile", "wave_pcm"}
    assert features.analysis_io["resampler"] == "none"
    assert features.analysis_io["channel_mix"] == "arithmetic_mean_across_channels"
    assert features.analysis_io["decode_dtype"] == "float32"
    assert features.analysis_io["output_frames"] == features.frames


def test_decoder_version_change_invalidates_descriptor_cache(tmp_path):
    source = _write_wave(tmp_path / "decoder-version.wav")
    calls = []
    decoder_version = None

    def analyse(path):
        calls.append(Path(path))
        return _fake_analysis(path)

    def provenance_provider(*args, **kwargs):
        result = feature_module.analysis_provenance_for(*args, **kwargs)
        if decoder_version is not None:
            result["analysis_io_backends"]["decoder_version"] = decoder_version
        return result

    with SampleLibrary(
        ":memory:",
        analyzer=analyse,
        provenance_provider=provenance_provider,
    ) as library:
        first = library.index_file(source)
        decoder_version = "changed-test-version"
        refreshed = library.index_file(source)
        assert len(calls) == 2
        assert refreshed.analysis_provenance["analysis_io_backends"][
            "decoder_version"
        ] == "changed-test-version"


def test_resample_provenance_records_selected_backend(tmp_path):
    from reawarp.samples.io import read_sample_with_info

    source = tmp_path / "resample.wav"
    sample_rate = 44_100
    frames = np.arange(sample_rate // 4, dtype=np.float64)
    signal = 0.2 * np.sin(2.0 * np.pi * 330.0 * frames / sample_rate)
    pcm = np.asarray(np.clip(signal * 32767.0, -32768, 32767), dtype="<i2")
    with wave.open(str(source), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(pcm.tobytes())

    audio, provenance = read_sample_with_info(source, 22_050)
    assert len(audio) == round((sample_rate // 4) * 22_050 / sample_rate)
    assert provenance["source_sample_rate"] == 44_100
    assert provenance["target_sample_rate"] == 22_050
    assert provenance["resampler"] in {
        "scipy.signal.resample_poly",
        "numpy.interp",
    }
    assert provenance["resampler_version"] is not None
    assert provenance["output_frames"] == len(audio)


def test_optional_librosa_backend_uses_010_compatible_onset_signature(
    tmp_path, monkeypatch
):
    source = _write_wave(tmp_path / "librosa-compatible.wav")
    calls = {}

    def hpss(audio, **kwargs):
        calls["hpss"] = kwargs
        return audio.copy(), (audio * 0.5).astype(np.float32)

    # Match the public librosa 0.10 onset_strength signature: top_db is not
    # an explicit parameter and any extra kwargs are forwarded to the feature
    # function (melspectrogram), which would reject an unknown top_db keyword.
    def onset_strength(
        *,
        y=None,
        sr=22_050,
        S=None,
        lag=1,
        max_size=1,
        ref=None,
        detrend=False,
        center=True,
        feature=None,
        aggregate=None,
        **kwargs,
    ):
        calls["onset_strength"] = {
            "sr": sr,
            "lag": lag,
            "max_size": max_size,
            "ref": ref,
            "detrend": detrend,
            "center": center,
            "aggregate": aggregate,
            "feature_kwargs": kwargs,
        }
        return np.ones(32, dtype=np.float32)

    def onset_detect(
        *,
        y=None,
        sr=22_050,
        onset_envelope=None,
        hop_length=512,
        backtrack=False,
        energy=None,
        units="frames",
        normalize=True,
        sparse=True,
        **kwargs,
    ):
        calls["onset_detect"] = {
            "sr": sr,
            "hop_length": hop_length,
            "backtrack": backtrack,
            "units": units,
            "normalize": normalize,
            "sparse": sparse,
            "peak_pick": kwargs,
        }
        return np.asarray([2, 8], dtype=int)

    fake_librosa = SimpleNamespace(
        effects=SimpleNamespace(hpss=hpss),
        onset=SimpleNamespace(
            onset_strength=onset_strength,
            onset_detect=onset_detect,
        ),
    )
    monkeypatch.setitem(sys.modules, "librosa", fake_librosa)

    _, features = feature_module.analyze_audio_file(source)
    assert "librosa_hpss_onset" in features.analysis_backends
    assert features.harmonic_rms is not None
    assert features.percussive_rms is not None
    assert features.librosa_onset_density is not None

    hpss_kwargs = calls["hpss"]
    assert hpss_kwargs["n_fft"] == 2_048
    assert hpss_kwargs["hop_length"] == 512
    onset_kwargs = calls["onset_strength"]
    assert onset_kwargs["max_size"] == 3
    assert onset_kwargs["ref"] is None
    assert onset_kwargs["feature_kwargs"]["n_mels"] == 128
    assert "top_db" not in onset_kwargs["feature_kwargs"]
    detect_kwargs = calls["onset_detect"]
    assert detect_kwargs["units"] == "frames"
    assert detect_kwargs["peak_pick"]["pre_avg"] == 4
    assert detect_kwargs["peak_pick"]["post_avg"] == 5


def test_index_sample_corpus_reports_manifest_payload_availability_separately(
    tmp_path,
):
    root = tmp_path / "samples"
    (root / "Drums").mkdir(parents=True)
    (root / "Iro" / "sound-fx-211").mkdir(parents=True)
    (root / "Iro" / "sound-lab-211").mkdir(parents=True)
    _write_wave(root / "Drums" / "kick.wav")
    available_iro = _write_wave(root / "Iro" / "sound-fx-211" / "present.wav")
    mismatched_iro = _write_wave(root / "Iro" / "sound-fx-211" / "mismatch.wav")
    unverified_iro = _write_wave(root / "Iro" / "sound-lab-211" / "unverified.wav")
    missing_hashed = root / "Iro" / "sound-fx-211" / "missing-hashed.wav"
    missing_unhashed = root / "Iro" / "sound-lab-211" / "missing-no-hash.wav"

    def record(path, *, sha256):
        relative = path.relative_to(root).as_posix()
        return SimpleNamespace(
            path=path,
            asset_id=f"fixture:{relative}",
            relative_path=relative,
            role="event_texture",
            family="fixture-family",
            pack="fixture-pack",
            articulation="granulated",
            sha256=sha256,
            seed=211,
            midi_note=None,
            source_feature_index=None,
            metadata={},
        )

    expected_match = hashlib.sha256(available_iro.read_bytes()).hexdigest()
    manifests = [
        record(available_iro, sha256=expected_match),
        record(mismatched_iro, sha256="f" * 64),
        record(unverified_iro, sha256=""),
        record(missing_hashed, sha256="b" * 64),
        record(missing_unhashed, sha256=""),
    ]
    with SampleLibrary(
        ":memory:",
        analyzer=_fake_analysis,
        iro_asset_loader=lambda: manifests,
    ) as library:
        report = library.index_sample_corpus(root)

    assert report["discovered"] == 4
    assert report["indexed"] == 4
    assert report["errors"] == []
    assert report["manifest_records"] == 5
    assert report["manifest_assets"] == 5
    assert report["manifest_available"] == 3
    assert report["manifest_indexed"] == 3
    assert report["manifest_missing"] == [
        "Iro/sound-fx-211/missing-hashed.wav",
        "Iro/sound-lab-211/missing-no-hash.wav",
    ]
    assert report["manifest_missing_with_sha256"] == [
        "Iro/sound-fx-211/missing-hashed.wav"
    ]
    assert report["manifest_missing_without_sha256"] == [
        "Iro/sound-lab-211/missing-no-hash.wav"
    ]
    assert report["manifest_available_unindexed"] == []
    assert report["manifest_hash_verified"] == [
        "Iro/sound-fx-211/present.wav"
    ]
    assert report["manifest_hash_mismatched"] == [
        "Iro/sound-fx-211/mismatch.wav"
    ]
    assert report["manifest_hash_unverified"] == [
        "Iro/sound-lab-211/unverified.wav"
    ]
    assert report["manifest_hash_errors"] == []


def test_m37_benchmark_labels_manifest_metadata_separately_from_audio():
    from scripts.benchmark_library_m37 import _iro_manifest_availability

    summary = _iro_manifest_availability(
        {
            "manifest_records": 3,
            "manifest_assets": 3,
            "manifest_available": 1,
            "manifest_indexed": 1,
            "manifest_missing": ["a.wav", "b.wav"],
            "manifest_missing_with_sha256": ["a.wav"],
            "manifest_missing_without_sha256": ["b.wav"],
            "manifest_available_unindexed": [],
            "manifest_hash_verified": ["match.wav"],
            "manifest_hash_mismatched": ["mismatch.wav"],
            "manifest_hash_unverified": ["unverified.wav"],
            "manifest_hash_errors": [],
        }
    )

    assert summary["records"] == 3
    assert summary["unique_payload_paths"] == 3
    assert summary["payloads_available"] == 1
    assert summary["payloads_indexed"] == 1
    assert summary["payloads_missing"] == 2
    assert summary["missing_with_expected_sha256"] == 1
    assert summary["missing_without_expected_sha256"] == 1
    assert summary["hash_verified"] == 1
    assert summary["hash_mismatched"] == 1
    assert summary["hash_unverified"] == 1
    assert summary["hash_error_count"] == 0
    assert summary["hash_errors"] == []
    assert "not proof" in summary["interpretation"]
