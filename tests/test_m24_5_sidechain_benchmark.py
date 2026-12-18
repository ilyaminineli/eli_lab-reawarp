"""M24.5 long-duration sidechain benchmark contract tests."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

import numpy as np

from benchmark_m24_5_sidechain import render_sidechain_case


def test_m24_5_benchmark_fixture_ducks_target_and_preserves_detector_source():
    processed, summary, originals, elapsed = render_sidechain_case(
        sample_rate=22_050,
        duration_seconds=1.0,
    )
    assert elapsed >= 0.0
    assert summary["route_id"] == "benchmark-kick-to-ambience"
    assert summary["bypassed"] is False
    assert summary["max_reduction_db"] > 0.0
    assert summary["active_fraction"] > 0.0
    assert np.array_equal(processed["kick"], originals["kick"])
    assert not np.array_equal(processed["ambience"], originals["ambience"])
    assert all(audio.shape == originals[name].shape for name, audio in processed.items())
