"""M37-A2 Library UI tests for contextual retrieval evidence."""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

import numpy as np
from PySide6.QtWidgets import QApplication

from reawarp.ui.pages import library as library_module
from reawarp.ui.pages.library import LibraryPage


def _app():
    return QApplication.instance() or QApplication([])


def _asset(*, retrieval_evidence=None, similarity=None):
    return SimpleNamespace(
        asset_id="asset-candidate",
        file_name="granular-kick.wav",
        path="unused-test-audio.wav",
        asset_type="sample",
        role="kick",
        tags=("bundled", "samples-corpus", "kick", "wav"),
        metadata={
            "pack": "experimental-drum-kit-211",
            "family": "metallic-impact",
            "articulation": "granulated",
        },
        duration_seconds=0.75,
        analysis_sample_rate=22_050,
        similarity=similarity,
        retrieval_evidence=retrieval_evidence,
        features={
            "spectral_centroid_hz": 2340.0,
            "spectral_flatness": 0.31,
            "spectral_rolloff85_hz": 7100.0,
            "rms_dbfs": -12.5,
            "onset_density_per_second": 8.0,
            "tempo_bpm": 120.0,
            "analysis_io": {
                "decoder": "soundfile",
                "decoder_version": "0.12",
                "resampler": "none",
                "source_sample_rate": 22_050,
                "target_sample_rate": 22_050,
            },
        },
        analysis_provenance={
            "extractor": "reawarp.numpy",
            "extractor_version": "2",
            "analysis_config_sha256": "abcdef0123456789",
            "analysis_backends": ["numpy"],
            "backend_versions": {"numpy": np.__version__},
        },
    )


def test_library_similarity_selection_exposes_reference_and_dimension_evidence(
    monkeypatch,
):
    _app()
    page = LibraryPage()
    page.preview.set_audio = lambda *_args, **_kwargs: None
    monkeypatch.setattr(
        library_module,
        "read_sample",
        lambda *_args, **_kwargs: np.zeros(64, dtype=np.float32),
    )
    evidence = {
        "method": "weighted_descriptor_distance",
        "reference_asset_id": "asset-reference",
        "distance": 0.25,
        "dimensions": {
            "duration_seconds": 0.125,
            "spectral_centroid_hz": 320.0,
            "spectral_flatness": 0.04,
            "spectral_rolloff85_hz": 510.0,
            "rms_dbfs": 1.2,
            "zero_crossing_rate": 0.03,
            "onset_density_per_second": 2.0,
            "onset_interval_cv": 0.1,
            "rhythm_histogram_l1": 0.5,
            "tempo_bpm": 4.0,
        },
        "interpretation": (
            "descriptor proximity only; not an artistic quality score"
        ),
    }

    page._populate_results(
        [_asset(retrieval_evidence=evidence, similarity=0.8)],
        "similar asset(s)",
    )

    visible = page.evidence_panel.toPlainText()
    assert "INDEX TAGS" in visible
    assert "experimental-drum-kit-211" in visible
    assert "RETRIEVAL METHOD" in visible
    assert "weighted_descriptor_distance" in visible
    assert "asset-reference" in visible
    assert "DESCRIPTOR PROXIMITY" in visible
    assert "PER-DIMENSION DIFFERENCES" in visible
    assert "spectral centroid: Δ 320.000 Hz" in visible
    assert "COMPUTED DESCRIPTORS" in visible
    assert "ANALYSIS PROVENANCE" in visible
    assert "not material identity" in visible
    assert "not" in visible and "artistic quality" in visible
    assert "REFERENCE DIFFERENCES" not in page.details.text()
    page.close()


def test_library_ordinary_search_does_not_invent_a_similarity_score(monkeypatch):
    _app()
    page = LibraryPage()
    page.preview.set_audio = lambda *_args, **_kwargs: None
    monkeypatch.setattr(
        library_module,
        "read_sample",
        lambda *_args, **_kwargs: np.zeros(64, dtype=np.float32),
    )

    page._populate_results([_asset()], "matching asset(s)")

    visible = page.evidence_panel.toPlainText()
    assert "INDEX TAGS" in visible
    assert "No similarity comparison is active" in visible
    assert "DESCRIPTOR PROXIMITY" not in visible
    assert "COMPUTED DESCRIPTORS" in visible
    page.close()


def test_library_empty_results_clear_previous_evidence():
    _app()
    page = LibraryPage()
    page.evidence_panel.setPlainText("stale retrieval information")
    page._populate_results([], "matching asset(s)")
    assert page.evidence_panel.toPlainText() == "No matching indexed assets."
    page.close()


def test_library_corpus_index_summary_distinguishes_manifest_metadata_from_wavs():
    _app()
    page = LibraryPage()
    page._search = lambda: None
    page._sample_corpus_index_finished(
        {
            "indexed": 94,
            "discovered": 94,
            "manifest_records": 206,
            "manifest_assets": 206,
            "manifest_indexed": 0,
            "manifest_missing": [f"asset-{i}.wav" for i in range(206)],
            "manifest_available_unindexed": [],
            "manifest_hash_verified": ["match.wav"],
            "manifest_hash_mismatched": ["bad.wav"],
            "manifest_hash_unverified": ["legacy.wav"],
            "manifest_hash_errors": [],
            "by_role": {"break": 85, "kick": 3, "snare": 2, "hat": 4},
            "errors": [],
        }
    )
    message = page.details.text()
    assert "94/94 audio files" in message
    assert "IRO 206 manifest records" in message
    assert "0 WAV payloads indexed" in message
    assert "206 unavailable" in message
    assert "SHA 1 verified / 1 mismatched / 1 unverified" in message
    page.close()
