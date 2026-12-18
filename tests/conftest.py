"""Shared lightweight fixtures for Reawarp regression tests."""

import numpy as np
import pytest

from reawarp.config import GenerationConfig
from reawarp.core.project import ReawarpProject


@pytest.fixture
def small_project() -> ReawarpProject:
    """A minimal, exportable project with one aligned stereo stem."""
    config = GenerationConfig(
        duration=5.0,
        sample_rate=22_050,
        seed=20261208,
    )
    return ReawarpProject(
        config=config,
        sample_rate=config.sample_rate,
        stems={
            "kick": np.zeros((config.frame_count, 2), dtype=np.float32),
        },
        events=[],
        metadata={},
    )
