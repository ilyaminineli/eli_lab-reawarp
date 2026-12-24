"""Regression coverage for project export, manifest validation and reopening."""

import numpy as np

from reawarp.core.project import ReawarpProject
from reawarp.variations import project_fingerprint


def test_project_export_reopens_with_score_and_aligned_source_stems(
    small_project: ReawarpProject, tmp_path
) -> None:
    source_fingerprint = project_fingerprint(small_project)
    source_stem = small_project.stems["kick"].copy()

    destination = small_project.export(tmp_path / "portable-project")
    reopened = ReawarpProject.load(destination)

    assert (destination / "manifest.json").is_file()
    assert reopened.sample_rate == small_project.sample_rate
    assert reopened.frame_count == small_project.frame_count
    assert reopened.config.to_dict() == small_project.config.to_dict()
    assert reopened.score is not None
    assert reopened.score.to_dict() == small_project.to_score().to_dict()
    assert reopened.stems["kick"].shape == source_stem.shape
    assert np.isfinite(reopened.stems["kick"]).all()
    assert np.array_equal(small_project.stems["kick"], source_stem)
    assert project_fingerprint(small_project) == source_fingerprint


def test_project_archive_roundtrips_material_archive_records(
    small_project: ReawarpProject, tmp_path, monkeypatch
) -> None:
    import json
    import wave

    from reawarp.library import store as store_module
    from reawarp.library.acquisition import import_material_asset
    from reawarp.library.store import SampleLibrary

    database = tmp_path / "material-library.sqlite3"
    monkeypatch.setattr(store_module, "default_database_path", lambda: database)

    def write_wav(path, frequency):
        samples = (np.sin(np.linspace(0, frequency, 4800)) * 12000).astype("<i2")
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(48000)
            handle.writeframes(samples.tobytes())
        return path

    source_path = write_wav(tmp_path / "project-source.wav", 12)
    related_path = write_wav(tmp_path / "related-material.wav", 18)
    small_project.config.sample_paths["kick"] = str(source_path)

    with SampleLibrary(database) as library:
        source = import_material_asset(
            library,
            source_path,
            origin="field_recording",
            details={"session": "archive-roundtrip"},
        )
        related = import_material_asset(
            library,
            related_path,
            origin="internal_synthesis",
        )
        library.add_material_annotation(
            source.asset_id,
            author_type="human",
            namespace="curatorial_note",
            value="A distant metallic pulse.",
        )
        library.add_material_annotation(
            source.asset_id,
            author_type="machine",
            namespace="computed_descriptor",
            value={"spectral_centroid_hz": 2340.0},
        )
        library.link_materials(
            source.asset_id,
            related.asset_id,
            relation_type="resembles",
            evidence={"basis": "listening comparison"},
        )

    destination = small_project.export(tmp_path / "portable-material-project")
    sidecar = json.loads(
        (destination / "material_archive.json").read_text(encoding="utf-8")
    )
    reopened = ReawarpProject.load(destination)

    assert sidecar["schema_version"] == 1
    assert len(sidecar["assets"]) == 1
    assert sidecar["assets"][0]["asset_id"] == source.asset_id
    assert [item["author_type"] for item in sidecar["assets"][0]["annotations"]] == [
        "human",
        "machine",
    ]
    assert len(sidecar["relationships"]) == 1
    assert sidecar["relationships"][0]["relation_type"] == "resembles"
    assert sidecar["related_materials"][0]["asset_id"] == related.asset_id
    assert reopened.metadata["material_archive"] == sidecar
    assert "material_archive.json" in {
        item["path"]
        for item in json.loads(
            (destination / "manifest.json").read_text(encoding="utf-8")
        )["file_inventory"]
    }
