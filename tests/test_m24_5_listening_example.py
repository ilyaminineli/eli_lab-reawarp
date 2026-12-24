"""Regression tests for the M24.5 matched-level listening pair."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

import numpy as np

from render_m24_5_listening_example import build_matched_level_pair


def test_m24_5_listening_pair_is_rms_matched_and_uses_shared_peak_safety_gain():
    reference, processed, report = build_matched_level_pair(
        sample_rate=22_050,
        duration_seconds=1.0,
        peak_ceiling=0.95,
    )
    assert reference.shape == processed.shape
    assert np.isfinite(reference).all()
    assert np.isfinite(processed).all()
    assert abs(report["level_match"]["rms_delta_db_after"]) < 0.02
    assert report["level_match"]["common_gain_applied_to_both"] is True
    assert report["level_match"]["reference_peak_after"] <= 0.95 + 1e-6
    assert report["level_match"]["processed_peak_after"] <= 0.95 + 1e-6
    assert report["route"]["max_reduction_db"] > 0.0
