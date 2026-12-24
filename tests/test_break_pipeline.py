"""Regression coverage for immutable, reproducible break transforms."""

import numpy as np
import pytest

from reawarp.transforms.pipeline import apply_break_transforms


def test_break_dropout_is_deterministic_and_does_not_mutate_source() -> None:
    source = np.random.default_rng(91).normal(
        0.0, 0.25, size=(32_000, 2)
    ).astype(np.float32)
    original = source.copy()

    first = apply_break_transforms(
        source,
        8_000,
        ("dropout",),
        np.random.default_rng(71),
        bpm=120.0,
        dropout_probability=1.0,
    )
    second = apply_break_transforms(
        source,
        8_000,
        ("dropout",),
        np.random.default_rng(71),
        bpm=120.0,
        dropout_probability=1.0,
    )

    assert first.dtype == np.float32
    assert first.shape == source.shape
    assert np.isfinite(first).all()
    assert np.array_equal(first, second)
    assert not np.array_equal(first, source)
    assert np.array_equal(source, original)


def test_break_pipeline_rejects_unknown_transform_names() -> None:
    source = np.ones(256, dtype=np.float32)

    with pytest.raises(ValueError, match="unknown break transforms"):
        apply_break_transforms(
            source,
            8_000,
            ("not-a-reawarp-transform",),
            np.random.default_rng(1),
        )
