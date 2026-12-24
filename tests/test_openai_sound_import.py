from __future__ import annotations

import hashlib
import wave

import numpy as np
import pytest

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


def test_openai_sound_import_preserves_source_and_records_prompt(tmp_path):
    source = _write_test_wav(tmp_path / "generated-ambience.wav")
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()

    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        asset = import_openai_sound_asset(
            library,
            source,
            prompt="A slowly evolving metallic room tone with distant resonances.",
            generation_surface="chatgpt_work",
            generated_at="2026-12-24T12:00:00Z",
            role="ambience",
            tags=("archive-study",),
        )
        reopened = library.get_asset(asset.asset_id)

    assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash
    assert reopened is not None
    assert reopened.sha256 == original_hash
    assert reopened.role == "ambience"
    assert "openai-sound" in reopened.tags
    assert "external-generation" in reopened.tags
    assert reopened.metadata["external_generation"] == {
        "schema_version": 1,
        "provider": "openai_sound",
        "prompt": "A slowly evolving metallic room tone with distant resonances.",
        "generation_surface": "chatgpt_work",
        "generated_at": "2026-12-24T12:00:00Z",
    }


def test_openai_sound_import_does_not_invent_unknown_provenance(tmp_path):
    source = _write_test_wav(tmp_path / "unknown-origin.wav")
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        asset = import_openai_sound_asset(library, source)

    assert asset.metadata["external_generation"] == {
        "schema_version": 1,
        "provider": "openai_sound",
    }


@pytest.mark.parametrize("surface", ["api", "chatgpt", ""])
def test_openai_sound_import_rejects_unsupported_surface(tmp_path, surface):
    source = _write_test_wav(tmp_path / "invalid-surface.wav")
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        with pytest.raises(ValueError, match="generation_surface"):
            import_openai_sound_asset(
                library, source, generation_surface=surface
            )


def test_openai_sound_import_rejects_invalid_timestamp(tmp_path):
    source = _write_test_wav(tmp_path / "invalid-time.wav")
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        with pytest.raises(ValueError, match="ISO-8601"):
            import_openai_sound_asset(
                library, source, generated_at="yesterday"
            )
