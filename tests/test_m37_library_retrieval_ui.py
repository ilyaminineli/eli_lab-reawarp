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


def test_missing_iro_payload_remains_discoverable_but_not_previewable_or_importable(
    monkeypatch, tmp_path
):
    _app()
    page = LibraryPage()
    preview_calls = []
    page.preview.set_audio = lambda audio, *_args, **_kwargs: preview_calls.append(audio)

    missing = SimpleNamespace(
        asset_id="sound-fx-211:missing.wav",
        path=tmp_path / "missing.wav",
        relative_path="sound-fx-211/individual/missing.wav",
        role="event_texture",
        family="granulated-impact",
        pack="sound-fx-211",
        articulation="granulated",
        sha256="a" * 64,
        duration_seconds=None,
        available=False,
        metadata={"seed": 211, "synthesis_approach": "granular"},
        seed=211,
        source_feature_index=4,
        midi_note=None,
    )
    monkeypatch.setattr(
        library_module,
        "load_iro_assets",
        lambda: [missing],
    )
    imported = []
    page.sampleSelected.connect(lambda role, path: imported.append((role, path)))

    page._search_iro()

    assert page.results.count() == 1
    assert "INDEX ONLY · WAV MISSING" in page.results.itemText(0)
    assert "WAV MISSING" in page.details.text()
    assert "IRO MANIFEST METADATA ONLY" in page.evidence_panel.toPlainText()
    assert preview_calls == [None]

    page._use_in_generator()

    assert imported == []
    assert "metadata-only" in page.details.text()
    assert not missing.path.exists()
    page.close()


def test_external_generation_provenance_is_visible_in_library_evidence():
    asset = _asset()
    asset.metadata["external_generation"] = {
        "schema_version": 1,
        "provider": "openai_sound",
        "generation_surface": "chatgpt_work",
        "prompt": "A brittle metallic pulse in a distant concrete chamber.",
    }

    visible = LibraryPage._asset_evidence_text(asset)

    assert "EXTERNAL GENERATION" in visible
    assert "provider: openai_sound" in visible
    assert "surface: chatgpt_work" in visible
    assert "GENERATION PROMPT" in visible
    assert "brittle metallic pulse" in visible


def test_openai_sound_import_controls_are_optional_and_surface_is_not_assumed():
    _app()
    page = LibraryPage()

    assert page.external_surface.count() == 3
    assert page.external_surface.currentData() is None
    assert "Exact generation prompt" in page.external_prompt.placeholderText()
    assert page.external_import_button.isEnabled()

    page.close()


def test_library_material_browser_shows_archive_records_and_accepts_human_note(
    monkeypatch, tmp_path
):
    import wave

    from reawarp.library import store as store_module
    from reawarp.library.store import SampleLibrary

    _app()
    database = tmp_path / "material-library.sqlite3"
    monkeypatch.setattr(store_module, "default_database_path", lambda: database)

    def write_wav(path, frequency):
        samples = (
            np.sin(np.linspace(0, frequency, 4800)) * 12000
        ).astype("<i2")
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(48000)
            handle.writeframes(samples.tobytes())
        return path

    with SampleLibrary(database) as library:
        material = library.index_file(
            write_wav(tmp_path / "archive-source.wav", 12)
        )
        derived = library.index_file(
            write_wav(tmp_path / "archive-derived.wav", 18)
        )
        library.add_material_annotation(
            material.asset_id,
            author_type="machine",
            namespace="computed_descriptor",
            value={"spectral_centroid_hz": 2340.0},
        )
        library.link_materials(
            material.asset_id,
            derived.asset_id,
            relation_type="derived_from",
            evidence={"operation": "granular_resynthesis"},
        )

    monkeypatch.setattr(
        library_module,
        "read_sample",
        lambda *_args, **_kwargs: np.zeros(64, dtype=np.float32),
    )
    monkeypatch.setattr(
        library_module.QInputDialog,
        "getMultiLineText",
        lambda *_args, **_kwargs: (
            "This feels like a small metallic object heard through a wall.",
            True,
        ),
    )
    page = LibraryPage()
    page.preview.set_audio = lambda *_args, **_kwargs: None

    page._populate_results([material], "matching asset(s)")

    visible = page.evidence_panel.toPlainText()
    assert page.annotate_button.isEnabled()
    assert "HUMAN ANNOTATIONS · 0" in visible
    assert "MACHINE ANNOTATIONS · 1" in visible
    assert "spectral_centroid_hz" in visible
    assert "MATERIAL RELATIONSHIPS · 1" in visible
    assert "archive-source.wav --derived_from--> archive-derived.wav" in visible

    page._add_human_annotation()

    visible = page.evidence_panel.toPlainText()
    assert "HUMAN ANNOTATIONS · 1" in visible
    assert "small metallic object" in visible
    assert "MACHINE ANNOTATIONS · 1" in visible

    with SampleLibrary(database) as library:
        annotations = library.list_material_annotations(material.asset_id)

    assert [item.author_type for item in annotations] == ["machine", "human"]
    assert annotations[1].namespace == "curatorial_note"
    page.close()


def test_generic_material_import_action_uses_declared_origin(monkeypatch, tmp_path):
    import wave

    from reawarp.library import store as store_module
    from reawarp.library.store import SampleLibrary

    _app()
    database = tmp_path / "generic-ui-library.sqlite3"
    monkeypatch.setattr(store_module, "default_database_path", lambda: database)
    source = tmp_path / "field-recording.wav"
    samples = (np.sin(np.linspace(0, 12, 4800)) * 12000).astype("<i2")
    with wave.open(str(source), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(48000)
        handle.writeframes(samples.tobytes())

    asset = LibraryPage._import_material_file(
        str(source),
        "field_recording",
        "Evening ambience near the railway.",
        "ambience",
    )

    assert asset.metadata["material_origin"] == {
        "schema_version": 1,
        "origin": "field_recording",
        "details": {"creator_note": "Evening ambience near the railway."},
    }
    assert "origin:field_recording" in asset.tags
    evidence = LibraryPage._asset_evidence_text(asset)
    assert "MATERIAL ORIGIN · field_recording" in evidence
    assert "ORIGIN DETAILS" in evidence
    with SampleLibrary(database) as library:
        reopened = library.get_asset(asset.asset_id)
    assert reopened is not None
    assert reopened.metadata["material_origin"]["origin"] == "field_recording"

    page = LibraryPage()
    assert page.material_import_button.isEnabled()
    page.close()


def test_library_material_management_is_progressively_disclosed():
    _app()
    page = LibraryPage()

    assert page.management_panel.isHidden()
    assert page.management_toggle.isCheckable()
    page.management_toggle.click()
    assert page.management_panel.isHidden() is False
    assert page.index_button.isEnabled()
    page.management_toggle.click()
    assert page.management_panel.isHidden()
    page.close()
