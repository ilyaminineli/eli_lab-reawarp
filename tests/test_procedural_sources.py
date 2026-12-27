"""M43 registry and sound-object schema regression contracts."""

from threading import Event

import numpy as np
import pytest

from reawarp.synthesis.procedural_sources import (
    UnknownProceduralSourceError,
    create_default_procedural_source_registry,
)
from reawarp.synthesis.sound_object import (
    SoundObjectLayer,
    SoundObjectPatch,
    SoundObjectSource,
    TransformationRecord,
)


def test_builtin_registry_resolves_explicit_legacy_models() -> None:
    registry = create_default_procedural_source_registry()

    assert registry.resolve("noise").model_id == "noise"
    assert registry.resolve("impulse").model_id == "impulse"
    assert registry.resolve("modal").model_id == "modal"
    assert registry.resolve("resonant").model_id == "modal"
    assert registry.resolve("sine").model_id == "modal"


def test_unknown_procedural_model_fails_instead_of_becoming_noise() -> None:
    registry = create_default_procedural_source_registry()

    with pytest.raises(UnknownProceduralSourceError, match="unknown"):
        registry.render(
            "mystery-cloud",
            frame_count=256,
            sample_rate=8_000,
            channels=1,
            seed=42,
            parameters={},
        )


def test_procedural_render_is_deterministic_finite_and_exact_shape() -> None:
    registry = create_default_procedural_source_registry()
    kwargs = {
        "frame_count": 1_024,
        "sample_rate": 8_000,
        "channels": 2,
        "seed": 417,
        "parameters": {"decay_seconds": 0.35, "amplitude": 0.3},
    }

    first = registry.render("noise", **kwargs)
    second = registry.render("noise", **kwargs)

    assert first.model_id == "noise"
    assert first.model_version
    assert first.audio.dtype == np.float32
    assert first.audio.shape == (1_024, 2)
    assert np.isfinite(first.audio).all()
    assert np.array_equal(first.audio, second.audio)
    assert first.seed == 417


def test_procedural_render_observes_preexisting_cancellation() -> None:
    registry = create_default_procedural_source_registry()
    cancelled = Event()
    cancelled.set()

    with pytest.raises(RuntimeError, match="cancelled"):
        registry.render(
            "modal",
            frame_count=256,
            sample_rate=8_000,
            channels=1,
            seed=7,
            parameters={},
            cancel_event=cancelled,
        )


def test_procedural_source_parameters_round_trip_as_finite_json() -> None:
    source = SoundObjectSource(
        source_id="noise-source",
        source_kind="procedural",
        sample_rate=8_000,
        channels=1,
        source_model="noise",
        source_parameters={"decay_seconds": 1.25, "amplitude": 0.4},
    )

    restored = SoundObjectSource.from_dict(source.to_dict())

    assert restored.source_id == source.source_id
    assert restored.source_parameters == {
        "decay_seconds": 1.25,
        "amplitude": 0.4,
    }
    with pytest.raises(ValueError, match="JSON-compatible"):
        SoundObjectSource(
            source_id="invalid",
            source_kind="procedural",
            sample_rate=8_000,
            source_model="noise",
            source_parameters={"bad": float("nan")},
        )


def test_schema_v1_migrates_without_losing_sound_object_lineage() -> None:
    patch = SoundObjectPatch(
        patch_id="m43-v1-fixture",
        name="M43 migration fixture",
        sample_rate=8_000,
        seed=117,
        source_identity_id="source:stable",
        processing_identity_id="processing:stable",
        sources=(
            SoundObjectSource(
                source_id="source-1",
                source_kind="procedural",
                sample_rate=8_000,
                source_model="modal",
                source_parameters={"frequency_hz": 220.0},
            ),
        ),
        layers=(
            SoundObjectLayer(
                layer_id="body-layer",
                role="body",
                source_id="source-1",
                start_frame=0,
                end_frame=256,
                identity_tags=("anchor",),
            ),
        ),
        transformations=(
            TransformationRecord(
                operation="test-transform",
                seed=9,
                parameters={"amount": 0.25},
                preserved_dimensions=("source_identity",),
                changed_dimensions=("spectrum",),
            ),
        ),
    )
    payload = patch.to_dict()
    payload["schema_version"] = 1
    for source in payload["sources"]:
        source.pop("source_parameters", None)

    migrated = SoundObjectPatch.from_dict(payload)

    assert migrated.schema_version == 2
    assert migrated.patch_id == patch.patch_id
    assert migrated.source_identity_id == patch.source_identity_id
    assert migrated.processing_identity_id == patch.processing_identity_id
    assert migrated.sources[0].source_id == "source-1"
    assert migrated.sources[0].source_parameters == {}
    assert migrated.layers[0].layer_id == "body-layer"
    assert migrated.layers[0].identity_tags == ("anchor",)
    assert migrated.transformations == patch.transformations
    assert migrated.to_dict()["schema_version"] == 2


def test_unsupported_sound_object_schema_version_is_rejected() -> None:
    patch = SoundObjectPatch(
        patch_id="m43-version-fixture",
        name="Version fixture",
        sample_rate=8_000,
        seed=1,
        source_identity_id="source:v",
        processing_identity_id="processing:v",
        sources=(
            SoundObjectSource(
                source_id="source",
                source_kind="procedural",
                sample_rate=8_000,
                source_model="noise",
            ),
        ),
        layers=(
            SoundObjectLayer(
                layer_id="body",
                role="body",
                source_id="source",
                start_frame=0,
                end_frame=16,
            ),
        ),
    )
    payload = patch.to_dict()
    payload["schema_version"] = 999

    with pytest.raises(ValueError, match="unsupported sound-object schema"):
        SoundObjectPatch.from_dict(payload)
