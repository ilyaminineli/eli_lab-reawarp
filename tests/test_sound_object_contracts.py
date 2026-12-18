"""Regression coverage for M31 sound-object compatibility and M43 schema v2."""

import numpy as np

from reawarp.synthesis.sound_object import (
    EnvelopeSpec,
    HybridVoiceRenderer,
    SoundObjectLayer,
    SoundObjectPatch,
    SoundObjectSource,
)
from reawarp.synthesis.workshop import load_sound_object_sources


def _legacy_patch_payload() -> dict:
    patch = SoundObjectPatch(
        patch_id="m35-modal-fixture",
        name="M35 modal fixture",
        sample_rate=8_000,
        seed=417,
        source_identity_id="source:m35-fixture",
        processing_identity_id="processing:modal-fixture",
        sources=(
            SoundObjectSource(
                source_id="modal-source",
                source_kind="procedural",
                sample_rate=8_000,
                channels=1,
                source_model="modal",
            ),
        ),
        layers=(
            SoundObjectLayer(
                layer_id="body",
                role="body",
                source_id="modal-source",
                start_frame=0,
                end_frame=256,
                envelope=EnvelopeSpec(
                    attack_seconds=0.0,
                    decay_seconds=0.0,
                    sustain_level=1.0,
                    release_seconds=0.0,
                ),
            ),
        ),
        pitch_model={"kind": "resonant", "frequency_hz": 220.0},
        spectrum={
            "partials": [
                {"ratio": 1.0, "gain": 0.8, "decay_seconds": 0.5},
                {"ratio": 1.414, "gain": 0.25, "decay_seconds": 0.3},
            ]
        },
    )
    payload = patch.to_dict()
    # Recreate the pre-registry v1 payload, which had no recipe parameter field.
    payload.pop("schema_version")
    for source in payload["sources"]:
        source.pop("source_parameters", None)
    return payload


def test_legacy_v1_sound_object_loads_and_renders_deterministically() -> None:
    patch = SoundObjectPatch.from_dict(_legacy_patch_payload())

    assert patch.schema_version == 2
    assert patch.source_identity_id == "source:m35-fixture"
    assert patch.processing_identity_id == "processing:modal-fixture"
    assert patch.to_dict()["schema_version"] == 2

    sources, transformations, asset_ids = load_sound_object_sources(
        patch, library=None
    )
    source_before = sources["modal-source"].copy()
    renderer = HybridVoiceRenderer()
    first = renderer.render(patch, sources)
    second = renderer.render(patch, sources)

    assert transformations == ()
    assert asset_ids == ()
    assert first.audio.dtype == np.float32
    assert first.audio.shape == (256, 2)
    assert np.isfinite(first.audio).all()
    assert np.array_equal(first.audio, second.audio)
    assert first.diagnostics["frame_count"] == 256
    assert first.diagnostics["rendered_layer_count"] == 1
    assert np.array_equal(sources["modal-source"], source_before)
