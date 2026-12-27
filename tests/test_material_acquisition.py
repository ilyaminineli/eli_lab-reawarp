from __future__ import annotations

import hashlib
import wave

import numpy as np
import pytest

from reawarp.library.acquisition import import_material_asset
from reawarp.library.store import SampleLibrary
from reawarp.library.external_generation import import_openai_sound_asset

def _write_test_wav(path):
    samples = (np.sin(np.linspace(0, 12, 4800)) * 12000).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(48000)
        handle.writeframes(samples.tobytes())
    return path


@pytest.mark.parametrize(
    "origin",
    [
        "field_recording",
        "found_audio",
        "internal_synthesis",
        "external_generation",
        "other",
    ],
)
def test_generic_material_acquisition_records_explicit_origin(tmp_path, origin):
    source = _write_test_wav(tmp_path / f"{origin}.wav")
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()

    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        asset = import_material_asset(
            library,
            source,
            origin=origin,
            details={"session": "night-walk"} if origin == "field_recording" else None,
            source_reference="recorder-01" if origin == "field_recording" else None,
            role="ambience",
            tags=("archive-study",),
        )
        reopened = library.get_asset(asset.asset_id)

    assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash
    assert reopened is not None
    assert reopened.sha256 == original_hash
    assert reopened.metadata["material_origin"]["origin"] == origin
    assert "material-origin" in reopened.tags
    assert f"origin:{origin}" in reopened.tags
    if origin == "field_recording":
        assert reopened.metadata["material_origin"]["details"] == {
            "session": "night-walk"
        }
        assert reopened.metadata["material_origin"]["source_reference"] == "recorder-01"
    else:
        assert "details" not in reopened.metadata["material_origin"]


def test_generic_material_acquisition_rejects_unknown_origin(tmp_path):
    source = _write_test_wav(tmp_path / "unknown-origin.wav")
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        with pytest.raises(ValueError, match="origin must be one of"):
            import_material_asset(library, source, origin="ai_magic")


def test_generic_material_acquisition_rejects_non_json_provenance(tmp_path):
    source = _write_test_wav(tmp_path / "invalid-provenance.wav")
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        with pytest.raises(ValueError, match="JSON-compatible"):
            import_material_asset(
                library,
                source,
                origin="found_audio",
                details={"invalid": object()},
            )


def test_generic_material_acquisition_rejects_metadata_override(tmp_path):
    source = _write_test_wav(tmp_path / "override.wav")
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        with pytest.raises(ValueError, match="must not override"):
            import_material_asset(
                library,
                source,
                origin="found_audio",
                metadata={"material_origin": {"origin": "invented"}},
            )


def test_openai_sound_import_also_records_generic_material_origin(tmp_path):
    source = _write_test_wav(tmp_path / "openai-origin.wav")
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        asset = import_openai_sound_asset(
            library,
            source,
            prompt="A slow metallic resonance.",
        )

    assert asset.metadata["material_origin"] == {
        "schema_version": 1,
        "origin": "external_generation",
        "details": {
            "provider": "openai_sound",
            "prompt": "A slow metallic resonance.",
        },
    }
